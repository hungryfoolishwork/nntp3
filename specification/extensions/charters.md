# Group charters, owners and pins

The optional `charter-2` extension gives a group one or more owners. They can describe the group, highlight up to five discussions and name other owners. It works on private and public servers. A core reader can keep using the dotted name and the ordinary thread list. Discovery, `GROUPS`, articles and `SYNC` keep their existing shapes.

## Read and edit

Use the local [group ID](../administration.md#groups) for `g`. Any account can read `CHARTER g`. On a public server an [anonymous reader](../reader/access.md#read-without-an-account) can too, and receives the whole record, including owners. Only an owner of that group can write with `CHARTER g object`, PIN, UNPIN, OWNER or DISOWN. Reject other accounts with 403 before looking up any thread or account. A group that does not exist returns 404. All successes return 200 and the entire current record.

The response always contains `id`, `name`, `revision`, `owners` and `pinnedThreads`. The dotted name and stable ID are read-only. Show the dotted name alongside any display title. A new group starts at revision zero with its creator as the only owner and no pins. Omit unset fields.

| Field | Value |
| --- | --- |
| `title` | Nonblank single line, up to 128 UTF-8 bytes |
| `description` | Nonblank single line, up to 512 UTF-8 bytes |
| `charter` | Nonblank plain text, up to 8192 UTF-8 bytes, following article body rules |
| `icon` | The [avatar object](profiles.md) with `data` and `sha256`. PNG or JPEG up to 512 × 512 and 256 KiB. No dependency on profile support. |
| `owners` | Ordered array of 1 to 16 distinct [account objects](../model.md#identity-rules), oldest grant first. Read-only in a charter update. |
| `pinnedThreads` | Ordered array of zero to five distinct, visible root article IDs in this group |

Send `CHARTER g object` with the last observed `revision` and at least one writable field from the table. Omission preserves the field. Clear text or an icon with `null` and all pins with `[]`. Replace the entire array to reorder. Apply the update atomically. Return `409 charter_changed` on a stale revision. Read again and reconcile edits with the owner before resubmitting. Each actual change, including a name or owner change, advances the revision by one. Never wrap past 9007199254740991. Reject changes at that limit with `409 conflict`.

## Pin a thread

`PIN g id` appends one root, keeping existing pins in place. `UNPIN g id` removes it. Both use the current list atomically. Repeating either successfully without an intervening change preserves order and revision. A sixth pin returns `409 pin_limit`. An absent or unavailable article returns 404. Reject replies, duplicates in a replacement list, invalid images, unknown fields and malformed values with 400. An `owners` field in a charter update is an unknown field. Excess text returns 413. Failed writes leave the whole record intact.

## Name an owner

The account that creates a group is its first owner. Ownership of one group conveys nothing elsewhere. `OWNER g u` appends account `u` to the list. `DISOWN g u` removes it. Both return the whole record and advance the revision by one when something changed. Repeating either without an intervening change succeeds and preserves order and revision.

OWNER returns 404 when `u` is not an enabled account on this server. A seventeenth owner returns `409 owner_limit`. An owner may remove any owner, including themselves, while another remains. Removing the last owner returns `409 conflict`. Disabling an account leaves it in owner lists. The operator can change owners locally.

~~~
> CHARTER g7
< 200 {"id":"g7","name":"local.garden","revision":0,"owners":[{"id":"u1","name":"Nathan"}],"pinnedThreads":[]}
> CHARTER g7 {"revision":0,"title":"Seed exchange"}
< 200 {"id":"g7","name":"local.garden","revision":1,"title":"Seed exchange","owners":[{"id":"u1","name":"Nathan"}],"pinnedThreads":[]}
> PIN g7 c96d920a-9a48-4280-a046-532be1328177
< 200 {"id":"g7","name":"local.garden","revision":2,"title":"Seed exchange","owners":[{"id":"u1","name":"Nathan"}],"pinnedThreads":["c96d920a-9a48-4280-a046-532be1328177"]}
> UNPIN g7 c96d920a-9a48-4280-a046-532be1328177
< 200 {"id":"g7","name":"local.garden","revision":3,"title":"Seed exchange","owners":[{"id":"u1","name":"Nathan"}],"pinnedThreads":[]}
> OWNER g7 u2
< 200 {"id":"g7","name":"local.garden","revision":4,"title":"Seed exchange","owners":[{"id":"u1","name":"Nathan"},{"id":"u2","name":"Ada"}],"pinnedThreads":[]}
> DISOWN g7 u2
< 200 {"id":"g7","name":"local.garden","revision":5,"title":"Seed exchange","owners":[{"id":"u1","name":"Nathan"}],"pinnedThreads":[]}
~~~

## Reader behavior

Refresh on group open or explicit sync. Scope caches to the server, authenticated account and group. Discard them on access loss or reset. Render untrusted text literally, validate images before decoding and never fetch a remote image. Image metadata can identify the uploader.

In a group inbox show each pinned thread once in list order above ordinary threads, even when read. Readers can collapse this section locally. Skip roots awaiting synchronization. Preserve personal saves, read state, article ordering, cursors and alerts. A pin, charter edit or owner change produces no synchronization event.

Charters, owners and pins stay on the local server. A group can highlight a locally visible imported thread. If a root becomes unavailable, remove its pin and advance the revision. Never send the charter, owners or pins through a peer feed.
