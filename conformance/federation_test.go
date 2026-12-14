// Run with go test -v conformance/federation_test.go.
// Three loopback peers with fixed synthetic inputs. This is an executable
// example of federation-2, not a parser or a server for untrusted traffic.
package federation

import (
	"bytes"
	"crypto/ed25519"
	"crypto/rand"
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"io"
	"math/big"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"slices"
	"sync"
	"testing"
	"time"
)

const (
	version    = "federation-2"
	public     = "3e5b6eb5-9259-45a4-a9cf-632df21f5032"
	restricted = "3e5b6eb5-9259-45a4-a9cf-632df21f5031"
	replyID    = "4ba57ce9-1021-4ee3-831a-a4ea4af86845"
)

type envelope struct {
	Record    map[string]any `json:"record"`
	Signature string         `json:"signature"`
}

type page struct {
	Protocol      string     `json:"protocol"`
	SharedGroupID string     `json:"sharedGroupID"`
	Records       []envelope `json:"records"`
	Cursor        string     `json:"cursor"`
	More          bool       `json:"more"`
}

func must[T any](result T, err error) T {
	if err != nil {
		panic(err)
	}
	return result
}

func encoded(v any) []byte                 { return must(json.Marshal(v)) }
func digest(data []byte) string            { return fmt.Sprintf("%x", sha256.Sum256(data)) }
func (e envelope) article() map[string]any { return e.Record["article"].(map[string]any) }
func (e envelope) id() string              { return e.article()["id"].(string) }

// The fixtures have ASCII property names, simple strings and small integers.
// Go's sorted map output matches JCS for this subset only.
func (e envelope) input() []byte {
	return append([]byte("NNTP3 "+version+"\n"), encoded(e.Record)...)
}

func signingKey(name string) ed25519.PrivateKey {
	seed := sha256.Sum256([]byte("NNTP3 test key: " + name))
	return ed25519.NewKeyFromSeed(seed[:])
}

func (e envelope) sign(origin string) envelope {
	e.Record["originServerID"] = origin
	e.Signature = base64.RawURLEncoding.EncodeToString(ed25519.Sign(signingKey(origin), e.input()))
	return e
}

func root() envelope {
	var vector struct {
		PublicKey, RecordHash string
		Envelope              envelope
	}
	if err := json.Unmarshal(must(os.ReadFile("testdata/federation.json")), &vector); err != nil {
		panic(err)
	}
	e := vector.Envelope
	key := must(base64.RawURLEncoding.DecodeString(vector.PublicKey))
	sig := must(base64.RawURLEncoding.DecodeString(e.Signature))
	if digest(encoded(e.Record)) != vector.RecordHash || !ed25519.Verify(key, e.input(), sig) || e.sign("alpha").Signature != e.Signature {
		panic("signing vector disagrees with draft")
	}
	return e
}

func reply() envelope {
	e := root()
	e.Record["parentHash"] = digest(encoded(e.Record))
	a := e.article()
	a["id"], a["parentID"], a["body"] = replyID, e.id(), "I have basil."
	a["author"] = map[string]any{"id": "p8", "name": "Bo"}
	return e.sign("bravo")
}

// The two operators pin these rosters and keys before starting the tests.
var roster = []string{"alpha", "bravo"}

func (e envelope) valid(supplier, receiver, sharedGroupID string) bool {
	r := e.Record
	// Fixture format is closed. Reader state and access grants stay local.
	for key := range r {
		switch key {
		case "alg", "article", "audience", "distribution", "format", "keyID", "originServerID", "parentHash", "sharedGroupID":
		default:
			return false
		}
	}
	for key := range e.article() {
		switch key {
		case "id", "author", "body", "parentID", "publishedAt", "subject", "threadID", "attachments":
		default:
			return false
		}
	}
	origin := r["originServerID"].(string)
	if r["sharedGroupID"] != sharedGroupID || r["format"] != version || r["alg"] != "Ed25519" || r["keyID"] != "k1" || !slices.Contains(roster, origin) {
		return false
	}
	switch sharedGroupID {
	case public:
		if r["distribution"] != "public" || string(encoded(r["audience"])) != "[]" {
			return false
		}
	case restricted:
		if origin != supplier || !slices.Contains(roster, receiver) || r["distribution"] != "restricted" || !bytes.Equal(encoded(r["audience"]), encoded(roster)) {
			return false
		}
	default:
		return false
	}
	sig, err := base64.RawURLEncoding.Strict().DecodeString(e.Signature)
	return err == nil && ed25519.Verify(signingKey(origin).Public().(ed25519.PublicKey), e.input(), sig)
}

// Each fixture replica models one shared group. A cursor belongs to one supplier.
type replica struct {
	name, sharedGroupID string
	cursors             map[string]string
	visible, pending    map[string]envelope
	seen                map[string]string
	suppressed          map[string]bool
	changes             []string
	conflicts           int
}

func newReplica(name, sharedGroupID string) *replica {
	return &replica{name: name, sharedGroupID: sharedGroupID, cursors: map[string]string{}, visible: map[string]envelope{},
		pending: map[string]envelope{}, seen: map[string]string{}, suppressed: map[string]bool{}}
}

func (r *replica) accept(supplier string, p page) bool {
	if p.Protocol != version || p.SharedGroupID != r.sharedGroupID || p.Cursor == "" || p.Records == nil ||
		(len(p.Records) > 0 && p.Cursor == r.cursors[supplier]) || (len(p.Records) == 0 && p.More) {
		return false
	}
	for _, e := range p.Records {
		if !e.valid(supplier, r.name, r.sharedGroupID) {
			return false
		}
	}
	for _, e := range p.Records {
		id, h := e.id(), digest(encoded(e.Record))
		if old, ok := r.seen[id]; ok {
			if old != h {
				r.conflicts++
			}
			continue
		}
		r.seen[id], r.pending[id] = h, e
	}
	// Release children only after their exact parents. Local suppression
	// retains the digest and prevents a replay from resurrecting the post.
	for {
		count := len(r.pending)
		for id, e := range r.pending {
			a := e.article()
			if parent, ok := a["parentID"].(string); ok {
				if r.suppressed[parent] {
					r.suppressed[id] = true
				} else if prev, found := r.visible[parent]; found {
					if e.Record["parentHash"] != r.seen[parent] || a["threadID"] != prev.article()["threadID"] || a["subject"] != prev.article()["subject"] {
						r.suppressed[id] = true
					}
				} else {
					continue
				}
			}
			delete(r.pending, id)
			if !r.suppressed[id] {
				r.visible[id] = e
				r.changes = append(r.changes, id)
			}
		}
		if count == len(r.pending) {
			break
		}
	}
	r.cursors[supplier] = p.Cursor
	return true
}

type peer struct {
	name   string
	cert   tls.Certificate
	server *httptest.Server
	mu     sync.Mutex
	// Each peer has at most one grant per shared group, with a generation.
	grants  map[[2]string]int
	history []envelope
}

func (p *peer) grant(name, sharedGroupID string, generation int) {
	p.mu.Lock()
	defer p.mu.Unlock()
	p.grants[[2]string{name, sharedGroupID}] = generation
}

func (p *peer) publish(e envelope) {
	p.mu.Lock()
	defer p.mu.Unlock()
	p.history = append(p.history, e)
}

func newPeer(name string) *peer {
	pub, key, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		panic(err)
	}
	leaf := &x509.Certificate{
		SerialNumber: big.NewInt(1), NotBefore: time.Now().Add(-time.Hour), NotAfter: time.Now().Add(time.Hour),
		IPAddresses: []net.IP{net.IPv4(127, 0, 0, 1)}, KeyUsage: x509.KeyUsageDigitalSignature,
		ExtKeyUsage: []x509.ExtKeyUsage{x509.ExtKeyUsageClientAuth, x509.ExtKeyUsageServerAuth},
	}
	der := must(x509.CreateCertificate(rand.Reader, leaf, leaf, pub, key))
	cert := tls.Certificate{Certificate: [][]byte{der}, PrivateKey: key, Leaf: must(x509.ParseCertificate(der))}
	return &peer{name: name, cert: cert, grants: map[[2]string]int{}}
}

func transport(cert tls.Certificate) *tls.Config {
	return &tls.Config{Certificates: []tls.Certificate{cert}, MinVersion: tls.VersionTLS13,
		CurvePreferences: []tls.CurveID{tls.X25519MLKEM768}, SessionTicketsDisabled: true}
}

func network(t *testing.T) (*peer, *peer, *peer) {
	peers := []*peer{newPeer("alpha"), newPeer("bravo"), newPeer("cedar")}
	roots := x509.NewCertPool()
	pins := map[string]string{}
	for _, p := range peers {
		roots.AddCert(p.cert.Leaf)
		pins[digest(p.cert.Leaf.Raw)] = p.name
	}
	for _, p := range peers {
		p.server = httptest.NewUnstartedServer(http.HandlerFunc(func(w http.ResponseWriter, req *http.Request) {
			name := pins[digest(req.TLS.PeerCertificates[0].Raw)]
			if name == "" || req.TLS.DidResume || req.TLS.CurveID != tls.X25519MLKEM768 {
				t.Error("peer policy")
				return
			}
			p.serve(name, w, req)
		}))
		cfg := transport(p.cert)
		cfg.ClientAuth, cfg.ClientCAs = tls.RequireAndVerifyClientCert, roots
		p.server.TLS = cfg
		p.server.StartTLS()
		t.Cleanup(p.server.Close)
	}
	return peers[0], peers[1], peers[2]
}

type request struct {
	Protocol      string `json:"protocol"`
	SharedGroupID string `json:"sharedGroupID"`
	Since         string `json:"since,omitempty"`
	Limit         int    `json:"limit,omitempty"`
	ID            string `json:"id,omitempty"`
	SHA256        string `json:"sha256,omitempty"`
}

func (p *peer) serve(name string, w http.ResponseWriter, req *http.Request) {
	p.mu.Lock()
	defer p.mu.Unlock()
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	fail := func(status int, reason string) {
		w.WriteHeader(status)
		json.NewEncoder(w).Encode(map[string]string{"error": reason})
	}
	var q request
	if req.Method != "POST" || req.Header.Get("Content-Type") != "application/json" ||
		req.Header.Get("Authorization") != "" || req.Header.Get("Cookie") != "" ||
		json.NewDecoder(http.MaxBytesReader(w, req.Body, 4096)).Decode(&q) != nil || q.Protocol != version {
		fail(400, "invalid_request")
		return
	}
	g := p.grants[[2]string{name, q.SharedGroupID}]
	if g == 0 || (q.SharedGroupID != public && (q.SharedGroupID != restricted || !slices.Contains(roster, name))) {
		fail(404, "not_found")
		return
	}
	var feed []envelope
	for _, e := range p.history {
		if e.Record["sharedGroupID"] != q.SharedGroupID || (q.SharedGroupID == restricted && e.Record["originServerID"] != p.name) {
			continue
		}
		feed = append(feed, e)
		if req.URL.Path == "/file" && e.id() == q.ID {
			files, _ := e.article()["attachments"].([]map[string]any)
			for _, file := range files {
				if file["sha256"] == q.SHA256 && q.SHA256 == digest([]byte("abc")) {
					w.Header().Set("Content-Type", "application/octet-stream")
					io.WriteString(w, "abc")
					return
				}
			}
		}
	}
	if req.URL.Path != "/pull" {
		fail(404, "not_found")
		return
	}
	cursor := func(i int) string {
		return digest(encoded([]any{p.name, name, q.SharedGroupID, g, i}))
	}
	i := 0
	if q.Since != "" {
		for i <= len(feed) && cursor(i) != q.Since {
			i++
		}
		if i > len(feed) {
			fail(409, "reset")
			return
		}
	}
	if q.Limit == 0 {
		q.Limit = 8
	}
	if q.Limit < 1 || q.Limit > 16 {
		fail(400, "invalid_request")
		return
	}
	end := min(i+q.Limit, len(feed))
	json.NewEncoder(w).Encode(page{version, q.SharedGroupID, append([]envelope{}, feed[i:end]...), cursor(end), end < len(feed)})
}

func (p *peer) post(t *testing.T, supplier *peer, q request, status int) []byte {
	t.Helper()
	cfg := transport(p.cert)
	cfg.RootCAs = x509.NewCertPool()
	cfg.RootCAs.AddCert(supplier.cert.Leaf)
	tr := &http.Transport{TLSClientConfig: cfg, DisableCompression: true}
	defer tr.CloseIdleConnections()
	client := http.Client{Transport: tr, Timeout: 5 * time.Second, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}
	path, media := "/pull", "application/json"
	if q.ID != "" {
		path = "/file"
		if status == 200 {
			media = "application/octet-stream"
		}
	}
	res := must(client.Post(supplier.server.URL+path, "application/json", bytes.NewReader(encoded(q))))
	defer res.Body.Close()
	body := must(io.ReadAll(io.LimitReader(res.Body, 16777217)))
	if len(body) > 16777216 || !supplier.cert.Leaf.Equal(res.TLS.PeerCertificates[0]) || res.StatusCode != status ||
		res.Header.Get("Cache-Control") != "no-store" || res.Header.Get("Content-Type") != media {
		t.Fatalf("%s to %s: unexpected response %s %s", p.name, supplier.name, res.Status, body)
	}
	if status != 200 {
		reason := map[int]string{404: "not_found", 409: "reset"}[status]
		if !bytes.Equal(bytes.TrimSpace(body), encoded(map[string]string{"error": reason})) {
			t.Fatalf("unexpected error %s", body)
		}
	}
	return body
}

func (p *peer) pull(t *testing.T, supplier *peer, sharedGroupID, since string) page {
	t.Helper()
	body := p.post(t, supplier, request{Protocol: version, SharedGroupID: sharedGroupID, Since: since, Limit: 1}, 200)
	var result page
	if err := json.Unmarshal(body, &result); err != nil || len(result.Records) > 1 {
		t.Fatalf("bad page %s", body)
	}
	return result
}

func TestPublicDiscussion(t *testing.T) {
	a, b, c := network(t)
	a.grant("bravo", public, 1)
	a.grant("cedar", public, 1)
	b.grant("cedar", public, 1)
	c.grant("alpha", public, 1)
	a.publish(root())
	first := b.pull(t, a, public, "")
	atBravo := newReplica("bravo", public)
	if !atBravo.accept("alpha", first) || len(atBravo.visible) != 1 {
		t.Fatal("missing root at Bravo")
	}
	b.publish(atBravo.visible[root().id()])
	b.publish(reply())
	atCedar := newReplica("cedar", public)
	viaBravo := c.pull(t, b, public, "")
	if !viaBravo.More || !atCedar.accept("bravo", viaBravo) || !atCedar.accept("alpha", c.pull(t, a, public, "")) ||
		len(atCedar.changes) != 1 || len(atCedar.cursors) != 2 {
		t.Fatal("alternate path should create once")
	}
	next := c.pull(t, b, public, viaBravo.Cursor)
	if next.More || !atCedar.accept("bravo", next) || !slices.Equal(atCedar.changes, []string{root().id(), replyID}) {
		t.Fatal("missing reply")
	}
	quiet := c.pull(t, b, public, next.Cursor)
	if len(quiet.Records) != 0 || quiet.Cursor != next.Cursor {
		t.Fatal("unstable idle position")
	}
	// Close the cycle. The origin has already committed the root locally.
	atAlpha := newReplica("alpha", public)
	atAlpha.seen[root().id()] = digest(encoded(root().Record))
	atAlpha.visible[root().id()] = root()
	for _, id := range atCedar.changes {
		c.publish(atCedar.visible[id])
	}
	for range 2 {
		if !atAlpha.accept("cedar", a.pull(t, c, public, atAlpha.cursors["cedar"])) {
			t.Fatal("return path")
		}
	}
	if !slices.Equal(atAlpha.changes, []string{replyID}) {
		t.Fatal("cycle duplicated an article")
	}
}

func TestPrivateGrantsAndFiles(t *testing.T) {
	a, b, c := network(t)
	a.grant("bravo", restricted, 1)
	b.grant("alpha", restricted, 1)
	b.grant("cedar", public, 1)
	id := root().id()
	sum := digest([]byte("abc"))
	e := root()
	e.Record["sharedGroupID"], e.Record["distribution"], e.Record["audience"] = restricted, "restricted", roster
	e.article()["attachments"] = []map[string]any{{"name": "abc.txt", "description": "Letters", "size": 3, "sha256": sum}}
	a.publish(e.sign("alpha"))
	first := b.pull(t, a, restricted, "")
	r := newReplica("bravo", restricted)
	file := request{Protocol: version, SharedGroupID: restricted, ID: id, SHA256: sum}
	data := b.post(t, a, file, 200)
	if len(data) != 3 || digest(data) != sum || !r.accept("alpha", first) {
		t.Fatal("private direct delivery")
	}
	b.publish(r.visible[id])
	if len(a.pull(t, b, restricted, "").Records) != 0 {
		t.Fatal("Bravo relayed a private import")
	}
	if newReplica("alpha", restricted).accept("bravo", first) {
		t.Fatal("accepted private relay")
	}
	if newReplica("cedar", restricted).accept("alpha", first) {
		t.Fatal("accepted wrong audience")
	}
	leak := first
	leak.SharedGroupID = public
	if newReplica("cedar", public).accept("bravo", leak) {
		t.Fatal("accepted a private record inside a public page")
	}
	// Even a public peer cannot fetch a blob referenced only in a private group.
	probe := file
	probe.SharedGroupID = public
	c.post(t, b, probe, 404)
	wrong := file
	wrong.ID = replyID
	b.post(t, a, wrong, 404)
	c.post(t, b, file, 404)
	c.post(t, b, request{Protocol: version, SharedGroupID: restricted, Since: first.Cursor}, 404)
	c.post(t, b, request{Protocol: version, SharedGroupID: public, Since: first.Cursor}, 409)
	if len(c.pull(t, b, public, "").Records) != 0 {
		t.Fatal("private history leaked")
	}
	a.grant("bravo", restricted, 0)
	old := request{Protocol: version, SharedGroupID: restricted, Since: first.Cursor}
	b.post(t, a, old, 404)
	b.post(t, a, file, 404)
	a.grant("bravo", restricted, 2)
	b.post(t, a, old, 409)
	delete(r.cursors, "alpha")
	if !r.accept("alpha", b.pull(t, a, restricted, "")) || len(r.changes) != 1 {
		t.Fatal("reset duplicated an article")
	}
}

func TestPublicationBoundary(t *testing.T) {
	for _, key := range []string{"reader", "membershipID"} {
		for _, nested := range []bool{false, true} {
			e := root()
			target := e.Record
			if nested {
				target = e.article()
			}
			target[key] = "private"
			if e.sign("alpha").valid("alpha", "bravo", public) {
				t.Fatalf("accepted %s in signed publication", key)
			}
		}
	}
	e := root()
	e.Record["format"] = "federation-1"
	if e.sign("alpha").valid("alpha", "bravo", public) {
		t.Fatal("accepted an earlier record format")
	}
}

func TestVerificationAndModeration(t *testing.T) {
	r := newReplica("cedar", public)
	accept := func(from, cursor string, records ...envelope) bool {
		return r.accept(from, page{version, public, records, cursor, false})
	}
	forged := reply()
	forged.article()["body"] = "Changed by the relay"
	if accept("bravo", "B1", root(), forged) || len(r.cursors) != 0 || len(r.changes) != 0 {
		t.Fatal("partial commit of bad page")
	}
	if accept("bravo", "B1", root().sign("cedar")) {
		t.Fatal("untrusted signing origin")
	}
	if !accept("bravo", "B1", reply()) || len(r.visible) != 0 || len(r.pending) != 1 {
		t.Fatal("premature reply")
	}
	if !accept("alpha", "A1", root()) || !slices.Equal(r.changes, []string{root().id(), replyID}) {
		t.Fatal("lost thread")
	}
	other := root()
	other.article()["body"] = "Conflicting version"
	if !accept("bravo", "B2", other.sign("alpha")) || r.conflicts != 1 || r.visible[root().id()].article()["body"] != "Bring seeds." {
		t.Fatal("collision")
	}
	r = newReplica("cedar", public)
	r.suppressed[root().id()] = true
	if !accept("alpha", "A1", root()) || !accept("bravo", "B1", root(), reply()) || len(r.visible) != 0 || len(r.seen) != 2 {
		t.Fatal("suppression lost on replay")
	}
	r = newReplica("cedar", public)
	wrong := reply()
	wrong.Record["parentHash"] = digest([]byte("other"))
	if !accept("bravo", "B1", root(), wrong.sign("bravo")) || !r.suppressed[replyID] {
		t.Fatal("wrong parent digest")
	}
}
