# Data model

## One mode per server

Choose `private` (default) or `public` when creating a logical server. The mode is immutable for its persistent server ID, including across restores. All groups inherit it. Operators can run separate logical servers on the same hardware with independent identities, endpoints, storage, credentials and namespaces.

- **Private** keeps all publications local. A private server must never advertise or use peer federation. Everything except discovery and JOIN needs a session.
- **Public** means two things. Anyone receiving a published article or file may redistribute it indefinitely, and anyone who can reach the server can [read without an account](reader/access.md#read-without-an-account). Public servers may opt into [peer exchange](federation/README.md). A server with no feeds still requires the same publication consent.

Both modes give every account the same access. An account belongs to the server, not to a group. It can list every group, read all retained history and post in any group. An invitation admits a person to the server. Only a private server requires an account for reading. There the server is the privacy boundary, so a discussion for a different audience needs a separate server. A public server requires an account to post, mark read, upload or make any other change. Anyone who can reach it can read its group names, articles and attached files, each group's charter with its owners' names, the author names and IDs on articles, and profiles whose owner allowed redistribution. A public server has no reading boundary. Names are unique per server and convey no access. Never merge groups based on their names.

## Who participates

| Term | Meaning |
| --- | --- |
| Server | One independently administered installation with a stable ID. An endpoint identifies where and how to connect. |
| Operator | The person or organization responsible for the installation, initial credentials, backups and access policy. |
| Client | Software acting for an account. One application may connect to several servers. |
| Account | A persistent identity on one server, with access to every group there. Multiple devices can use the same account. |
| Session | A revocable bearer token for one account on one server. A device can lose its session while the account stays enabled. |
| Anonymous reader | Someone reading a public server without an account. The server keeps no state for them. |
| Group | A named collection of articles open to every account on the server. Dots in a name help organize a sidebar. They confer no permissions. |
| Invitation | A single-use secret that admits one new account to the server. Anyone holding it can redeem it until it expires or is withdrawn. |
| Permission | `canCreateGroups` or `canInvite`, handed to an account by the operator. The first account has both. New accounts have neither. |

## What travels

| Term | Meaning |
| --- | --- |
| Article | An immutable plain-text post in one group, with a server-assigned author and publication time. |
| Thread | A root article and its descendants. Its ID is the root article's ID. |
| Parent | The article directly answered by a reply. Only the root has a null parent. |
| Summary | An article's metadata and the requesting account's current read flag. For an anonymous reader the flag is always false. |
| Cursor | An opaque position in one account's synchronization history for one group, or in a public group's anonymous stream. It conveys no authority. |
| Change | A summary to insert or replace in the reader's local view. The same article can appear again as its read flag changes. |

## Articles and reader views

An `article` contains the immutable publication. A `reader` object contains the requesting account's private state, currently just `read`. For an anonymous reader it is always `{"read":false}`. Retrieval returns these objects side by side. Each sync change has the same shape with `body` omitted from `article`. A read update replaces the personal state without creating another article. The [peer protocol](federation/README.md) uses only publication data and a group-specific author alias.

Use `id` for an object's own identifier. In compound field names the suffix is uppercase `ID`. For example, the group view's `id` identifies the group and the discovery document's `serverID` identifies the server. An article's `parentID` identifies its direct parent and `threadID` identifies its root.

## Optional features

A **subscription** would express interest in a group or thread. Every account can reach every group regardless of that preference. With [charter-2](extensions/charters.md) a group has one or more owners who can shape it. The account that creates the group is its first owner, and ownership of one group conveys nothing elsewhere. An [attachment](extensions/attachments.md) carries bytes referenced by an article. [Long polling](extensions/long-polling.md) lets a sync request wait for a change. A [peer](federation/README.md) exchanges selected articles with another server under a separate grant. In a signed record, `originServerID` is the signing server's stable ID, independent of its HTTPS address.

## Identity rules

- The server generates server, account, group and invitation IDs. Each is a case-sensitive string of 1–64 ASCII letters, digits, underscores or hyphens. Use random, collision-resistant values. IDs are immutable and must never be reassigned. Avoid exposing counters that reveal activity on the server.
- Clients generate [article IDs](reader/articles.md) independently. Treat every ID as data. Knowing an ID grants no access.
- Keep server identity separate from the address, certificate, public key and display name. Preserve IDs during key rotation, restore and relocation. A separately operated copy must receive a new server ID.
- Keep private client state under the server ID and account ID. Within that scope, associate cached articles and cursors with the group ID. Bind credentials separately to the enrolled endpoint, including transport, host and port, plus discovery URL and base path for HTTPS. A matching public ID alone cannot authorize a move. Keep an anonymous cache apart from every account's cache on the same server.
- An account is represented by `{"id":"u2","name":"Ada"}`. Display names may repeat. Show the account ID when ambiguity matters. Only the authenticated account ID establishes local authorship.
