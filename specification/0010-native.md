# 0010 · Native TLS transport

A terminal reader can follow the same thread as an HTTPS reader. Both use the same account, membership, article IDs, cursors, retry rules and private read flags. A post first sent over one transport can be retried over the other without creating a duplicate.

This is an **optional companion** to wire version `0.1`. HTTPS remains required for servers. The [native draft](../ietf/draft-borror-nntp3-native-00.md) specifies the wire format. See the [worked exchange](../examples/native.md) and [independent test](../conformance/README.md#try-native-tls).

## Open a connection

1. Obtain the native hostname, TCP port and trust configuration directly from the operator. The HTTPS discovery object stays unchanged. Never infer an alternative address or transfer credentials based on a server ID alone.
2. Establish TLS 1.3 or later immediately. Verify the certificate and expected identity. Apply the same [hybrid policy](0006-security.md#optional-policy-for-hybrid-key-agreement) as on HTTPS when required. A failed handshake ends the attempt. There is no cleartext TCP mode, automatic fallback or legacy NNTP negotiation.
3. Expect `200 NNTP3 ready`, then send `HELLO 0.1`. Check the server ID, `versions` and `extensions` before sending any secret. Discover again on reconnect.
4. Send `AUTH token` and check the returned account. For a new account, redeem an invitation with `JOIN` first and then authenticate with the returned token. Check current authorization on **every** command.

## Map the operations

HTTPS paths below are relative to `/nntp3/0.1` except discovery. `g`, `m` and `id` are a group ID, membership ID and article UUID. Replace `object` with the same one-line JSON object used by the HTTPS operation. Use the same input limits, roles and error objects.

| Native command | HTTPS equivalent | Success |
| --- | --- | --- |
| `HELLO 0.1` | `GET /nntp3` at the origin | 200 discovery |
| `AUTH token` | Authenticate and `GET /me` | 200 identity |
| `ME` | `GET /me` | 200 identity |
| `JOIN object` | `POST /join` | 201 new account or 200 existing account |
| `GROUPS` | `GET /groups` | 200 memberships |
| `CREATE object` | `POST /groups` | 201 private group |
| `MEMBERS g` | `GET /groups/{g}/memberships` | 200 membership list |
| `INVITE g object` | `POST /groups/{g}/memberships` | 201 invitation |
| `REMOVE g m` | `DELETE /groups/{g}/memberships/{m}` | 204 |
| `SYNC g object` | `POST /groups/{g}/sync` | 200 page |
| `ARTICLE g id` | `GET /groups/{g}/articles/{id}` | 200 article |
| `POST g id object` | `PUT /groups/{g}/articles/{id}` | 201 created or 200 retry |
| `READ g id true` | `PUT /groups/{g}/articles/{id}/read` with `{"read":true}` | 204 |
| `WAIT g cursor` | `POST /groups/{g}/wait` with `since` | 200 change hint |
| `UPLOAD g hash n` | `PUT /groups/{g}/uploads/{hash}` | 204 |
| `DOWNLOAD g id hash` | `GET /groups/{g}/articles/{id}/attachments/{hash}` | 200 bytes |
| `LOGOUT` | `DELETE /session` | 204, session revoked |
| `QUIT` | Close the connection | 205 Goodbye, session preserved |

`SYNC g` means `SYNC g {}`. `READ` takes `true` or `false`. `WAIT` requires `wait-1`. Upload and download require `attachments-1`. An implementation can omit both extensions. The current mapping covers private groups only. Peer exchange uses the separate [federation protocol](0009-federation.md).

## Frame the stream

- Send one command at a time. Use uppercase verbs, single ASCII separators, UTF-8 and CRLF. Accept LF too. JSON strings escape line breaks. A request line can contain up to 524,544 octets, including up to 524,288 octets of JSON. Response lines can contain up to 16,777,216 octets. Exclude the terminator from the count.
- Read the three-digit status and its one-line JSON object. `204` stands alone. The greeting, `205 Goodbye` and `200 BYTES n` have literal text. Unknown or malformed framing ends the connection.
- Follow an upload header immediately with exactly `n` raw octets. A successful download uses `200 BYTES n` followed by its line ending and exactly `n` raw octets. No separator follows the bytes. Read from the same buffered stream. Check the file length and SHA-256 before using it.
- End a session with `LOGOUT` when the credential should stop working on every transport. Closing the socket preserves the session. A reader can open a second authenticated connection to wait for changes.

## Recover from interruptions

A lost reply to `POST` can leave the result uncertain. Keep the original UUID and exact decoded submission. On a trusted endpoint for the same server, check the account and current membership before retrying. A conflict gets `409 conflict`. A revoked grant gets `404 not_found`, even for an old cursor. After readmission the old cursor gets `409 reset`. Rebuild the index from the new membership without resending old drafts automatically.

Cached credentials stay bound to the enrolled endpoint. The protocol provides no default port or registered URI scheme. HEAT and the test client use `nntp://HOST:PORT` to select native TLS. This local convention can conflict with [traditional NNTP links](https://www.rfc-editor.org/rfc/rfc5538.html#section-3) in other software. CLI spelling, local sockets and interactive tools are implementation choices.
