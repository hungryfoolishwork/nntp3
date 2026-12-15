# Optional HTTPS mapping and gateway

An operator may expose the [core commands](line.md) through HTTPS directly or via a trusted gateway. See the [HTTPS draft](../../ietf/draft-borror-nntp3-https-03.md) and [complete conversation](../../examples/private-group.md).

All requests to this interface use HTTPS with [TLS 1.3 or later](../security.md). A private installation can use a private trust anchor. Verify the server name and certificate even on a local network. Complete the handshake before sending any request. Never follow redirects, send credentials to another origin or fall back to cleartext or legacy NNTP.

**Check server mode before credentials.** Require a top-level `mode` of `private` or `public` on every discovery. Display the [mode](../model.md#one-mode-per-server) and pin it to the server ID. Reject missing, unknown or changed values and a private advertisement of `federation-3`. A gateway must verify and preserve the upstream mode. Both modes use the same operations. Public posts require [explicit consent](../reader/articles.md#publish).

## Discovery

Start with an operator-supplied HTTPS discovery URL, for example `https://board.example/nntp3/discovery`. Send a GET without credentials. The server replies `200` with its stable ID and a map keyed by wire version.

```json
{
  "serverID": "s1",
  "mode": "private",
  "versions": {
    "0.3": {"basePath":"/nntp3/0.3","extensions":["attachments-2","sync-wait-1"]}
  }
}
```

1. Require `serverID`, `mode` and an entry for exactly `0.3`. Ignore other versions. The entry must contain a `basePath` and an `extensions` array of distinct strings. Stop before sending secrets, cursors or queued work on missing or invalid discovery.
2. Both the discovery path and `basePath` consist of one or more slash-prefixed segments matching `[A-Za-z0-9_-][A-Za-z0-9._-]*`. No credentials, authority in a path, escapes, empty segments, query or fragment are allowed. Append operation suffixes directly to `basePath` on the enrolled HTTPS origin. For the example, `GET /me` becomes `GET /nntp3/0.3/me`. No prefix is reserved.
3. Use only the selected version's extensions. A core-only server supplies `[]`. A public server offering [peer feeds](../federation/README.md) lists `federation-3` independently. Ignore unknown names and request extensions explicitly. Discovery cannot relax local transport policy.
4. Repeat discovery on reconnect. Require explicit enrollment after any change to the discovery URL, server ID or selected base path. Keys and certificates may rotate without changing the server ID.

Only the fields above are public. Exclude group names, accounts, counts, activity and administrative information. Servers also offering 0.1 keep its original discovery document on a separate path.

## Requests and responses

- Support HTTP/1.1 at minimum. Other HTTP versions carry the same operations. Paths are case-sensitive, with no trailing slash or query string. Substitute IDs directly for fields like `{g}`.
- Except for discovery and [creating an account by invitation](../reader/access.md#join), send `Authorization: Bearer TOKEN` with every request. Use the [Bearer header syntax](https://www.rfc-editor.org/rfc/rfc6750.html#section-2.1). Never use cookies, URLs or a cursor as credentials.
- Except for [explicit binary transfers](../extensions/attachments.md), use `Content-Type: application/json` and [UTF-8 JSON](https://www.rfc-editor.org/rfc/rfc8259.html) objects for all bodies. GET and DELETE have no request body. A `204` has no response body. Include `Cache-Control: no-store` on responses, including errors. Keep intentional offline copies in the appropriate account's private application storage.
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
| 409 | `charter_changed` | Stale group revision. Read the charter again before editing. |
| 409 | `pin_limit` | More than five pinned threads |
| 409 | `conflict` | Duplicate group name, conflicting article ID, duplicate membership or other defined conflict |
| 409 | `membership_changed` | The write targets a different membership. Refresh the group list. |
| 409 | `upload_required` | Missing upload grant or size mismatch |
| 409 | `reset` | The reader must restart synchronization for a visible group |
| 413 | `too_large` | Request or text field exceeds its byte limit |
| 415 | `unsupported_media_type` | A request body used the wrong media type |
| 429 | `rate_limited` | Wait before retrying |
| 503 | `unavailable` | Temporary server failure |

For a well-formed route, check authentication before revealing resource information, membership before checking group-specific inputs or cursors, and role before looking up protected objects. Use identical `404` bodies for invisible and absent objects. A rejected 4xx operation leaves accounts, memberships, articles and reading state unchanged. Never echo secrets or hidden identifiers in errors.

A transport failure or 5xx can leave a write's outcome unknown. Retain the original article for [safe resubmission](../reader/articles.md). Reconcile current state before repeating other writes. Respect `Retry-After` when present. Back off on repeated temporary failures. Never interpret a failure as an empty group list.

## Command mapping

CHARTER, PIN and UNPIN require [charter-1](../extensions/charters.md). Send `{}` for PIN and no body for UNPIN. FINGER and PLAN require [profiles-1](../extensions/profiles.md). Use the local author ID for `{u}`. Preserve authorization, no-store and replacement semantics at a gateway. Never forward reader lookups to peers.

HTTPS paths below are relative to the [discovered base path](#discovery) except discovery. `g`, `m` and `id` are a group ID, membership ID and article UUID. Replace `object` with the same one-line JSON object used by the HTTPS operation. Substitute the SHA-256 digest for `{sha256}`. Use the same input limits, roles and error objects.

| Command | HTTPS equivalent | Success |
| --- | --- | --- |
| `HELLO 0.3` | GET the discovery URL | 200 discovery |
| `AUTH token` | Authenticate and `GET /me` | 200 identity |
| `ME` | `GET /me` | 200 identity |
| `CHARTER g` | `GET /groups/{g}/charter` | 200 group charter |
| `CHARTER g object` | `POST /groups/{g}/charter` | 200 group charter |
| `PIN g id` | `PUT /groups/{g}/pins/{id}` | 200 group charter |
| `UNPIN g id` | `DELETE /groups/{g}/pins/{id}` | 200 group charter |
| `FINGER` | `GET /me/profile` | 200 own profile |
| `FINGER g u` | `GET /groups/{g}/profiles/{u}` | 200 participant profile |
| `PLAN object` | `PUT /me/profile` | 200 updated profile |
| `JOIN object` | `POST /join` | 201 new account or 200 existing account |
| `GROUPS` | `GET /groups` | 200 memberships |
| `CREATE object` | `POST /groups` | 201 group |
| `MEMBERS g` | `GET /groups/{g}/memberships` | 200 membership list |
| `INVITE g object` | `POST /groups/{g}/memberships` | 201 invitation |
| `REMOVE g m` | `DELETE /groups/{g}/memberships/{m}` | 204 |
| `SYNC g object` | `POST /groups/{g}/sync` | 200 page |
| `ARTICLE g id` | `GET /groups/{g}/articles/{id}` | 200 article |
| `POST g id object` | `PUT /groups/{g}/articles/{id}` | 201 created or 200 retry |
| `READ g m id true` | `PUT /groups/{g}/articles/{id}/read` with `membershipID` and `read:true` | 204 |
| `UPLOAD g m hash n` | `PUT /groups/{g}/memberships/{m}/uploads/{sha256}` | 204 |
| `DOWNLOAD g id hash` | `GET /groups/{g}/articles/{id}/attachments/{sha256}` | 200 bytes |
| `LOGOUT` | `DELETE /session` | 204, session revoked |
| `QUIT` | Close the connection | 205 Goodbye, session preserved |

Use `{}` for a short SYNC. For READ send `{"membershipID":"m2","read":true}` with the intended membership and boolean. Transfer files as `application/octet-stream` with no BYTES line. Return `Content-Disposition: attachment` on a successful download. Peer sessions are separate.

## Gateway

A gateway must use a configured upstream and validate its TLS identity and HELLO server ID before forwarding a secret. Advertise only extensions usable end to end. Authenticate each incoming request. A simple implementation opens a fresh upstream connection for each request. Keep anonymous joins separate and never reuse authorization across tokens. Close upstream after the reply. Only explicit session deletion maps to LOGOUT.

Preserve every membership precondition, article ID, descriptor, cursor and status. A failed upstream request can have committed. Return `503 unavailable` if possible and let the reader reconcile. Never replay an uncertain write on the reader's behalf. Enforce limits on both hops, including the 16,777,212-byte JSON response body limit. Protect gateway logs and apply the selected TLS policy on each connection.
