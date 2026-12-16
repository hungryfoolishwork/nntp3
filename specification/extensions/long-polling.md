# Long polling

**Optional extension · `sync-wait-1`**

Ada leaves a thread open. Her reader can wait for the next page of [synchronization](../reader/synchronization.md) and display Nathan's reply as soon as it arrives. His reader learns nothing about her reading activity.

## Wait for a page

After committing a page with `more:false`, a client may include `wait` in a sync request when the selected version advertises `sync-wait-1`. Clients without the extension continue to poll with ordinary sync. Here is a quiet timeout after 15 seconds.

```text
> SYNC g7 {"since":"C2","limit":50,"wait":15}
< 200 {"changes":[],"cursor":"C2","more":false}
```

- Require `since` and an integer `wait` of 1 through 15 seconds. Return `400 invalid_request` for invalid options or use without support. Omitting `wait` always requests an immediate page.
- If a page is available, return it immediately. Otherwise hold the request until data is available or the requested interval expires. Register interest before checking for changes or recheck before sleeping. A publication between polling and waiting must never be missed.
- Only changes visible in this account's sync stream for the group can wake the reader with data. Recheck the session, account and cursor before replying. Return the ordinary `401`, `404` or `409 reset` as appropriate, including `401` when the session is revoked or the account disabled during a wait. Release resources on disconnect.
- On a public server an [anonymous reader](../reader/access.md#read-without-an-account) may send SYNC with `wait` too. Only a new publication wakes it.
- Apply and save the ordinary page and cursor together. Drain `more:true` pages without waiting. A quiet timeout leaves the cursor unchanged. After interruption, reconnect and resume from the last committed cursor. No separate notification, acknowledgement or read update is sent.

## Deciding what to show

Compare article IDs with the local index. An update to an existing ID can change an unread badge without producing a second alert. A direct reply has a parent authored by the signed-in account. A client may suppress its own posts, follow selected threads or show only direct replies. Keep private text out of external notification services and hidden lock-screen previews unless the reader explicitly opts in.

A wait handles one group. It does not announce new groups. Refresh the group list separately. No core operation depends on an active waiter.
