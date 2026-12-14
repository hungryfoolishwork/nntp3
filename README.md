# NNTP 3.0

**Draft 0.1 · Private groups · Independent proposal**

Host a discussion on a computer you control. Invite a friend who uses a different newsreader. Each of you can read offline, reply and pick up on another device. Groups stay on that server by default. With [selective federation](specification/0009-federation.md), independent operators can host a shared discussion and still decide who can participate locally.

[**Follow the complete conversation →**](examples/private-group.md) · [Implementations](implementations.md) · [Conformance](conformance/README.md) · [Internet-Drafts](ietf/README.md) · [Contribute](CONTRIBUTING.md)

This is a working proposal under the name NNTP 3.0. It has no official standards status. It uses HTTPS and JSON and has no wire compatibility requirement with earlier versions of NNTP. Anyone can implement it without a particular service, library or reference implementation.

[**See one article reach three servers →**](examples/federation.md) · [Run the federation tests](conformance/README.md#try-federation-locally)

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
| [0007 · Attachments](specification/0007-attachments.md) | How can I share a file with a private group? |
| [0008 · Live updates](specification/0008-live-updates.md) | How does an open reader notice a new reply without a refresh? |
| [0009 · Selective federation](specification/0009-federation.md) | How can several servers host one discussion while other groups stay private? |
| [0010 · Native TLS transport](specification/0010-native.md) | How can a terminal reader use the same groups and cursors over a line protocol? |

[Conformance cases](conformance/README.md) describe the behavior two implementations should be able to demonstrate together. Check the worked exchanges locally with `python3 conformance/check.py` from this directory. The check uses only the standard library and makes no network requests.

The [native transport companion](ietf/draft-borror-nntp3-native-00.md) adds an optional TLS listener alongside HTTPS. [Follow a post across both transports](examples/native.md) or [run the independent client](conformance/README.md#try-native-tls). A server can continue to offer HTTPS alone.

## Post-quantum migration

The baseline requires TLS 1.3 or later. Operators can additionally require hybrid key agreement before any request. [Try it with two TLS libraries](conformance/README.md#try-hybrid-tls-locally). The [migration plan](specification/0006-security.md#migration-plan) covers authentication, archives and future signed content separately. Private groups trust their operator to handle plaintext.

## Draft boundary

The first milestone is a private, invitation-only group. A server can implement the entire draft on an isolated network. An implementation can store articles however it likes. No public directory, DNS-based identity provider, email account, push service or peer is required.

Draft 0.1 includes two optional extensions for attachments and live updates. The [federation companion](ietf/draft-borror-nntp3-federation-00.md) proposes a separate extension, `federation-1`. A core reader continues to see its private groups. Shared groups require explicit support and a new community. Device enrollment, search and subscriptions remain open questions.

## Working on the draft

Start with the [contribution guide](CONTRIBUTING.md) to report an ambiguity or [propose a change](proposals/README.md). The protocol version on the wire is `0.1`. Record the Git commit alongside implementation results so readers can reproduce a test as the draft evolves.

The [MIT License](LICENSE) covers the specification, examples, conformance tools and all other files in this repository.
