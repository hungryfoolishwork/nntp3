# Moving from wire version 0.1 to 0.2

NNTP 3.0 remains the project name. The working wire version is `0.2`. The [earlier drafts](../ietf/README.md#earlier-revisions) and the repository at `b0f6dd1` describe 0.1. Implementations can continue serving that version unchanged. The formats are incompatible.

## Connect

The server baseline is now [TCP with TLS](transports/line.md). Provision a host, explicit port and trust settings. Send `HELLO 0.2` after the greeting. Keep credentials bound to the enrolled endpoint. HTTPS is an optional mapping. Peer feeds use a separate mutually authenticated TCP/TLS listener with `PEER 0.2 serverID`, `PULL` and `FETCH`. Ordinary private groups remain local.

For HTTPS, provision the [discovery URL](transports/https.md#discovery) explicitly. On a dual-version server keep `GET /nntp3` and `/nntp3/0.1` for 0.1 clients. Use a separate URL for the new discovery document. For example, a server hosted under `/garden` could supply `https://board.example/garden/discovery` and return

```json
{
  "serverID": "s1",
  "versions": {
    "0.2": {"basePath":"/garden/api/0.2","extensions":["sync-wait-1"]}
  }
}
```

A client calls `GET /garden/api/0.2/me` after selecting `0.2`. Ignore other entries. Stop if this version is missing. On the [line protocol](transports/line.md), send `HELLO 0.2` and use only the advertised capabilities of that listener.

## Update the data model

| 0.1 | 0.2 |
| --- | --- |
| `server`, `membership` | `serverID`, `membershipID` |
| `parent`, `thread`, `published` | `parentID`, `threadID`, `publishedAt` |
| Flat article or summary with `read` | `article` and `reader` objects. Only retrieval includes `article.body`. |
| `state` in page results | `cursor`. Send it as `since` on the next request. |
| `/join` returns an account | Both forms also return the activated `group` with `membershipID` and `role`. |
| `origin`, `community`, `kid` | `originServerID`, `sharedGroupID`, `keyID` in the signed record |
| `private`, `federated-private`, `public` | `local`, `restricted`, `public` distribution. Access still depends on local membership. |

Object identifiers stay `id`. Keep existing IDs and personal flags when migrating the same installation. Start a new local index and cursor for the new version after verifying the endpoint, server, account and current memberships. Preserve drafts separately. Resolve uncertain writes against the original version before considering a new submission. Never replay drafts automatically under a new grant.

## Update writes and extensions

- Include the saved `membershipID` on publications and read updates. After readmission, the [same delayed write](../examples/private-group.md#8-rejoin-with-a-new-membership) now receives `409 membership_changed`. With no access the response remains `404`. An old cursor under a new grant still gets `409 reset`.
- With `attachments-2` the optional HTTPS interface stages files at `/groups/{g}/memberships/{m}/uploads/{sha256}`. The line commands are `UPLOAD g m hash n` and `READ g m id true` or `false`.
- Replace `wait-1`, `/wait` and `WAIT` with `sync-wait-1`. Supply `wait` on sync with `since`. Process the returned page directly. If unsupported, omit `wait` and poll.
- Configure `federation-2` separately. The signed format, prefix and record hashes changed. Keep older records and cursors separate. Renaming fields would invalidate their signatures and reply hashes. Start a new empty shared group with fresh consent. No automatic feed or history conversion is defined.
