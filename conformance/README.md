# Checking Draft 0.4

## Check the example offline

From the [draft root](../README.md), run the following with Python 3.

```sh
python3 conformance/check.py -v
```

The checker tests version selection and rejects unsafe base paths offline. It compares the [core exchange](../examples/line.md) to the [HTTPS mapping](../examples/private-group.md). It parses the HTTP examples and JSON blocks, follows the issued IDs and cursors, reconstructs the thread and checks Ada's unread list. It checks the reused invitation, the duplicate reply, the withdrawn invitation, both devices' `401` after Ada's account is disabled and her saved cursor under a new session. It also checks the [federation exchange](../examples/federation.md) against the companion draft and [signing vector](testdata/federation.json), including the canonical record hash. This offline check makes no network requests. Signature and TLS verification run separately.

## Try the line protocol

Use Python 3.10 or later with assertions enabled. Run [line.py](line.py) against a **disposable** installation. It creates accounts, groups, invitations and articles. Supply the operator's trusted host, port and CA certificate. Pipe a temporary token for an account that can create groups and invite on standard input. This test opens only native TCP/TLS connections.

```sh
python3 conformance/line.py nntp://127.0.0.1:7443 --ca cert.pem < owner-token
```

The test exercises the same cases as the HTTPS check, including invitation reuse and withdrawal, a join that carries a session and access to every group. It uses the shared suite's method and path names internally to select commands.

### Check both interfaces

The offline checker also checks the [line protocol retry transcript](../examples/native.md). For a live test, enable both listeners on a **disposable** board and explicitly authorize both endpoints to receive the same temporary token. The [independent client](native.py) needs Python 3.9 or later with TLS 1.3. The addresses below are examples. The test client uses `nntp://HOST:PORT` for the line protocol endpoint and requires an explicit port. The default exercise requires a private server. To test a fresh public server, add `--public` to authorize public redistribution of the test article and file. Both tests check rejection of incorrect consent, verify article origins and leave test data on the server. With `--public` the client also checks [anonymous reading](../specification/reader/access.md#read-without-an-account) on both transports. The private runs check that anonymous reading is refused.

```sh
python3 conformance/native.py https://127.0.0.1:8443/nntp3/discovery nntp://127.0.0.1:7443 --ca cert.pem < owner-token
```

| Case | What to verify |
| --- | --- |
| N1 | Both endpoints give the same server ID, account and permissions. A new group, a new account and a withdrawn invitation are immediately visible on the other transport. |
| N2 | Publish over the line protocol, repeat over HTTPS and alter the same ID. Expect 201, 200 and 409, with one creation. |
| N3 | Continue a cursor on the other transport. Set the read flag in both directions. Check waiting SYNC when available. |
| N4 | Exchange a file containing CRLF, NUL and command text. The following command must remain aligned. |
| N5 | An invalid cursor returns 409. A duplicate JSON field returns 400. QUIT leaves the token usable. |
| N6 | With `--public`, anonymous reading works on both transports. On a private server it is refused with 401. |

The Python check covers the main exchange. Also try a dropped upload, an expired session while connected, an account disabled while connected, a core-only server, certificate failure and downgrade refusal. Test a changed server ID before transmitting any secret. Compare the results with the [line protocol rules](../specification/transports/line.md).

### Check group charters, owners and pins

On disposable groups advertising [charter-2](../specification/extensions/charters.md), the live clients check that any account can read a charter and that only an owner can edit it. They also check stale revisions, idempotent pinning, adding and removing an owner, keeping the last owner, read-state isolation, replies and mixed transport updates. Also race six different pins, verify only five succeed and reorder the five with a conditional update. Add a seventeenth owner. Check that a second server sharing the feed sees none of these changes.

### Check personal profiles

On a disposable board advertising [profiles-1](../specification/extensions/profiles.md), the live clients write and clear test profiles. Use disposable accounts. The mixed test changes the first account's profile and exercises opt-in on public servers. The single-transport tests check that another account can look up an author.

| Case | Exercise | Expected result |
| --- | --- | --- |
| P1 | Look up yourself, then another author by group and author ID. Repeat with a group that does not exist and after the operator disables the author. | Any account can read the profile. The missing group and the disabled author both give 404. |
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

The signed record tests also reject earlier formats and any `reader` state or local account ID in the record or its article.

These checks use synthetic in-memory peers, fixed inputs and a limited JSON subset. Independent production servers still need the following tests.

- **F7.** Compare public and private discovery and verify that a private server has no peer channel. Use one group list on either server. A public posting requires explicit redistribution consent.
- **F8.** Interrupt storage during a page, revoke a grant during a file transfer and inject a corrupt file. Verify atomic recovery, file integrity, and the absence of reader changes for incomplete posts.
- **F9.** Rotate keys, revoke a signer and try a downgrade. Test malformed JSON, size limits and cross-language canonicalization. Run the [companion experiment](../ietf/draft-borror-nntp3-federation-05.md) between independent implementations.

## Exercise a live server

This section applies when the server offers HTTPS.

[live.py](live.py) is a small independent Python 3 client. Point it only at the discovery URL of a **disposable** Draft 0.4 installation. It creates groups, a guest account, invitations and articles that remain on the server. Pass a token for an account that can create groups and invite on stdin. The certificate must be trusted for the supplied origin.

```sh
python3 conformance/live.py https://127.0.0.1:8443/nntp3/discovery --ca cert.pem < owner-token
```

It checks discovery, both permissions, invitation reuse, listing and withdrawal, access to every group, article identity, nested replies, pagination, read privacy, a later account's unread history and logout. When advertised, it also exercises waiting sync and attachment operations. It tries a join with and without a session and rejects an unexpected discovery layout before sending a token. It requires a private server and checks that reading without a session is refused. Disabling an account is a local operator action, so run those cases by hand. It needs no server code or access to the board’s storage. A passing run covers this scenario only.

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

Use a disposable installation, an operator-issued session for the first account and the trusted host, port and certificate configuration. Disable access to outside services. Use independently written clients for the first account and the guest. Repeat with the clients swapped where their features permit. Use the real values each server returns. The short tokens and IDs in the example are placeholders.

Record the server and client versions, case ID, observed result and any rule the implementer had to guess. Keep credentials and private data out of reports. Distinguish **pass**, **fail** and **untested**. Record transport policy tests separately.

### Joining and access

Cases marked Public need a disposable public server and cover [reading without an account](../specification/reader/access.md#read-without-an-account). G1 and G16 need a private server.

| ID | Exercise | Expected result |
| --- | --- | --- |
| G1 | Discover anonymously, then call `GROUPS` without a session on a private server. | Discovery contains only the public fields. Listing returns `401` with a Bearer challenge. |
| G2 | Race two requests with `canCreateGroups` for one group name. Try an account without the permission and another server. | One 201 and one 409 on the first server. The account without the permission gets 403 regardless of occupancy. A separate server can use the same name. |
| G3 | Redeem one invitation concurrently from two new clients. Repeat with expired and withdrawn invitations and with one whose issuer lost `canInvite`. | One account is created with a token and no `group`. All other attempts get `400 invalid_invite`. |
| G4 | As the new account, check identity, list groups and post in a group created before it joined. Try CREATE, INVITE, INVITES and UNINVITE. | Both permissions are false. Every group is listed and open for reading, posting and personal flags. All four privileged operations return `403`. |
| G5 | Revoke one session, then disable the account. Reuse open connections, including a waiting SYNC. | The revoked session immediately gets `401`. Disabling the account ends its sessions on every device with `401`. Other accounts are unaffected. |
| G6 | Change the discovered server ID or mode, omit the mode or advertise only an unknown version. | The client stops before sending any token, invitation, queued write or cached cursor. |
| G7 · HTTPS | Advertise different base paths and extensions for two versions. Try a full URL, a double slash and a dot segment as the base path. | Only 0.4 capabilities apply. Invalid paths stop the client before credentials. |
| G8 | Send JOIN with a valid session and a pending invitation, then with an invalid session. Redeem the same invitation with no session. | `409 conflict`, then `401`. No second account appears. The invitation stays pending and the last join returns `201`. |
| G9 | Issue invitations from two accounts. List them, withdraw one as the other inviter, then withdraw it again and redeem both. | `INVITES` shows both with `invitedBy` and no secret. The first `UNINVITE` returns `204` and the second `404`. The withdrawn secret gets `400 invalid_invite`. |
| G10 | Have the operator grant and then withdraw `canInvite` and `canCreateGroups` for a second account. | `ME` reports each change. INVITE and CREATE follow it, returning `403` once withdrawn. |
| G11 · Public | Without a session, call `GROUPS`, page through `SYNC` with `since` and `limit` and retrieve an article. Have an account mark that article read, then sync again without a session. Send AUTH on the same line connection. | Each request succeeds with the usual shapes. Every `reader` is `{"read":false}`. Each article appears once in publication order and the read flag change adds nothing. The later AUTH succeeds. |
| G12 · Public | With the extensions advertised and no session, send DOWNLOAD, `CHARTER g`, `FINGER g u` for a profile with `redistribute` true and for one without, and SYNC with `wait`. | The file, the whole charter with its owners and the redistributable profile are returned. The other profile gets `404`, the same as an unknown author. The wait returns a normal page when an article is published. |
| G13 · Public | Without a session, send ME, LOGOUT, CREATE, INVITE, INVITES, UNINVITE, POST, READ, UPLOAD, CHARTER with an object, PIN, UNPIN, OWNER, DISOWN, FINGER with no arguments and PLAN. | Each returns `401` and changes nothing. The line protocol closes the connection each time. |
| G14 · Public | Send `GROUPS` and `SYNC` with an invalid token, an expired or revoked token and the token of a disabled account. Repeat with no token. | Each bad token gets `401` and is never treated as anonymous. The requests with no token succeed. |
| G15 · Public | Present an account's cursor without a session and an anonymous cursor with a session. Then use each cursor where it was issued. | Both misbound cursors get `409 reset`. The account's cursor continues with its session and the anonymous cursor without one. |
| G16 · Private | Without a session, send GROUPS, SYNC, ARTICLE, DOWNLOAD, `CHARTER g` and `FINGER g u` for a real group and for an unknown one. | Every request gets the same `401` before any lookup. Nothing reveals whether the group, article or file exists. |

### Articles and synchronization

| ID | Exercise | Expected result |
| --- | --- | --- |
| A1 | Post two roots with identical subjects, then reply to a reply. | Separate threads. The nested reply points to its direct parent and inherits the correct root. |
| A2 | Supply a forged author or refer to a parent present only in another group. | `400 invalid_request` for the extra field and `404 not_found` for the unavailable parent. Neither creates a change. |
| A3 | Lose a publish response. Retry it, then change only the body and retry again. | `201`, `200`, `409 conflict`. Exactly one article, original time and one creation in sync. |
| A4 | Preview from two devices. Mark read on one, repeat, then mark unread. Observe from another account. | Only the two actual transitions reach the other device. The other account's quiet cursor stays unchanged. |
| A5 | Create an account after three articles exist. Take its first snapshot. | All three appear unread for the new account. No other account's flags change. |
| S1 | Start with an empty group. Publish after the first sync. | The initial empty page supplies a cursor that returns the new article on the next request. |
| S2 | Page a three-article snapshot one item at a time. Change a flag and post between pages. | Snapshot contains the original three in order. The flag update and fourth article follow without gaps. |
| S3 | Interrupt a page before saving it. Replay the old cursor. Then simulate lost server history. | Replay restores the same prefix. `409 reset` triggers a fresh index. No unsent draft is posted automatically. |
| S4 | Present another account's cursor and a cursor from another group. Use a saved cursor from a second device and after a new session. | Both misbound cursors get `409 reset`. The account's own cursor continues on every device and session. |

### Disabled accounts

Use two active devices, one queued article and a cached page. Keep a second account enabled. The operator disables and re-enables the first account locally.

| ID | Exercise | Expected result |
| --- | --- | --- |
| R1 | Disable the account. From both devices list groups, retrieve an article by saved ID, request the next page and retry a previously successful publish. | Every request returns the same `401 unauthorized` on each transport. The second account still works and still sees the first account's articles. |
| R2 | Race a post against disabling. | Either the post committed before the account was disabled, or it failed with `401`. No commit for a disabled account is possible. |
| R3 | Deliver an old response to the client after it received `401`. | The client stays signed out. No stale response revives the session or triggers a queued write. |
| R4 | Disconnect before the new group list finishes. | The client retains the last complete view. A partial response cannot prove that a group is gone. |
| R5 | Re-enable the account and issue a new session. Try the old token, then use the new one with the saved cursor, a retry of an accepted article and the queued article. | The old token gets `401`. The cursor continues with read flags intact and the retry returns `200`. The queued article waits for the author's decision. |

### Optional extensions

Run positive cases for extensions present in discovery. Repeat the reader tests with a server offering neither. Ordinary reading and posting must still work.

| ID | Exercise | Expected result |
| --- | --- | --- |
| F1 | Upload the wrong bytes, then the correct bytes twice. Try publishing the hash as another account. Disable and re-enable the uploader, then publish. | Digest mismatch fails. Both correct uploads return `204`. The other account and the re-enabled uploader get `409 upload_required`. |
| F2 | Fetch a referenced file as an account that did not upload it. Try the same hash under an unrelated article. Disable the account and retry the original download. | The first request succeeds. The unrelated article returns `404`. The disabled account gets `401`. |
| F3 | Return corrupted bytes or a different length. Try saving over an existing path. | No unverified file is published. Existing files are untouched. |
| W1 | Post between completing sync and a long poll. | A sync with `wait` returns a normal page containing the article immediately. |
| W2 | Change another reader's flags, then disable the waiting account. | No positive update for another reader's activity. The held request ends with `401`. |
| W3 | Disconnect a waiting client. Publish while it is away and reconnect. | After identity and group list checks the client resumes sync without marking anything read. |
| W4 | Wait on a quiet cursor for one second. Omit `since`, use `wait` outside 1–15 or try without support. | A quiet page has `more:false` and unchanged `cursor`. Each invalid option returns `400 invalid_request`. |
| C1 | As an account that owns nothing, read a charter. Try CHARTER with an object, PIN, UNPIN, OWNER and DISOWN. | The read shows the creator as the only owner. Each write returns `403` and changes nothing. |
| C2 | Add a second owner twice. Let the second owner remove the first, then try to remove the last owner. | The revision advances once per actual change and the repeat returns the same record. The last removal gets `409 conflict`. |
| C3 | Name an unknown or disabled account as owner, add a seventeenth owner and send `owners` inside a CHARTER object. | `404`, `409 owner_limit` and `400`. The owner list is unchanged and no sync event appears. |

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
