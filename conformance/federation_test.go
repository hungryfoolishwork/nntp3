// Run with go test -v conformance/federation_test.go.
// Three loopback peers with fixed synthetic inputs. This is an executable
// example of federation-3, not a parser or a server for untrusted traffic.
package federation

import (
	"bufio"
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
	"os"
	"slices"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"
)

const (
	version   = "federation-3"
	public    = "3e5b6eb5-9259-45a4-a9cf-632df21f5032"
	otherFeed = "3e5b6eb5-9259-45a4-a9cf-632df21f5031"
	replyID   = "4ba57ce9-1021-4ee3-831a-a4ea4af86845"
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

// Each operator pins trusted signing origins and keys before starting the tests.
var trustedOrigins = []string{"alpha", "bravo"}

func (e envelope) valid(sharedGroupID string) bool {
	r := e.Record
	// Fixture format is closed. Reader state and access grants stay local.
	for key := range r {
		switch key {
		case "alg", "article", "format", "keyID", "originServerID", "parentHash", "sharedGroupID":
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
	if r["sharedGroupID"] != sharedGroupID || r["format"] != version || r["alg"] != "Ed25519" || r["keyID"] != "k1" || !slices.Contains(trustedOrigins, origin) {
		return false
	}
	if sharedGroupID != public {
		return false
	}

	sig, err := base64.RawURLEncoding.Strict().DecodeString(e.Signature)
	return err == nil && ed25519.Verify(signingKey(origin).Public().(ed25519.PublicKey), e.input(), sig)
}

// Each fixture replica models one shared group. A cursor belongs to one supplier.
type replica struct {
	sharedGroupID    string
	cursors          map[string]string
	visible, pending map[string]envelope
	seen             map[string]string
	suppressed       map[string]bool
	changes          []string
	conflicts        int
}

func newReplica(sharedGroupID string) *replica {
	return &replica{sharedGroupID: sharedGroupID, cursors: map[string]string{}, visible: map[string]envelope{},
		pending: map[string]envelope{}, seen: map[string]string{}, suppressed: map[string]bool{}}
}

func (r *replica) accept(supplier string, p page) bool {
	if p.Protocol != version || p.SharedGroupID != r.sharedGroupID || p.Cursor == "" || p.Records == nil ||
		(len(p.Records) > 0 && p.Cursor == r.cursors[supplier]) || (len(p.Records) == 0 && p.More) {
		return false
	}
	for _, e := range p.Records {
		if !e.valid(r.sharedGroupID) {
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
	name     string
	cert     tls.Certificate
	listener net.Listener
	mu       sync.Mutex
	// Each peer has at most one grant per shared group, with a generation.
	grants   map[[2]string]int
	history  []envelope
	profiles map[authorKey]envelope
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
		cfg := transport(p.cert)
		cfg.ClientAuth, cfg.ClientCAs = tls.RequireAndVerifyClientCert, roots
		p.listener = must(tls.Listen("tcp", "127.0.0.1:0", cfg))
		done := make(chan struct{})
		go func() {
			defer close(done)
			for {
				c, err := p.listener.Accept()
				if err != nil {
					return
				}
				p.session(c.(*tls.Conn), pins)
			}
		}()
		t.Cleanup(func() { p.listener.Close(); <-done })
	}
	return peers[0], peers[1], peers[2]
}

func (p *peer) session(c *tls.Conn, pins map[string]string) {
	defer c.Close()
	c.SetDeadline(time.Now().Add(5 * time.Second))
	if c.Handshake() != nil {
		return
	}
	state := c.ConnectionState()
	name := pins[digest(state.PeerCertificates[0].Raw)]
	if name == "" || state.DidResume || state.CurveID != tls.X25519MLKEM768 {
		return
	}
	io.WriteString(c, "200 NNTP3 ready\r\n")
	reader := bufio.NewReaderSize(c, 4104)
	ready := false
	for {
		line, err := reader.ReadSlice('\n')
		if err == bufio.ErrBufferFull {
			failure(c, 413, "too_large")
			return
		}
		if err != nil {
			return
		}
		text := strings.TrimSuffix(strings.TrimSuffix(string(line), "\n"), "\r")
		if text == "QUIT" {
			io.WriteString(c, "205 Goodbye\r\n")
			return
		}
		if !ready {
			id, ok := strings.CutPrefix(text, "PEER 0.3 ")
			if !ok || id == "" || strings.Contains(id, " ") {
				failure(c, 400, "invalid_request")
				return
			}
			if id != name {
				failure(c, 404, "not_found")
				return
			}
			fmt.Fprintf(c, "200 {\"serverID\":%q,\"protocol\":%q,\"extensions\":[\"profiles-1\"]}\r\n", p.name, version)
			ready = true
			continue
		}
		verb, obj, ok := strings.Cut(text, " ")
		if !ok || (verb != "PULL" && verb != "FETCH" && verb != "PROFILE") {
			failure(c, 400, "invalid_request")
			return
		}
		if len(obj) > 4096 {
			failure(c, 413, "too_large")
			return
		}
		var q request
		if json.Unmarshal([]byte(obj), &q) != nil || q.Protocol != version {
			failure(c, 400, "invalid_request")
			continue
		}
		p.serve(name, c, verb, q)
	}
}

func failure(w io.Writer, status int, reason string) {
	fmt.Fprintf(w, "%d {\"error\":%q}\r\n", status, reason)
}

type request struct {
	Protocol      string `json:"protocol"`
	SharedGroupID string `json:"sharedGroupID"`
	Since         string `json:"since,omitempty"`
	Limit         int    `json:"limit,omitempty"`
	ID            string `json:"id,omitempty"`
	SHA256        string `json:"sha256,omitempty"`
}

func (p *peer) serve(name string, w io.Writer, verb string, q request) {
	p.mu.Lock()
	defer p.mu.Unlock()
	g := p.grants[[2]string{name, q.SharedGroupID}]
	if g == 0 || q.SharedGroupID != public {
		failure(w, 404, "not_found")
		return
	}
	var feed []envelope
	for _, e := range p.history {
		if e.Record["sharedGroupID"] != q.SharedGroupID {
			continue
		}
		feed = append(feed, e)
		if verb == "PROFILE" && e.id() == q.ID {
			if signed, ok := p.profiles[articleAuthor(e)]; ok {
				fmt.Fprintf(w, "200 %s\r\n", encoded(signed))
				return
			}
		}
		if verb == "FETCH" && e.id() == q.ID {
			files, _ := e.article()["attachments"].([]any)
			for _, raw := range files {
				file, _ := raw.(map[string]any)
				if file["sha256"] == q.SHA256 && q.SHA256 == digest([]byte("abc")) {
					io.WriteString(w, "200 BYTES 3\r\nabc")
					return
				}
			}
		}
	}
	if verb != "PULL" {
		failure(w, 404, "not_found")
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
			failure(w, 409, "reset")
			return
		}
	}
	if q.Limit == 0 {
		q.Limit = 8
	}
	if q.Limit < 1 || q.Limit > 16 {
		failure(w, 400, "invalid_request")
		return
	}
	end := min(i+q.Limit, len(feed))
	fmt.Fprintf(w, "200 %s\r\n", encoded(page{version, q.SharedGroupID, append([]envelope{}, feed[i:end]...), cursor(end), end < len(feed)}))
}

func (p *peer) connect(t *testing.T, supplier *peer) (*tls.Conn, *bufio.Reader) {
	t.Helper()
	cfg := transport(p.cert)
	cfg.RootCAs = x509.NewCertPool()
	cfg.RootCAs.AddCert(supplier.cert.Leaf)
	c := must(tls.DialWithDialer(&net.Dialer{Timeout: 5 * time.Second}, "tcp", supplier.listener.Addr().String(), cfg))
	c.SetDeadline(time.Now().Add(5 * time.Second))
	state := c.ConnectionState()
	r := bufio.NewReader(io.LimitReader(c, (16<<20)+1024))
	if !supplier.cert.Leaf.Equal(state.PeerCertificates[0]) || state.DidResume || state.CurveID != tls.X25519MLKEM768 || must(r.ReadString('\n')) != "200 NNTP3 ready\r\n" {
		c.Close()
		t.Fatal("wrong peer, key agreement or greeting")
	}
	return c, r
}

func TestPeerIsolation(t *testing.T) {
	a, b, _ := network(t)
	for _, probe := range []struct{ cmd, expected string }{
		{"HELLO 0.3", "400 {\"error\":\"invalid_request\"}"},
		{"AUTH reader", "400 {\"error\":\"invalid_request\"}"},
		{"PULL {}", "400 {\"error\":\"invalid_request\"}"},
		{"PEER 0.3 cedar", "404 {\"error\":\"not_found\"}"},
	} {
		c, r := b.connect(t, a)
		fmt.Fprintf(c, "%s\r\n", probe.cmd)
		if got := must(r.ReadString('\n')); got != probe.expected+"\r\n" {
			t.Fatalf("unexpected peer reply %q", got)
		}
		if _, err := r.ReadByte(); err != io.EOF {
			t.Fatal("expected connection close")
		}
		c.Close()
	}
}

func (p *peer) exchange(t *testing.T, supplier *peer, q request, status int) []byte {
	t.Helper()
	c, r := p.connect(t, supplier)
	defer c.Close()
	fmt.Fprintf(c, "PEER 0.3 %s\r\n", p.name)
	var got struct {
		ServerID, Protocol string
		Extensions         []string
	}
	hello, ok := strings.CutPrefix(must(r.ReadString('\n')), "200 ")
	if !ok || json.Unmarshal([]byte(hello), &got) != nil || got.ServerID != supplier.name || got.Protocol != version {
		t.Fatalf("unexpected PEER reply %q", hello)
	}
	verb := "PULL"
	if q.ID != "" && q.SHA256 == "" {
		if !slices.Contains(got.Extensions, "profiles-1") {
			t.Fatal("supplier did not offer profile exchange")
		}
		verb = "PROFILE"
	} else if q.ID != "" {
		verb = "FETCH"
	}
	fmt.Fprintf(c, "%s %s\r\n", verb, encoded(q))
	line := must(r.ReadString('\n'))
	payload, ok := strings.CutPrefix(strings.TrimSuffix(line, "\r\n"), strconv.Itoa(status)+" ")
	if !ok || len(line) > 16777218 || !strings.HasSuffix(line, "\r\n") {
		t.Fatalf("bad response %q", line)
	}
	body := []byte(payload)
	if status == 200 && verb == "FETCH" {
		size := must(strconv.Atoi(strings.TrimPrefix(payload, "BYTES ")))
		if size < 0 || size > 16777216 || payload != "BYTES "+strconv.Itoa(size) {
			t.Fatal("invalid file frame")
		}
		body = make([]byte, size)
		must(io.ReadFull(r, body))
	}
	io.WriteString(c, "QUIT\r\n")
	if must(r.ReadString('\n')) != "205 Goodbye\r\n" {
		t.Fatal("invalid terminator")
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
	body := p.exchange(t, supplier, request{Protocol: version, SharedGroupID: sharedGroupID, Since: since, Limit: 1}, 200)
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
	atBravo := newReplica(public)
	if !atBravo.accept("alpha", first) || len(atBravo.visible) != 1 {
		t.Fatal("missing root at Bravo")
	}
	b.publish(atBravo.visible[root().id()])
	b.publish(reply())
	atCedar := newReplica(public)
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
	atAlpha := newReplica(public)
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

func TestPublicGrantsAndFiles(t *testing.T) {
	a, b, c := network(t)
	a.grant("bravo", public, 1)
	b.grant("cedar", public, 1)
	e := root()
	sum := digest([]byte("abc"))
	e.article()["attachments"] = []any{map[string]any{"name": "abc.txt", "description": "Letters", "size": 3, "sha256": sum}}
	a.publish(e.sign("alpha"))
	first := b.pull(t, a, public, "")
	r := newReplica(public)
	file := request{Protocol: version, SharedGroupID: public, ID: e.id(), SHA256: sum}
	if digest(b.exchange(t, a, file, 200)) != sum || !r.accept("alpha", first) {
		t.Fatal("public file delivery")
	}
	b.publish(r.visible[e.id()])
	if digest(c.exchange(t, b, file, 200)) != sum {
		t.Fatal("public relay")
	}
	c.exchange(t, a, file, 404)
	wrong := file
	wrong.ID = replyID
	b.exchange(t, a, wrong, 404)
	wrong = file
	wrong.SharedGroupID = otherFeed
	c.exchange(t, b, wrong, 404)
	c.exchange(t, b, request{Protocol: version, SharedGroupID: otherFeed, Since: first.Cursor}, 404)
	c.exchange(t, b, request{Protocol: version, SharedGroupID: public, Since: first.Cursor}, 409)
	a.grant("bravo", public, 0)
	old := request{Protocol: version, SharedGroupID: public, Since: first.Cursor}
	b.exchange(t, a, old, 404)
	b.exchange(t, a, file, 404)
	a.grant("bravo", public, 2)
	b.exchange(t, a, old, 409)
	delete(r.cursors, "alpha")
	if !r.accept("alpha", b.pull(t, a, public, "")) || len(r.changes) != 1 {
		t.Fatal("reset duplicated an article")
	}
}

func TestPublicationBoundary(t *testing.T) {
	for _, key := range []string{"reader", "membershipID", "distribution", "audience"} {
		for _, nested := range []bool{false, true} {
			e := root()
			target := e.Record
			if nested {
				target = e.article()
			}
			target[key] = "private"
			if e.sign("alpha").valid(public) {
				t.Fatalf("accepted %s in signed publication", key)
			}
		}
	}
	e := root()
	e.Record["format"] = "federation-2"
	if e.sign("alpha").valid(public) {
		t.Fatal("accepted an earlier record format")
	}
}

func TestVerificationAndModeration(t *testing.T) {
	r := newReplica(public)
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
	r = newReplica(public)
	r.suppressed[root().id()] = true
	if !accept("alpha", "A1", root()) || !accept("bravo", "B1", root(), reply()) || len(r.visible) != 0 || len(r.seen) != 2 {
		t.Fatal("suppression lost on replay")
	}
	r = newReplica(public)
	wrong := reply()
	wrong.Record["parentHash"] = digest([]byte("other"))
	if !accept("bravo", "B1", root(), wrong.sign("bravo")) || !r.suppressed[replyID] {
		t.Fatal("wrong parent digest")
	}
}

// Author aliases are independent in every group and at every origin.
type authorKey struct{ group, origin, alias string }

func articleAuthor(e envelope) authorKey {
	return authorKey{e.Record["sharedGroupID"].(string), e.Record["originServerID"].(string), e.article()["author"].(map[string]any)["id"].(string)}
}
func profileBytes(e envelope) []byte {
	return append([]byte("NNTP3 profiles-1\n"), encoded(e.Record)...)
}
func snapshot(key authorKey, revision float64, profile any) envelope {
	e := envelope{Record: map[string]any{
		"format": "profiles-1", "alg": "Ed25519", "keyID": "k1", "originServerID": key.origin,
		"sharedGroupID": key.group, "authorID": key.alias, "revision": revision, "profile": profile,
	}}
	e.Signature = base64.RawURLEncoding.EncodeToString(ed25519.Sign(signingKey(key.origin), profileBytes(e)))
	return e
}

// This fixture exercises text profiles and tombstones over real peer TLS.
// The caller has already accepted the referenced article into its local view.
func (p *peer) acceptProfile(article, e envelope) bool {
	key := articleAuthor(article)
	r := e.Record
	revision, ok := r["revision"].(float64)
	_, hasBody := r["profile"]
	if !ok || revision < 1 || revision >= 1<<53 || revision != float64(uint64(revision)) ||
		!hasBody || len(r) != 8 || r["format"] != "profiles-1" || r["alg"] != "Ed25519" || r["keyID"] != "k1" ||
		r["sharedGroupID"] != key.group || r["originServerID"] != key.origin || r["authorID"] != key.alias ||
		!slices.Contains(trustedOrigins, key.origin) {
		return false
	}
	sig, err := base64.RawURLEncoding.Strict().DecodeString(e.Signature)
	if err != nil || !ed25519.Verify(signingKey(key.origin).Public().(ed25519.PublicKey), profileBytes(e), sig) {
		return false
	}
	if body := r["profile"]; body != nil {
		obj, ok := body.(map[string]any)
		name, _ := obj["name"].(string)
		plan, _ := obj["plan"].(string)
		if !ok || len(obj) != 2 || name == "" || len(name) > 128 || plan == "" || len(plan) > 8192 {
			return false
		}
	}
	p.mu.Lock()
	defer p.mu.Unlock()
	if p.profiles == nil {
		p.profiles = make(map[authorKey]envelope)
	}
	if prev, ok := p.profiles[key]; ok {
		last := prev.Record["revision"].(float64)
		if revision <= last {
			return revision < last || bytes.Equal(encoded(prev.Record), encoded(r))
		}
	}
	p.profiles[key] = e
	return true
}

func TestProfileRelay(t *testing.T) {
	alpha, bravo, cedar := network(t)
	alpha.grant("bravo", public, 1)
	bravo.grant("cedar", public, 1)
	article := root()
	alpha.publish(article)
	first := bravo.pull(t, alpha, public, "")
	if len(first.Records) != 1 || !first.Records[0].valid(public) {
		t.Fatal("missing author article")
	}
	bravo.publish(first.Records[0])
	second := cedar.pull(t, bravo, public, "")
	if len(second.Records) != 1 || !second.Records[0].valid(public) {
		t.Fatal("missing relayed article")
	}
	key := articleAuthor(article)
	q := request{Protocol: version, SharedGroupID: public, ID: article.id()}
	bravo.exchange(t, alpha, q, 404)
	read := func(receiver, supplier *peer) envelope {
		var got envelope
		if err := json.Unmarshal(receiver.exchange(t, supplier, q, 200), &got); err != nil {
			t.Fatal(err)
		}
		return got
	}
	bio := func(text string) any { return map[string]any{"name": "Ada", "plan": text} }
	initial := snapshot(key, 1, bio("Collecting seeds."))
	var vector struct {
		PublicKey string
		Envelope  envelope
	}
	if err := json.Unmarshal(must(os.ReadFile("testdata/profile.json")), &vector); err != nil {
		t.Fatal(err)
	}
	if !bytes.Equal(encoded(vector.Envelope), encoded(initial)) ||
		!ed25519.Verify(must(base64.RawURLEncoding.DecodeString(vector.PublicKey)), profileBytes(initial), must(base64.RawURLEncoding.DecodeString(initial.Signature))) {
		t.Fatal("profile signing vector")
	}
	for _, next := range []envelope{initial, snapshot(key, 2, bio("Planting.")), snapshot(key, 3, nil)} {
		if !alpha.acceptProfile(article, next) || !bravo.acceptProfile(first.Records[0], read(bravo, alpha)) {
			t.Fatal("origin update")
		}
		relayed := read(cedar, bravo)
		if !bytes.Equal(encoded(relayed), encoded(next)) || !cedar.acceptProfile(second.Records[0], relayed) || !cedar.acceptProfile(second.Records[0], relayed) {
			t.Fatal("relay changed signature or duplicate rejected")
		}
		if !bytes.Equal(encoded(cedar.profiles[key]), encoded(next)) {
			t.Fatal("stale profile")
		}
	}
	if !cedar.acceptProfile(article, initial) || cedar.profiles[key].Record["profile"] != nil {
		t.Fatal("replay resurrected a cleared profile")
	}
	altered := snapshot(key, 4, bio("Edited"))
	altered.Record["profile"] = bio("Tampered")
	for _, bad := range []envelope{
		altered, snapshot(key, 3, bio("Conflict")), snapshot(authorKey{otherFeed, key.origin, key.alias}, 4, bio("Wrong group")),
		snapshot(authorKey{public, "bravo", key.alias}, 4, bio("Wrong origin")), snapshot(authorKey{public, key.origin, "other"}, 4, bio("Wrong alias")),
		snapshot(key, 4, map[string]any{"name": "Ada", "plan": "x", "accountID": "secret"}),
	} {
		if cedar.acceptProfile(article, bad) {
			t.Fatal("accepted invalid profile")
		}
	}
	if page := bravo.pull(t, alpha, public, first.Cursor); page.Cursor != first.Cursor || len(page.Records) != 0 {
		t.Fatal("profile advanced article feed")
	}
	cedar.exchange(t, alpha, q, 404)
	missing := q
	missing.ID = replyID
	bravo.exchange(t, alpha, missing, 404)
	bravo.grant("cedar", public, 0)
	cedar.exchange(t, bravo, q, 404)
}
