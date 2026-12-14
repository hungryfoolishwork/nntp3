# Synchronization

A single operation builds a new reader's index and keeps it current. Clients can synchronize each group independently. The server supplies summaries in pages. Bodies are fetched on demand.

## One page

Call `POST /groups/{g}/sync` with a JSON object. This operation has no effect on reading state.

| Field | Value |
| --- | --- |
| `since` | Optional opaque cursor from the last applied page. Omit for the first snapshot. |
| `limit` | Optional integer from 1 to 100 inclusive. Default 50. |
| `wait` | Optional integer from 1 to 15 seconds, only with `since` and [negotiated long polling](../extensions/long-polling.md). Omit for an immediate result. |

Return `200` and an object with `changes` (an array of [summaries](articles.md#retrieve)), `cursor` (the position after this page) and `more` (a boolean). Even a quiet or empty group returns a usable cursor.

```json
{"changes":[],"cursor":"C1","more":false}
```

A cursor is 1–512 ASCII letters, digits, hyphens or underscores. It is bound to the server, account, group and particular membership. Treat it as opaque. It is never a credential. The same account's devices may use different positions. Advancing one device must not consume another's cursor.

## Server guarantees

1. With no `since`, fix a snapshot at a committed boundary. Return each article present at that point exactly once across the snapshot pages, with its flag at that boundary. Use publication order, parents before replies. An existing article starts unread for a newly admitted member unless that account authored it.
2. With `since`, continue after the indicated position. Finish an in-progress snapshot before delivering newer changes. Then deliver creations and this membership's flag changes in commit order. Each entry is the complete summary at that change. Readers may see the same article ID multiple times.
3. A page contains at most `limit` entries. `cursor` represents precisely the prefix delivered so far. A nonempty page advances the position. Set `more` when further entries were available at the page's cutoff. A page with `more:true` must be nonempty. A quiet incremental request returns the supplied cursor unchanged.
4. A concurrent write appears on this page or a subsequent one. No transition from snapshot to incremental delivery may lose a commit. Repeating a cursor after an interrupted transfer must replay the same prefix, possibly with additional changes, or require a reset.
5. Other readers' flags and inaccessible groups must never affect the visible stream, advance an idle cursor or trigger a reset merely because of their activity. No read receipts or global sequence numbers are exposed.

A small server can keep a list of publications plus a private log of flag changes per membership. A cursor can reference a position stored on the server. These are implementation choices.

## Reader algorithm

1. Verify the server and account. Refresh `GET /groups` on reconnect. Reconcile the complete list with the cached memberships before displaying synchronized results. Also refresh periodically while connected.
2. For a new membership, start an empty index. Otherwise use its last saved cursor. Apply each summary in order by replacing the entry for `article.id`. Apply `reader.read` to this membership alone. Preserve any downloaded body for that membership.
3. Save the applied page and its cursor together. After a crash, either both have advanced or neither has. An interrupted or malformed response cannot advance the cursor.
4. While `more` is true, ask again immediately using `cursor` as `since`. Otherwise poll later using that same cursor. A false value describes a point in time, not a promise that the group will stay quiet.
5. Serialize page application per membership. Ignore late responses from a removed membership, superseded request or old account. A successful write does not advance a cursor.
6. Before replaying offline writes, verify the enrolled endpoint, server, account, group and current membership against the saved destination. Require a new decision from the author if anything changed. A fresh invitation cannot authorize automatic delivery of an old draft. Also send the saved [membership ID](access.md#bind-a-write-to-a-membership) so the server can detect a change during transmission.

## Recovery

| Observation | Server rule | Client action |
| --- | --- | --- |
| Expired, unrecognized or misbound but well-formed cursor on an accessible group | `409 reset` | Discard the old cursor and rebuild the index from an empty view. Keep unsent work private and separate. |
| Group is missing from a complete list, or group sync replies `404` | No access or no such group | Stop requests, remove its view, cached summaries, bodies and cursor. Never retry queued writes automatically. |
| Group ID returns with a different membership ID, or a write gets `409 membership_changed` | Former cursors are invalid | Retire the old membership and start fresh. |
| `401` | Session is unusable | Stop authenticated work until enrolled again. Verify the account and memberships before resuming. |
| Timeout, malformed response or temporary server failure | No evidence of removal | Keep the last complete local page and retry from its saved cursor. |

Check access before inspecting a cursor. A revoked member receives `404` even for a previously valid cursor. A still-authorized member can recover from server compaction or lost history via `409 reset`. If retention removes an article, invalidate positions that could leave it in a reader's index. Draft 0.2 defines no article editing or deletion endpoint.
