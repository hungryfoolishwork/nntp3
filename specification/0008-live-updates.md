# 0008 · Live updates

**Optional extension · `wait-1`**

A live update lets a running reader notice a new post without the user pressing Refresh. For example, Ada leaves a thread open on her laptop. When Nathan replies, the reader can add one unread entry or show a local alert. Nathan never learns whether Ada saw it.

The server holds one ordinary HTTPS request until there is something to fetch or the wait times out. The response carries a hint. [Synchronization](0005-synchronization.md) remains the only source of changes. No central notification service, device registration or background delivery to a closed application is involved.

## Wait for one group

Advertise `wait-1` in [discovery](0002-transport.md). Clients without support continue to poll sync. If the server lacks support, a client can poll sync on a timer or refresh on demand.

1. Synchronize the group through a page with `more:false`. Save its `state` with the page.
2. Send `POST /groups/{g}/wait` with exactly one field, `since`, containing that cursor. The example omits common HTTP framing.
3. When `changed` is true, resume sync at the saved cursor, process all pages and wait again. When false, the same cursor can be reused. The wait itself never advances a cursor or marks anything read.

```http
POST /nntp3/0.1/groups/g7/wait HTTP/1.1
Authorization: Bearer ADA
Content-Type: application/json

{"since":"C2"}

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"changed":true}
```

If sync from that cursor would already yield a change, return immediately. Otherwise wait up to 15 seconds, then return `200` with `{"changed":false}` if still quiet. Check again before sleeping or register the waiter before checking. A publication between the last sync and the wait must never be missed. A client may close a wait at any time. Release server resources on disconnect.

A change includes a new article or an update to this membership's own read flags. Another member's reading activity and other groups must never produce a positive result. A server must recheck access before replying, including when a session expires or membership is withdrawn during a wait.

| Condition | Result | Client behavior |
| --- | --- | --- |
| Missing or malformed cursor | `400 invalid_request` | Correct the request. |
| Invalidated session | `401 unauthorized` | Stop and authenticate again. |
| Missing group or removed membership | `404 not_found` | Stop waiting and retire the cached view. |
| Unusable cursor on an accessible group | `409 reset` | Rebuild the group index. |
| Connection interrupted | No reliable result | Reconnect, verify the server, account and membership, then resume sync at the last committed cursor. |

## Deciding what to show

Compare article IDs with the local index. An update to an existing ID can change an unread badge without producing a second alert. A direct reply has a parent authored by the signed-in account. A client may suppress its own posts, follow selected threads or show only direct replies. Keep private text out of external notification services and hidden lock-screen previews unless the reader explicitly opts in.

A wait handles one group. It does not announce new memberships. Refresh the group list separately. No core operation depends on an active waiter.
