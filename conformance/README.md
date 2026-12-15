# Checking Draft 0.3

## Check the example offline

From the [draft root](../README.md), run the following with Python 3.

```sh
python3 conformance/check.py -v
```

The checker tests version selection and rejects unsafe base paths offline. It compares the [core exchange](../examples/line.md) to the [HTTPS mapping](../examples/private-group.md). It parses the HTTP examples and JSON blocks, follows the issued IDs and cursors, reconstructs the thread and checks Ada's unread list. It checks the duplicate reply, both devices' results after revocation and a delayed publication after readmission. It also checks the [federation exchange](../examples/federation.md) against the companion draft and [signing vector](testdata/federation.json), including the canonical record hash. This offline check makes no network requests. Signature and TLS verification run separately.

## Try the line protocol

Use Python 3.10 or later with assertions enabled. Run [line.py](line.py) against a **disposable** installation. It creates accounts, groups, memberships and articles. Supply the operator's trusted host, port and CA certificate. Pipe a temporary owner token on standard input. This test opens only native TCP/TLS connections.

```sh
python3 conformance/line.py nntp://127.0.0.1:7443 --ca cert.pem < owner-token
```

The test exercises the same cases as the HTTPS check, including revocation, readmission and delayed writes. It uses the shared suite's method and path names internally to select commands.

### Check both interfaces

The offline checker also checks the [line protocol retry transcript](../examples/native.md). For a live test, enable both listeners on a **disposable** board and explicitly authorize both endpoints to receive the same temporary owner token. The [independent client](native.py) needs Python 3.9 or later with TLS 1.3. The addresses below are examples. The test client uses `nntp://HOST:PORT` for the line protocol endpoint and requires an explicit port. The default exercise requires a private server. To test a fresh public server, add `--public` to authorize public redistribution of the test article and file. Both tests check rejection of incorrect consent, verify article origins and leave test data on the server.

```sh
python3 conformance/native.py https://127.0.0.1:8443/nntp3/discovery nntp://127.0.0.1:7443 --ca cert.pem < owner-token
```

| Case | What to verify |
| --- | --- |
| N1 | Both endpoints give the same server ID and account. Membership changes and invitation withdrawal are immediately visible. |
| N2 | Publish over the line protocol, repeat over HTTPS and alter the same ID. Expect 201, 200 and 409, with one creation. |
| N3 | Continue a cursor on the other transport. Set the read flag in both directions. Check waiting SYNC when available. |
| N4 | Exchange a file containing CRLF, NUL and command text. The following command must remain aligned. |
| N5 | An invalid cursor returns 409. A duplicate JSON field returns 400. QUIT leaves the token usable. |

The Python check covers the main exchange. Also try a dropped upload, an expired session while connected, a core-only server, certificate failure and downgrade refusal. Test a changed server ID before transmitting any secret. Compare the results with the [line protocol rules](../specification/transports/line.md).

### Check group charters and pins

On disposable groups advertising [charter-1](../specification/extensions/charters.md), the live clients check owner-only edits, stale revisions, idempotent pinning, read-state isolation, replies, revocation and mixed transport updates. Also race six different pins, verify only five succeed and reorder the five with a conditional update. Check that a second server sharing the feed sees none of these changes.

### Check personal profiles

On a disposable board advertising [profiles-1](../specification/extensions/profiles.md), the live clients write and clear test profiles. Use disposable accounts. The mixed test changes the owner profile and exercises opt-in on public servers. The single-transport tests check shared access and revocation.

| Case | Exercise | Expected result |
| --- | --- | --- |
| P1 | Look up yourself and an author in a common group, then remove access. | The scoped lookup now gives 404 even if another membership exists. |
| P2 | Repeat the same update, change consent, then clear. | Revisions advance on changes only. Cursors and read flags stay unchanged. Private servers reject consent. |
| P3 | Relay a signed update and a signed removal. Replay a stale record, modify the alias or send conflicting content. | The higher verified update wins and the withdrawal persists. Invalid records cannot resurrect a profile. |

## Try federation locally

Run from the repository root with Go 1.25 or later. The [test](federation_test.go) uses only the Go standard library and temporary loopback TCP listeners with mutually authenticated TLS. It checks peer identity, isolation from reader commands, PULL and counted FETCH replies. It creates no accounts and contacts no remote service.

```sh
go test -v conformance/federation_test.go
```

Three peers use independent certificates, mutual TLS 1.3 and X25519MLKEM768. Go checks the `federation-3` and [profile](testdata/profile.json) signing fixtures and exercises profile updates across three peers. To reproduce the test-only Ed25519 seed, take SHA-256 of the ASCII string `NNTP3 test key: alpha` without a newline. Never use these keys outside a test.

| Case | Exercise | Expected result |
| --- | --- | --- |
| F1 | Deliver Alpha's signed post both directly and through Bravo, then return a reply through Cedar. | One creation per article, independent peer cursors and no loop. |
| F2 | Request one record per page and poll at the end. | The next page carries the reply. The quiet cursor remains stable. |
| F3 | Request a different public feed or send a superseded distribution field. | Reject an unauthorized fetch with 404. Reject records outside the signed schema. |
| F4 | Fetch a file by the correct digest and the wrong article, revoke the peer, then grant access again. | Denied requests yield `404`. The old cursor yields `409` only after readmission. Replay preserves one creation. |
| F5 | Alter a signed body, use an untrusted origin, or present a signed collision. | Bad pages do not advance state. A collision is isolated and the accepted article stays intact. |
| F6 | Send a reply first, change the parent digest, or suppress the root and replay it. | Only a matching visible parent releases the reply. Suppression survives replay. |

The signed record tests also reject earlier formats and any `reader` or `membershipID` in the record or its article.

These checks use synthetic in-memory peers, fixed inputs and a limited JSON subset. Independent production servers still need the following tests.

- **F7.** Compare public and private discovery and verify that a private server has no peer channel. Use one group list on either server. A public posting requires explicit redistribution consent.
- **F8.** Interrupt storage during a page, revoke a grant during a file transfer and inject a corrupt file. Verify atomic recovery, file integrity, and the absence of reader changes for incomplete posts.
- **F9.** Rotate keys, revoke a signer and try a downgrade. Test malformed JSON, size limits and cross-language canonicalization. Run the [companion experiment](../ietf/draft-borror-nntp3-federation-04.md) between independent implementations.

## Exercise a live server

This section applies when the server offers HTTPS.

[live.py](live.py) is a small independent Python 3 client. Point it only at the discovery URL of a **disposable** Draft 0.3 installation. It creates groups, a guest account, memberships and articles that remain on the server. Pass the operator's token on stdin. The certificate must be trusted for the supplied origin.

```sh
python3 conformance/live.py https://127.0.0.1:8443/nntp3/discovery --ca cert.pem < owner-token
```

It checks discovery, access boundaries, invitation reuse, article identity, nested replies, pagination, read privacy, membership withdrawal and logout. When advertised, it also exercises waiting sync and attachment operations before and after removal. It tries both join forms, checks stale membership writes after readmission and rejects an unexpected discovery layout before sending a token. It needs no server code or access to the board’s storage. A passing run covers this scenario only.

## Try hybrid TLS locally

This optional experiment tests the [hybrid transport policy](../specification/security.md#optional-policy-for-hybrid-key-agreement) with two TLS libraries. From the same directory, run

```sh
python3 conformance/hybrid.py
```

The probe needs a POSIX system, an OpenSSL command-line tool, Python with `ssl.SSLContext.set_groups` and a Go toolchain exposing `tls.X25519MLKEM768` and `ConnectionState.CurveID`. Both TLS libraries must support the hybrid group. These tools are optional for implementing the protocol.

The [Python server](hybrid.py) creates a temporary ECDSA certificate and local socket pairs. The [Go client](testdata/tls_client.go) verifies the certificate and hostname. No port is opened. The test directory, keys and executable are temporary.

| Client group | Server group | Expected TLS 1.3 result |
| --- | --- | --- |
| Hybrid | Hybrid | A full handshake and a resumed handshake both negotiate `X25519MLKEM768` |
| X25519 | X25519 | Both succeed as a classical control |
| X25519 | Hybrid | Handshake refused |
| Hybrid | X25519 | Handshake refused |

The probe covers key agreement only. It uses classical certificate authentication and sends no NNTP requests. It cannot establish a deployment's proxy configuration, client retry behavior or archive security.

## Try independent implementations

Use a disposable installation, an operator-issued owner session and the trusted host, port and certificate configuration. Disable access to outside services. Use independently written clients for the owner and guest. Repeat with the clients swapped where their features permit. Use the real values each server returns. The short tokens and IDs in the example are placeholders.

Record the server and client versions, case ID, observed result and any rule the implementer had to guess. Keep credentials and private data out of reports. Distinguish **pass**, **fail** and **untested**. Record transport policy tests separately.

### Joining and isolation

| ID | Exercise | Expected result |
| --- | --- | --- |
| G1 | Discover anonymously, then call `GROUPS` without a session. | Discovery contains only the public fields. Listing returns `401` with a Bearer challenge. |
| G2 | Race two authorized requests for one group name. Try an unauthorized account and another server. | One 201 and one 409 on the first server. Unauthorized requests get 403 regardless of occupancy. A separate server can use the same name. |
| G3 | Redeem one invitation concurrently from two new clients. Repeat with expired and withdrawn invitations. | One account and membership activated. All other attempts get `400 invalid_invite`. |
| G4 | Join another group as an existing account with a reader grant. Try to post, invite and list members. | Same account ID, two memberships. Reading and personal flags work. All three privileged operations return `403`. |
| G5 | Revoke one session, then disable the account. Reuse open connections. | The revoked session immediately gets `401`. Disabling the account ends access on every device. Other accounts are unaffected. |
| G6 | Change the discovered server ID or mode, omit the mode or advertise only an unknown version. | The client stops before sending any token, invitation, queued write or cached cursor. |
| G7 · HTTPS | Advertise different base paths and extensions for two versions. Try a full URL, a double slash and a dot segment as the base path. | Only 0.3 capabilities apply. Invalid paths stop the client before credentials. |
| G8 | Redeem invitations into two distinct groups using both account forms. | Each result includes its own `group` with the promised `membershipID` and role. Only a new account receives a token. |

### Articles and synchronization

| ID | Exercise | Expected result |
| --- | --- | --- |
| A1 | Post two roots with identical subjects, then reply to a reply. | Separate threads. The nested reply points to its direct parent and inherits the correct root. |
| A2 | Supply a forged author or refer to a parent present only in another group. | `400 invalid_request` for the extra field and `404 not_found` for the unavailable parent. Neither creates a change. |
| A3 | Lose a publish response. Retry it, then change only the body and retry again. | `201`, `200`, `409 conflict`. Exactly one article, original time and one creation in sync. |
| A4 | Preview from two devices. Mark read on one, repeat, then mark unread. Observe from a third account. | Only the two actual transitions reach the other device. The third account's quiet cursor stays unchanged. |
| S1 | Start with an empty group. Publish after the first sync. | The initial empty page supplies a cursor that returns the new article on the next request. |
| S2 | Page a three-article snapshot one item at a time. Change a flag and post between pages. | Snapshot contains the original three in order. The flag update and fourth article follow without gaps. |
| S3 | Interrupt a page before saving it. Replay the old cursor. Then simulate lost server history. | Replay restores the same prefix. `409 reset` triggers a fresh index. No unsent draft is posted automatically. |
| S4 | Present another account's cursor while still a member. Remove and re-admit the reader, then try the old cursor. | Both requests get `409 reset`. The new membership has a distinct ID and fresh read flags. |

### Revocation

Use two active devices, one queued article and a cached page. Keep a second membership on the account.

| ID | Exercise | Expected result |
| --- | --- | --- |
| R1 | Remove the first membership. List groups, retrieve an article by saved ID, request the next page and retry a previously successful publish. | The group vanishes. All three group requests return the same `404 not_found`. The other group still works. |
| R2 | Race a post against removal. | Either the post committed under the valid grant before removal, or it failed. No commit under the revoked grant is possible. |
| R3 | Deliver an old response to the client after it learned of removal. | The view stays empty. No stale response revives the cache or triggers a queued write. |
| R4 | Disconnect before the new group list finishes. | The client retains the last complete view. A partial response cannot prove loss of membership. |
| R5 | Delay a new article, a retry, a read update and an upload across removal and readmission as a writer. | Old `membershipID` gets `409 membership_changed` even for a duplicate. Nothing changes. A fresh snapshot shows initial flags. |

### Optional extensions

Run positive cases for extensions present in discovery. Repeat the reader tests with a server offering neither. Ordinary reading and posting must still work.

| ID | Exercise | Expected result |
| --- | --- | --- |
| F1 | Upload the wrong bytes, then the correct bytes twice. Try publishing the hash as another writer. | Digest mismatch fails. Both correct uploads return `204`. The other writer gets `409 upload_required`. |
| F2 | Fetch a referenced file, try the same hash under an unrelated article, remove the membership and retry the original download. | Only the first request succeeds. Later requests return `404`. |
| F3 | Return corrupted bytes or a different length. Try saving over an existing path. | No unverified file is published. Existing files are untouched. |
| W1 | Post between completing sync and a long poll. | A sync with `wait` returns a normal page containing the article immediately. |
| W2 | Change another reader's flags, then withdraw the waiting membership. | No positive update for another reader's activity. The held request ends with `404`. |
| W3 | Disconnect a waiting client. Publish while it is away and reconnect. | After identity and membership checks the client resumes sync without marking anything read. |
| W4 | Wait on a quiet cursor for one second. Omit `since`, use `wait` outside 1–15 or try without support. | A quiet page has `more:false` and unchanged `cursor`. Each invalid option returns `400 invalid_request`. |

### Transport and key rotation

Use the [security chapter](../specification/security.md) to determine which cases apply. Inspect the TLS negotiation at the actual endpoints. Application JSON alone cannot establish a result.

| ID | Exercise | Expected result |
| --- | --- | --- |
| T1 · Core | Attempt cleartext, TLS 1.2, an untrusted certificate, a name mismatch and (on HTTPS) a redirect. | No token, invitation or article travels over an unacceptable connection or to the redirect target. No request uses early data. |
| T2 · Core | Rotate the TLS key and certificate under a trusted issuer for the same endpoint. | Server, account, group and article IDs are unchanged. Old threads and saved links still work. |
| T3 · Hybrid | Require hybrid agreement at both endpoints. Try a fresh connection and resumption. | Each accepted connection uses a fresh `X25519MLKEM768` exchange. A full handshake in place of resumption is acceptable. Record certificate authentication separately. |
| T4 · Hybrid | Pair a strict client with a classical-only server, then reverse the roles. Try reusing a weaker connection. | No application requests are accepted under the weaker negotiation. The client does not retry with weaker policy. |
| T5 · Hybrid | Terminate TLS at a proxy with a classical-only network hop to the backend. | The deployment fails the full-route hybrid policy even if the first hop passes. |

No implementation results are asserted by this document.
