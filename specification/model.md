# Data model

## One mode per server

Choose `private` (default) or `public` when creating a logical server. The mode is immutable for its persistent server ID, including across restores. All groups inherit it. Operators can run separate logical servers on the same hardware with independent identities, endpoints, storage, credentials and namespaces.

- **Private** keeps all publications local. A private server must never advertise or use peer federation.
- **Public** permits anyone receiving a published article or file to redistribute it indefinitely. Public servers may opt into [peer exchange](federation/README.md). A server with no feeds still requires the same publication consent.

Both modes require authentication and enforce the same per-group permissions. An invitation admits a reader to one local group. Names are unique per server and convey no access. Never merge groups based on their names.

## Who participates

| Term | Meaning |
| --- | --- |
| Server | One independently administered installation with a stable ID. An endpoint identifies where and how to connect. |
| Operator | The person or organization responsible for the installation, initial credentials, backups and access policy. |
| Client | Software acting for an account. One application may connect to several servers. |
| Account | A persistent identity on one server. Multiple devices can use the same account. |
| Session | A revocable bearer token for one account on one server. A device can lose its session while the account retains memberships. |
| Group | A named collection of articles. Dots in a name help organize a sidebar. They confer no permissions. |
| Invitation | A single-use secret for activating one pending membership. Anyone holding it can claim it until it expires or is revoked. |
| Membership | One account's role in one group. A new grant after removal has a new ID. |

## What travels

| Term | Meaning |
| --- | --- |
| Article | An immutable plain-text post in one group, with a server-assigned author and publication time. |
| Thread | A root article and its descendants. Its ID is the root article's ID. |
| Parent | The article directly answered by a reply. Only the root has a null parent. |
| Summary | An article's metadata and the requesting reader's current read flag. |
| Cursor | An opaque position in a membership's synchronization history. It conveys no authority. |
| Change | A summary to insert or replace in the reader's local view. The same article can appear again as its read flag changes. |

## Articles and reader views

An `article` contains the immutable publication. A `reader` object contains the requesting membership's private state, currently just `read`. Retrieval returns these objects side by side. Each sync change has the same shape with `body` omitted from `article`. A read update replaces the personal state without creating another article. The [peer protocol](federation/README.md) uses only publication data and a group-specific author alias.

Use `id` for an object's own identifier. In compound field names the suffix is uppercase `ID`. For example, the group view's `id` identifies the group and `membershipID` identifies the reader's current grant. An article's `parentID` identifies its direct parent and `threadID` identifies its root.

## Optional features

A **subscription** would express interest in a group or thread. Membership determines access regardless of that preference. An [attachment](extensions/attachments.md) carries bytes referenced by an article. [Long polling](extensions/long-polling.md) lets a sync request wait for a change. A [peer](federation/README.md) exchanges selected articles with another server under a separate grant. In a signed record, `originServerID` is the signing server's stable ID, independent of its HTTPS address.

## Identity rules

- The server generates server, account, group and membership IDs. Each is a case-sensitive string of 1–64 ASCII letters, digits, underscores or hyphens. Use random, collision-resistant values. IDs are immutable and must never be reassigned. Avoid exposing counters that reveal other groups' activity.
- Clients generate [article IDs](reader/articles.md) independently. Treat every ID as data. Knowing an ID grants no access.
- Keep server identity separate from the address, certificate, public key and display name. Preserve IDs during key rotation, restore and relocation. A separately operated copy must receive a new server ID.
- Keep private client state under the server ID and account ID. Within that scope, associate cached articles and cursors with the group and membership IDs. Bind credentials separately to the enrolled endpoint, including transport, host and port, plus discovery URL and base path for HTTPS. A matching public ID alone cannot authorize a move.
- An account is represented by `{"id":"u2","name":"Ada"}`. Display names may repeat. Show the account ID when ambiguity matters. Only the authenticated account ID establishes local authorship.
