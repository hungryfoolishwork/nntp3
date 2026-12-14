# 0002 · Transport

The core service is required. An operator can also offer the [native TLS companion](0010-native.md) on a different port. The rules below apply to the HTTPS interface.

All core requests use HTTPS with [TLS 1.3 or later](0006-security.md). A private installation can use a private trust anchor. Verify the server name and certificate even on a local network. Complete the handshake before sending any request. Never follow redirects, send credentials to another origin or fall back to cleartext or legacy NNTP.

## Discovery

Start with an operator-supplied HTTPS origin, such as `https://board.example`. Fetch `GET /nntp3` without credentials. The server replies `200` with a stable server ID, a list of version strings and a list of extension names.

```json
{"server":"s1","versions":["0.1"],"extensions":[]}
```

Only these fields are public. Exclude group names, accounts, counts, activity and administrative information. A client that cannot find the exact string `0.1` must stop before sending credentials for this draft. All remaining paths in the specification use the fixed prefix `/nntp3/0.1` on that origin. For example, `GET /me` means `GET /nntp3/0.1/me`.

Repeat discovery when reconnecting. A changed server ID requires explicit enrollment before sending any saved credentials or resuming cached work. Changing origins also requires explicit enrollment. Keys and certificates may rotate without changing the server ID.

A core-only server returns an empty list. A server offering attachments and live updates advertises `["attachments-1","wait-1"]`. A server offering [shared groups](0009-federation.md) also lists `federation-1` even when it offers neither of the other extensions. Ignore unknown advertisements. Use an extension only when the server advertises it and the client explicitly requests it. The discovery response cannot relax local transport policy.

**Design note.** A future `/.well-known/nntp3` entry would support general discovery. This proposal uses `/nntp3` while the name remains a candidate. [RFC 8615, section 3](https://www.rfc-editor.org/rfc/rfc8615.html#section-3) requires registration for a well-known URI.

## Requests and responses

- Support HTTP/1.1 at minimum. Other HTTP versions carry the same operations. Paths are case-sensitive, with no trailing slash or query string. Substitute IDs directly for fields like `{g}`.
- Except for discovery and [creating an account by invitation](0003-groups.md#join), send `Authorization: Bearer TOKEN` with every request. Use the [Bearer header syntax](https://www.rfc-editor.org/rfc/rfc6750.html#section-2.1). Never use cookies, URLs or a cursor as credentials.
- Except for [explicit binary transfers](0007-attachments.md), use `Content-Type: application/json` and [UTF-8 JSON](https://www.rfc-editor.org/rfc/rfc8259.html) objects for all bodies. GET and DELETE have no request body. A `204` has no response body. Include `Cache-Control: no-store` on responses, including errors. Keep intentional offline copies in the appropriate account's private application storage.
- Field names are case-sensitive. All listed fields are required unless marked optional. Reject duplicate keys, invalid Unicode, wrong types and unrecognized request fields. Clients ignore extra response fields. Stop processing a response with missing or malformed required data. Leave the saved cursor untouched.
- Measure text in UTF-8 bytes after JSON decoding. Preserve exact text. Timestamps use UTC to the second, like `2026-12-13T18:00:00Z`. A session or invitation expires when the server clock reaches its `expires` value. Order changes using cursors, never by comparing clocks.
- Request bodies may contain up to 512 KiB of JSON. Individual field limits still apply. Clients must be able to send and receive the maximum defined article using compact UTF-8 JSON. No request depends on a previous HTTP connection.

## Errors

The error body is a single object, for example `{"error":"not_found"}`. Use these pairs consistently across the API.

| HTTP | `error` | Meaning |
| --- | --- | --- |
| 400 | `invalid_request` | Malformed data, unsupported fields or invalid values |
| 400 | `invalid_invite` | Unknown, expired, used or revoked invitation |
| 401 | `unauthorized` | Missing, invalid, expired or revoked session. Include `WWW-Authenticate: Bearer`. |
| 403 | `forbidden` | The account lacks a permission on a visible resource |
| 404 | `not_found` | Unknown or inaccessible resource, including an unavailable parent |
| 409 | `conflict` | Conflicting article ID, duplicate membership or other defined conflict |
| 409 | `reset` | The reader must restart synchronization for a visible group |
| 413 | `too_large` | Request or text field exceeds its byte limit |
| 415 | `unsupported_media_type` | A request body used the wrong media type |
| 429 | `rate_limited` | Wait before retrying |
| 503 | `unavailable` | Temporary server failure |

For a well-formed route, check authentication before revealing resource information, membership before checking group-specific inputs or cursors, and role before looking up protected objects. Use identical `404` bodies for invisible and absent objects. A rejected 4xx operation leaves accounts, memberships, articles and reading state unchanged. Never echo secrets or hidden identifiers in errors.

A transport failure or 5xx can leave a write's outcome unknown. Retain the original article for [safe resubmission](0004-articles.md). Reconcile current state before repeating other writes. Respect `Retry-After` when present. Back off on repeated temporary failures. Never interpret a failure as an empty group list.
