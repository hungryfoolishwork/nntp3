# 0001 · Terminology

## Who participates

| Term | Meaning |
| --- | --- |
| Server | One independently administered installation with a stable ID. An origin is the HTTPS address used to reach it. |
| Operator | The person or organization responsible for the installation, initial credentials, backups and access policy. |
| Client | Software acting for an account. One application may connect to several servers. |
| Account | A persistent identity on one server. Multiple devices can use the same account. |
| Session | A revocable bearer token for one account on one server. A device can lose its session while the account retains memberships. |
| Group | A named, private collection of articles. Dots in a name help organize a sidebar. They confer no permissions. |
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

A **subscription** would express interest in a group or thread. Membership determines access regardless of that preference. An [attachment](0007-attachments.md) carries bytes referenced by an article. A [live update](0008-live-updates.md) tells a client to synchronize. A [peer](0009-federation.md) exchanges selected articles with another server under a separate grant. In a signed record, `origin` is the signing server's stable ID, independent of its HTTPS address.

## Identity rules

- The server generates server, account, group and membership IDs. Each is a case-sensitive string of 1–64 ASCII letters, digits, underscores or hyphens. Use random, collision-resistant values. IDs are immutable and must never be reassigned. Avoid exposing counters that reveal other groups' activity.
- Clients generate [article IDs](0004-articles.md) independently. Treat every ID as data. Knowing an ID grants no access.
- Keep server identity separate from the address, certificate, public key and display name. Preserve IDs during key rotation, restore and relocation. A separately operated copy must receive a new server ID.
- Keep private client state under the server ID and account ID. Within that scope, associate cached articles and cursors with the group and membership IDs. Bind credentials separately to the trusted HTTPS origin. A matching public ID alone cannot authorize a move.
- An account is represented by `{"id":"u2","name":"Ada"}`. Display names may repeat. Show the account ID when ambiguity matters. Only the authenticated account ID establishes local authorship.
