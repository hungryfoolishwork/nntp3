# NNTP 3.0

**Draft 0.1 · Private groups · Independent proposal**

Host a discussion on a computer you control. Invite a friend who uses a different newsreader. Each of you can read offline, reply and pick up on another device. The server decides who may participate, and the group stays on that server.

[**Follow the complete conversation →**](examples/private-group.md)

This is a working proposal under the name NNTP 3.0. It has no official standards status. It uses HTTPS and JSON and has no wire compatibility requirement with earlier versions of NNTP. Anyone can implement it without a particular service, library or reference implementation.

## Build a reader

Start with the server's HTTPS address and a session token or an invitation. These five steps take a reader from a fresh install to a reply. Paths after discovery are relative to `/nntp3/0.1`.

| Operation | Request | What to keep |
| --- | --- | --- |
| Discover the server | `GET /nntp3` | Server ID and supported versions |
| Identify the reader | `GET /me` or `POST /join` | Account ID and a private session |
| List memberships | `GET /groups` | Group IDs, names and roles |
| Read a group | `POST /groups/{g}/sync`, then `GET /groups/{g}/articles/{id}` | Summaries, selected bodies and a cursor |
| Reply | `PUT /groups/{g}/articles/{id}` | The client-generated ID until confirmed |

Fetching a body leaves it unread. Use `PUT /groups/{g}/articles/{id}/read` to change the reader's own flag. No other member sees the change.

## Specification

| Chapter | Implementer's question |
| --- | --- |
| [0000 · Introduction](specification/0000-introduction.md) | What should be possible on one private server? |
| [0001 · Terminology](specification/0001-terminology.md) | Which identifiers are stable and who issues them? |
| [0002 · Transport](specification/0002-transport.md) | How do I connect, select a version and handle errors? |
| [0003 · Accounts and groups](specification/0003-groups.md) | How do I join, grant access and revoke it? |
| [0004 · Articles and threads](specification/0004-articles.md) | How do I publish a reply exactly once after a lost response? |
| [0005 · Synchronization](specification/0005-synchronization.md) | How do multiple devices catch up without losing changes? |
| [0006 · Security](specification/0006-security.md) | What is protected, and how can we migrate to post-quantum cryptography? |

[Conformance cases](conformance/README.md) describe the behavior two implementations should be able to demonstrate together. Check the worked exchange locally with `python3 conformance/check.py` from this directory. The check uses only the standard library and makes no network requests.

## Post-quantum migration

The baseline requires TLS 1.3 or later. Operators can additionally require hybrid key agreement before any request. [Try it with two TLS libraries](conformance/README.md#try-hybrid-tls-locally). The [migration plan](specification/0006-security.md#migration-plan) covers authentication, archives and future signed content separately. Private groups trust their operator to handle plaintext.

## Draft boundary

The first milestone is a private, invitation-only group. A server can implement the entire draft on an isolated network. An implementation can store articles however it likes. No public directory, DNS-based identity provider, email account, push service or peer is required.

The next design questions are how to enroll another device without an administrator, how to retain and remove old articles, and how to authorize attachments. Search, Markdown, subscriptions, live events, moderation, signatures and selective federation are candidates for separate extensions. Draft 0.1 assigns them no wire behavior.
