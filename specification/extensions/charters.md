# Group charters and pins

The optional `charter-1` extension lets a group owner describe a group and highlight up to five discussions. It works on private and public servers. A core reader can keep using the dotted name and the ordinary thread list. Discovery, `GROUPS`, articles and `SYNC` keep their existing shapes.

## Read and edit

Use the local [group ID](../administration.md) for `g`. Any current member can read `CHARTER g`. Check membership on every operation, returning 404 without access. Only the owner can write. Reject other members with 403 before looking up any thread. All successes return 200 and the entire current record.

The response always contains `id`, `name`, `revision` and `pinnedThreads`. The dotted name and stable ID are read-only. Show the dotted name alongside any display title. A new group starts at revision zero with no pins. Omit unset fields.

| Field | Value |
| --- | --- |
| `title` | Nonblank single line, up to 128 UTF-8 bytes |
| `description` | Nonblank single line, up to 512 UTF-8 bytes |
| `charter` | Nonblank plain text, up to 8192 UTF-8 bytes, following article body rules |
| `icon` | The [avatar object](profiles.md) with `data` and `sha256`. PNG or JPEG up to 512 × 512 and 256 KiB. No dependency on profile support. |
| `pinnedThreads` | Ordered array of zero to five distinct, visible root article IDs in this group |

Send `CHARTER g object` with the last observed `revision` and at least one field from the table. Omission preserves the field. Clear text or an icon with `null` and all pins with `[]`. Replace the entire array to reorder. Apply the update atomically. Return `409 charter_changed` on a stale revision. Read again and reconcile edits with the owner before resubmitting. Each actual change, including a name change, advances the revision by one. Never wrap past 9007199254740991. Reject changes at that limit with `409 conflict`.

## Pin a thread

`PIN g id` appends one root, keeping existing pins in place. `UNPIN g id` removes it. Both use the current list atomically. Repeating either successfully without an intervening change preserves order and revision. A sixth pin returns `409 pin_limit`. An absent or unavailable article returns 404. Reject replies, duplicates in a replacement list, invalid images, unknown fields and malformed values with 400. Excess text returns 413. Failed writes leave the whole record intact.

~~~
> CHARTER g7
< 200 {"id":"g7","name":"local.garden","revision":0,"pinnedThreads":[]}
> CHARTER g7 {"revision":0,"title":"Seed exchange"}
< 200 {"id":"g7","name":"local.garden","revision":1,"title":"Seed exchange","pinnedThreads":[]}
> PIN g7 c96d920a-9a48-4280-a046-532be1328177
< 200 {"id":"g7","name":"local.garden","revision":2,"title":"Seed exchange","pinnedThreads":["c96d920a-9a48-4280-a046-532be1328177"]}
> UNPIN g7 c96d920a-9a48-4280-a046-532be1328177
< 200 {"id":"g7","name":"local.garden","revision":3,"title":"Seed exchange","pinnedThreads":[]}
~~~

## Reader behavior

Refresh on group open or explicit sync. Scope caches to the server, authenticated account, group and current membership. Discard them on access loss or reset. Render untrusted text literally, validate images before decoding and never fetch a remote image. Image metadata can identify the uploader.

In a group inbox show each pinned thread once in list order above ordinary threads, even when read. Readers can collapse this section locally. Skip roots awaiting synchronization. Preserve personal saves, read state, article ordering, cursors and alerts. A pin or charter edit produces no synchronization event.

Charters and pins stay on the local server. A group can highlight a locally visible imported thread. If a root becomes unavailable, remove its pin and advance the revision. Never send the charter or pins through a peer feed.
