# Line protocol

A reader opens a TCP connection and starts TLS immediately. Once the server has sent its greeting, each command receives one response. A private installation needs one listener and no HTTP service.

This is the **required server transport** for wire version `0.3`. See the [core draft](../../ietf/draft-borror-nntp3-04.md), [worked exchange](../../examples/line.md) and [independent client](../../conformance/README.md#try-the-line-protocol).

**Check server mode before credentials.** Require a top-level `mode` of `private` or `public` on every discovery. Display the [mode](../model.md#one-mode-per-server) and pin it to the server ID. Reject missing, unknown or changed values and a private advertisement of `federation-3`. A gateway must verify and preserve the upstream mode. Both modes use the same operations. Public posts require [explicit consent](../reader/articles.md#publish).

## Open a connection

1. Obtain the native hostname, TCP port and trust configuration directly from the operator. Never infer an alternative address or transfer credentials based on a server ID alone.
2. Establish TLS 1.3 or later immediately. Verify the certificate and expected identity. Apply the same [hybrid policy](../security.md#optional-policy-for-hybrid-key-agreement) when required. A failed handshake ends the attempt. There is no cleartext TCP mode, automatic fallback or legacy NNTP negotiation.
3. Expect `200 NNTP3 ready`, then send `HELLO 0.3`. Require `serverID`, `mode` and an entry for `0.3` listing this listener's extensions before sending any secret. The line protocol omits `basePath`. A minimal reply is `200 {"serverID":"s1","mode":"private","versions":{"0.3":{"extensions":[]}}}`. Discover again on reconnect.
4. Send `AUTH token` and check the returned account. For a new account, redeem an invitation with `JOIN` first and then authenticate with the returned token. A failed AUTH closes the connection. Commands requiring authentication before AUTH return 401 and close. A second AUTH on an authenticated connection is a protocol error. Check current authorization on **every** command.

## Map the operations

Substitute the group ID for `g`, membership ID for `m` and article UUID for `id`. Use a single JSON object for `object`. See the [HTTPS mapping](https.md#command-mapping) for a gateway.

| Command | Success |
| --- | --- |
| `HELLO 0.3` | 200 discovery |
| `AUTH token` | 200 identity |
| `ME` | 200 identity |
| `CHARTER g` | 200 group charter |
| `CHARTER g object` | 200 group charter |
| `PIN g id` | 200 group charter |
| `UNPIN g id` | 200 group charter |
| `FINGER` | 200 own profile |
| `FINGER g u` | 200 participant profile |
| `PLAN object` | 200 updated profile |
| `JOIN object` | 201 new account or 200 existing account |
| `GROUPS` | 200 memberships |
| `CREATE object` | 201 group |
| `MEMBERS g` | 200 membership list |
| `INVITE g object` | 201 invitation |
| `REMOVE g m` | 204 |
| `SYNC g object` | 200 page |
| `ARTICLE g id` | 200 article |
| `POST g id object` | 201 created or 200 retry |
| `READ g m id true` | 204 |
| `UPLOAD g m hash n` | 204 |
| `DOWNLOAD g id hash` | 200 bytes |
| `LOGOUT` | 204, session revoked |
| `QUIT` | 205 Goodbye, session preserved |

`SYNC g` means `SYNC g {}`. `READ` takes `true` or `false`. For `READ` and `UPLOAD`, `m` identifies the caller's intended membership. `POST` carries `membershipID` in its JSON. With `sync-wait-1`, `SYNC g7 {"since":"C2","wait":15}` waits for a normal page. Upload and download require `attachments-2`. CHARTER, PIN and UNPIN require [charter-1](../extensions/charters.md). FINGER and PLAN require [profiles-1](../extensions/profiles.md). A core implementation can omit all extensions. Peer exchange uses the separate [federation protocol](../federation/README.md).

## Frame the stream

- Send one command at a time. Use uppercase verbs, single ASCII separators, UTF-8 and CRLF. Accept LF too. JSON strings escape line breaks. A request line can contain up to 524,544 octets, including up to 524,288 octets of JSON. Response lines can contain up to 16,777,216 octets. Exclude the terminator from the count.
- Read the three-digit status and its one-line JSON object. `204` stands alone. The greeting, `205 Goodbye` and `200 BYTES n` have literal text. Unknown or malformed framing ends the connection.
- Follow an upload header immediately with exactly `n` raw octets. A successful download uses `200 BYTES n` followed by its line ending and exactly `n` raw octets. No separator follows the bytes. Read from the same buffered stream. Check the file length and SHA-256 before using it.
- End a session with `LOGOUT` when the credential should stop working on every transport. Closing the socket preserves the session. A reader can open a second authenticated connection to wait for changes.

## Recover from interruptions

A lost reply to `POST` can leave the result uncertain. Keep the original UUID and exact decoded submission. On a trusted endpoint for the same server, check the account and current membership before retrying. A conflict gets `409 conflict`. A revoked grant gets `404 not_found`, even for an old cursor. After readmission the old cursor gets `409 reset` and writes for the old membership get `409 membership_changed`. Rebuild the index from the new membership without resending old drafts automatically.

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
| 400 | `invalid_invite` | Unknown, expired, used or revoked invitation |
| 401 | `unauthorized` | Missing, invalid, expired or revoked session. Close the connection. |
| 403 | `forbidden` | The account lacks a permission on a visible resource |
| 404 | `not_found` | Unknown or inaccessible resource, including an unavailable parent |
| 409 | `conflict` | Duplicate group name, conflicting article ID, duplicate membership or other defined conflict |
| 409 | `membership_changed` | The write targets a different membership. Refresh the group list. |
| 409 | `upload_required` | Missing upload grant or size mismatch |
| 409 | `reset` | The reader must restart synchronization for a visible group |
| 413 | `too_large` | Request or text field exceeds its byte limit |
| 429 | `rate_limited` | Wait before retrying |
| 503 | `unavailable` | Temporary server failure |

For a well-framed command, check authentication before revealing resource information, membership before checking group-specific inputs or cursors, and role before looking up protected objects. Use identical `404` bodies for invisible and absent objects. A rejected 4xx operation leaves accounts, memberships, articles and reading state unchanged. Never echo secrets or hidden identifiers in errors.

A transport failure or 5xx can leave a write's outcome unknown. Retain the original article for [safe resubmission](../reader/articles.md). Reconcile current state before repeating other writes. Back off on repeated temporary failures. Never interpret a failure as an empty group list.
