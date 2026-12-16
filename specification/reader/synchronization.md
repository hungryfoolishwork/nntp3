# Synchronization

A single operation builds a new reader's index and keeps it current. Clients can synchronize each group independently. The server supplies summaries in pages. Bodies are fetched on demand.

## One page

Call `SYNC g object` with a JSON object. This operation has no effect on reading state.

| Field | Value |
| --- | --- |
| `since` | Optional opaque cursor from the last applied page. Omit for the first snapshot. |
| `limit` | Optional integer from 1 to 100 inclusive. Default 50. |
| `wait` | Optional integer from 1 to 15 seconds, only with `since` and [negotiated long polling](../extensions/long-polling.md). Omit for an immediate result. |

Return `200` and an object with `changes` (an array of [summaries](articles.md#retrieve)), `cursor` (the position after this page) and `more` (a boolean). Even a quiet or empty group returns a usable cursor.

```json
{"changes":[],"cursor":"C1","more":false}
```

A cursor is 1–512 ASCII letters, digits, hyphens or underscores. It is bound to the server, account and group. Treat it as opaque. It is never a credential. The same account's devices may use different positions. Advancing one device must not consume another's cursor. A cursor stays valid across sessions and devices of the same account, including after the account is disabled and re-enabled. On a public server a cursor issued to a reader [without an account](access.md#read-without-an-account) is bound to the server and group and to no account.

## Server guarantees

1. With no `since`, fix a snapshot at a committed boundary. Return each article present at that point exactly once across the snapshot pages, with its flag at that boundary. Use publication order, parents before replies. An article published before an account was created starts unread for that account.
2. With `since`, continue after the indicated position. Finish an in-progress snapshot before delivering newer changes. Then deliver creations and this account's flag changes in commit order. Each entry is the complete summary at that change. Readers may see the same article ID multiple times.
3. A page contains at most `limit` entries. `cursor` represents precisely the prefix delivered so far. A nonempty page advances the position. Set `more` when further entries were available at the page's cutoff. A page with `more:true` must be nonempty. A quiet incremental request returns the supplied cursor unchanged.
4. A concurrent write appears on this page or a subsequent one. No transition from snapshot to incremental delivery may lose a commit. Repeating a cursor after an interrupted transfer must replay the same prefix, possibly with additional changes, or require a reset.
5. Other accounts' flags and other groups must never affect the visible stream, advance an idle cursor or trigger a reset merely because of their activity. No read receipts or global sequence numbers are exposed.

On a public server the same guarantees cover an [anonymous reader](access.md#read-without-an-account). The anonymous stream contains publications only. Each article appears once with `reader.read` false, and no flag change follows.

A small server can keep a list of publications plus a private log of flag changes per account and group. A cursor can reference a position stored on the server. An anonymous cursor needs only a position in the list of publications. These are implementation choices.

## Reader algorithm

1. Verify the server and account. Refresh `GROUPS` on reconnect. Reconcile the complete list with the cached groups before displaying synchronized results. Also refresh periodically while connected.
2. For a group seen for the first time, start an empty index. Otherwise use its last saved cursor. Apply each summary in order by replacing the entry for `article.id`. Apply `reader.read` to this account alone. Preserve any downloaded body.
3. Save the applied page and its cursor together. After a crash, either both have advanced or neither has. An interrupted or malformed response cannot advance the cursor.
4. While `more` is true, ask again immediately using `cursor` as `since`. Otherwise poll later using that same cursor. A false value describes a point in time, not a promise that the group will stay quiet.
5. Serialize page application per group. Ignore late responses from a dropped group, superseded request or old account. A successful write does not advance a cursor.
6. Before replaying offline writes, verify the enrolled endpoint, server, account and group against the saved destination. Require a new decision from the author if anything changed. After a `401`, a new session cannot authorize automatic delivery of an old draft.

An anonymous reader on a public server follows the same steps with no account to verify and no writes to replay. Keep its index, cursor and any local read marks apart from every account's.

## Recovery

| Observation | Server rule | Client action |
| --- | --- | --- |
| Expired, unrecognized or misbound but well-formed cursor, including an account's cursor sent without a session or an anonymous cursor sent with one | `409 reset` | Discard the old cursor and rebuild the index from an empty view. Keep unsent work private and separate. |
| Group is missing from a complete list, or group sync replies `404` | No such group | Stop requests for it and drop its view, cache and cursor. Never retry its queued writes automatically. |
| `401` | Session is unusable, the account is disabled, or the request needs a session and has none | Stop authenticated work until enrolled again. Never replay queued writes automatically. Verify the account before resuming. On a public server, reading can continue without an account in a separate cache. |
| Timeout, malformed response or temporary server failure | No evidence of lost access | Keep the last complete local page and retry from its saved cursor. |

Check the session and the group before inspecting a cursor. A disabled account receives `401` even for a previously valid cursor. Once the operator re-enables it and issues a new session, the saved cursor continues. On a public server a request without a session skips the session check, and an account cursor it presents gets `409 reset`. An enabled account can recover from server compaction or lost history via `409 reset`. If retention removes an article, invalidate positions that could leave it in a reader's index. Draft 0.4 defines no article editing or deletion endpoint.
