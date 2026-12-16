# Line protocol

A reader opens a TCP connection and starts TLS immediately. Once the server has sent its greeting, each command receives one response. A private installation needs one listener and no HTTP service.

This is the **required server transport** for wire version `0.4`. See the [core draft](../../ietf/draft-borror-nntp3-05.md), [worked exchange](../../examples/line.md) and [independent client](../../conformance/README.md#try-the-line-protocol).

**Check server mode before credentials.** Require a top-level `mode` of `private` or `public` on every discovery. Display the [mode](../model.md#one-mode-per-server) and pin it to the server ID. Reject missing, unknown or changed values and a private advertisement of `federation-3`. A gateway must verify and preserve the upstream mode. Both modes use the same operations. Public posts require [explicit consent](../reader/articles.md#publish). A public server also lets anyone [read without an account](../reader/access.md#read-without-an-account).

## Open a connection

1. Obtain the native hostname, TCP port and trust configuration directly from the operator. Never infer an alternative address or transfer credentials based on a server ID alone.
2. Establish TLS 1.3 or later immediately. Verify the certificate and expected identity. Apply the same [hybrid policy](../security.md#optional-policy-for-hybrid-key-agreement) when required. A failed handshake ends the attempt. There is no cleartext TCP mode, automatic fallback or legacy NNTP negotiation.
3. Expect `200 NNTP3 ready`, then send `HELLO 0.4`. Require `serverID`, `mode` and an entry for `0.4` listing this listener's extensions before sending any secret. The line protocol omits `basePath`. A minimal reply is `200 {"serverID":"s1","mode":"private","versions":{"0.4":{"extensions":[]}}}`. Discover again on reconnect.
4. Send `AUTH token` and check the returned account. For a new account, redeem an invitation with `JOIN` before any AUTH and then authenticate with the returned token. On a public server the [reading commands](../reader/access.md#read-without-an-account) need no AUTH. AUTH may still follow them later on the same connection, exactly as it may follow JOIN. A failed AUTH closes the connection. Commands requiring authentication before AUTH return 401 and close. That set of commands is smaller on a public server. A second AUTH on an authenticated connection is a protocol error. Check current authorization on **every** command.

## Map the operations

Substitute the group ID for `g`, account ID for `u`, invitation ID for `i` and article UUID for `id`. Use a single JSON object for `object`. See the [HTTPS mapping](https.md#command-mapping) for a gateway.

| Command | Success |
| --- | --- |
| `HELLO 0.4` | 200 discovery |
| `AUTH token` | 200 identity |
| `ME` | 200 identity |
| `CHARTER g` | 200 group charter |
| `CHARTER g object` | 200 group charter |
| `PIN g id` | 200 group charter |
| `UNPIN g id` | 200 group charter |
| `OWNER g u` | 200 group charter |
| `DISOWN g u` | 200 group charter |
| `FINGER` | 200 own profile |
| `FINGER g u` | 200 author profile |
| `PLAN object` | 200 updated profile |
| `JOIN object` | 201 new account |
| `INVITE` | 201 invitation |
| `INVITES` | 200 pending invitations |
| `UNINVITE i` | 204 |
| `GROUPS` | 200 all groups |
| `CREATE object` | 201 group |
| `SYNC g object` | 200 page |
| `ARTICLE g id` | 200 article |
| `POST g id object` | 201 created or 200 retry |
| `READ g id true` | 204 |
| `UPLOAD g hash n` | 204 |
| `DOWNLOAD g id hash` | 200 bytes |
| `LOGOUT` | 204, session revoked |
| `QUIT` | 205 Goodbye, session preserved |

`SYNC g` means `SYNC g {}`. `READ` takes `true` or `false`. `INVITE` takes no argument. Send `JOIN` without a session. On a public server GROUPS, SYNC, ARTICLE, DOWNLOAD, `CHARTER g` and `FINGER g u` also work [without a session](../reader/access.md#read-without-an-account). With `sync-wait-1`, `SYNC g7 {"since":"C2","wait":15}` waits for a normal page. UPLOAD and DOWNLOAD require [attachments-3](../extensions/attachments.md). CHARTER, PIN, UNPIN, OWNER and DISOWN require [charter-2](../extensions/charters.md). FINGER and PLAN require [profiles-1](../extensions/profiles.md). A core implementation can omit all extensions. Peer exchange uses the separate [federation protocol](../federation/README.md).

## Frame the stream

- Send one command at a time. Use uppercase verbs, single ASCII separators, UTF-8 and CRLF. Accept LF too. JSON strings escape line breaks. A request line can contain up to 524,544 octets, including up to 524,288 octets of JSON. Response lines can contain up to 16,777,216 octets. Exclude the terminator from the count.
- Read the three-digit status and its one-line JSON object. `204` stands alone. The greeting, `205 Goodbye` and `200 BYTES n` have literal text. Unknown or malformed framing ends the connection.
- Follow an upload header immediately with exactly `n` raw octets. A successful download uses `200 BYTES n` followed by its line ending and exactly `n` raw octets. No separator follows the bytes. Read from the same buffered stream. Check the file length and SHA-256 before using it.
- End a session with `LOGOUT` when the credential should stop working on every transport. Closing the socket preserves the session. A reader can open a second authenticated connection to wait for changes.

## Recover from interruptions

A lost reply to `POST` can leave the result uncertain. Keep the original UUID and exact decoded submission. On a trusted endpoint for the same server, check the account and group before retrying. A conflict gets `409 conflict`. A disabled account gets `401 unauthorized` for every command, even with an old cursor. Stop authenticated work and never replay queued writes automatically. On a public server that person can still [read without an account](../reader/access.md#read-without-an-account) on a new connection. After the operator re-enables the account and issues a new session, the saved cursor continues. An expired or unrecognized cursor gets `409 reset`. Rebuild the index without resending old drafts automatically.

Cached credentials stay bound to the enrolled endpoint. The protocol provides no default port or registered URI scheme. HEAT and the test client use `nntp://HOST:PORT` to select native TLS. This local convention can conflict with [traditional NNTP links](https://www.rfc-editor.org/rfc/rfc5538.html#section-3) in other software. CLI spelling, local sockets and interactive tools are implementation choices.

## JSON values

- Field names are case-sensitive. All listed fields are required unless marked optional. Reject duplicate keys, invalid Unicode, wrong types and unrecognized request fields. Clients ignore extra response fields. Stop processing a response with missing or malformed required data. Leave the saved cursor untouched.
- Measure text in UTF-8 bytes after JSON decoding. Preserve exact text. Timestamps use UTC to the second, like `2026-12-13T18:00:00Z`. A session or invitation expires when the server clock reaches its `expires` value. Order changes using cursors, never by comparing clocks.
- Request bodies may contain up to 512 KiB of JSON. Individual field limits still apply. Clients must be able to send and receive the maximum defined article using compact UTF-8 JSON.

## Errors

The error body is a single object, for example `{"error":"not_found"}`. Use these pairs consistently across the API.

| Code | `error` | Meaning |
| --- | --- | --- |
| 400 | `invalid_request` | Malformed data, unsupported fields or invalid values |
| 400 | `invalid_invite` | Unknown, expired, used or withdrawn invitation |
| 401 | `unauthorized` | Invalid, expired or revoked session, a disabled account, or no session where one is required. Close the connection. |
| 403 | `forbidden` | The account lacks `canCreateGroups`, `canInvite` or ownership of the group |
| 404 | `not_found` | The group, article, parent, file, pending invitation or enabled account does not exist |
| 409 | `conflict` | Duplicate group name, conflicting article ID, a JOIN that carries a session, removing a group's last owner or other defined conflict |
| 409 | `upload_required` | Missing upload permission or size mismatch |
| 409 | `reset` | The reader must restart synchronization for the group |
| 413 | `too_large` | Request or text field exceeds its byte limit |
| 429 | `rate_limited` | Wait before retrying |
| 503 | `unavailable` | Temporary server failure |

For a well-framed command, check authentication before revealing resource information. On a public server, check instead whether a command sent without a session is [open to anonymous readers](../reader/access.md#read-without-an-account). Then check the caller's permission (`canInvite`, `canCreateGroups` or group ownership) before looking up protected objects. Use the same `404` body for every absent object. A rejected 4xx operation leaves accounts, invitations, groups, articles and reading state unchanged. Never echo secrets in errors.

A transport failure or 5xx can leave a write's outcome unknown. Retain the original article for [safe resubmission](../reader/articles.md). Reconcile current state before repeating other writes. Back off on repeated temporary failures. Never interpret a failure as an empty group list.
