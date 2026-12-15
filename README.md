# NNTP 3.0

**Draft 0.3 · Private and public servers · Independent proposal**

Host a discussion on a computer you control. Invite a friend who uses a different newsreader. Each of you can read offline, reply and pick up on another device. A private server keeps every group local. A public server permits redistribution of every article and attachment. Group names are unique per server. With [public federation](specification/federation/README.md), independent operators can host a shared discussion and still decide who can participate locally.

[**Follow the native conversation →**](examples/line.md) · [HTTPS version](examples/private-group.md) · [Changes since 0.2](specification/migration.md) · [Implementations](implementations.md) · [Conformance](conformance/README.md) · [Internet-Drafts](ietf/README.md) · [Contribute](CONTRIBUTING.md)

This independent proposal uses UTF-8 commands and JSON over TCP with TLS. A server can run entirely on its own. The optional HTTPS mapping lets web apps participate. NNTP 3.0 has no official standards status or wire compatibility requirement with earlier NNTP.

[**See one article reach three servers →**](examples/federation.md) · [Run the federation tests](conformance/README.md#try-federation-locally)

## Build a reader

Get the server host, port and trust settings from its operator. Open a TLS connection, verify the certificate and expect `200 NNTP3 ready`. Send one [command](specification/transports/line.md) at a time. The IDs below come from the server, except the article UUID you generate before posting.

| Operation | Request | What to keep |
| --- | --- | --- |
| Discover the server | `HELLO 0.3` | `serverID`, immutable `mode` and supported extensions |
| Identify the reader | `AUTH token` or `JOIN object` followed by `AUTH token` for a new account | Account ID and a private session |
| List memberships | `GROUPS` | Group `id`, `membershipID`, name and role |
| Read a group | `SYNC g object`, then `ARTICLE g id` | Summaries, selected bodies and a cursor |
| Reply | `POST g id object` | The article ID, intended membership and exact submission including public consent |

Retrieval returns the immutable `article` alongside personal `reader` state. Fetching a body leaves the read flag unchanged. Use `READ g m id true` to mark the article read. No other member sees the change.

## Specification

[Start with the model](specification/model.md) or [browse the complete specification](specification/README.md).

| Part | Chapters |
| --- | --- |
| Reader protocol | [Accounts and memberships](specification/reader/access.md) · [Articles and threads](specification/reader/articles.md) · [Synchronization](specification/reader/synchronization.md) |
| Administration | [Create groups, invite and remove members](specification/administration.md) |
| Extensions | [Group charters and pins](specification/extensions/charters.md) · [Personal profiles](specification/extensions/profiles.md) · [Attachments](specification/extensions/attachments.md) · [Long polling](specification/extensions/long-polling.md) |
| Federation | [Public servers and peer exchange](specification/federation/README.md) |
| Transports | [Core TCP/TLS protocol](specification/transports/line.md) · [Optional HTTPS and gateway](specification/transports/https.md) |
| Security | [Trust, credentials and migration](specification/security.md) |

Check the worked examples locally with `python3 conformance/check.py -v`. The check uses the Python standard library and makes no network requests. [Conformance cases](conformance/README.md) describe the exchanges two independent implementations should demonstrate together.

## Post-quantum migration

The baseline requires TLS 1.3 or later. Operators can additionally require hybrid key agreement before any request. [Try it with two TLS libraries](conformance/README.md#try-hybrid-tls-locally). The [migration plan](specification/security.md#migration-plan) covers authentication, archives and future signed content separately. Private groups trust their operator to handle plaintext.

## Draft boundary

The first milestone is a private, invitation-only group. A server can implement the entire draft on an isolated network. An implementation can store articles however it likes. No public directory, DNS-based identity provider, email account, push service or peer is required.

## Implementation priorities

1. Implement the private reader and administration operations over TCP with TLS.
2. Test independent servers and readers against one another, including retries, offline recovery and readmission.
3. Try `attachments-2` and `sync-wait-1`. Device enrollment is the next design question. Operators currently issue additional sessions.
4. Test the optional `federation-3` companion with independent operators. Use only public servers. Each public post requires explicit consent.
5. Try the optional [HTTPS mapping](specification/transports/https.md) and [retry a publication across both transports](examples/native.md).

These are priorities for testing. A native server implementing only the core is complete. Search and subscriptions remain open questions.

## Working on the draft

Start with the [contribution guide](CONTRIBUTING.md) to report an ambiguity or [propose a change](proposals/README.md). The current wire version is `0.3`. The [earlier 0.1 drafts](ietf/README.md#earlier-revisions) remain available. Record the Git commit alongside implementation results so readers can reproduce a test as the draft evolves.

The [MIT License](LICENSE) covers the specification, examples, conformance tools and all other files in this repository.
