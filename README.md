# NNTP 3.0

**Draft 0.2 · Private groups · Independent proposal**

Host a discussion on a computer you control. Invite a friend who uses a different newsreader. Each of you can read offline, reply and pick up on another device. Groups stay on that server by default. With [selective federation](specification/federation/README.md), independent operators can host a shared discussion and still decide who can participate locally.

[**Follow the complete conversation →**](examples/private-group.md) · [Changes since 0.1](specification/migration.md) · [Implementations](implementations.md) · [Conformance](conformance/README.md) · [Internet-Drafts](ietf/README.md) · [Contribute](CONTRIBUTING.md)

This is a working proposal under the name NNTP 3.0. It has no official standards status. It uses HTTPS and JSON and has no wire compatibility requirement with earlier versions of NNTP. Anyone can implement it without a particular service, library or reference implementation.

[**See one article reach three servers →**](examples/federation.md) · [Run the federation tests](conformance/README.md#try-federation-locally)

## Build a reader

Start with the server's HTTPS discovery URL and a session token or an invitation. These five steps take a reader from a fresh install to a reply. Append the paths below to the `basePath` advertised for `0.2`.

| Operation | Request | What to keep |
| --- | --- | --- |
| Discover the server | GET the supplied URL | `serverID`, base path and extensions for the chosen version |
| Identify the reader | `GET /me` or `POST /join` | Account ID and a private session |
| List memberships | `GET /groups` | Group `id`, `membershipID`, name and role |
| Read a group | `POST /groups/{g}/sync`, then `GET /groups/{g}/articles/{id}` | Summaries, selected bodies and a cursor |
| Reply | `PUT /groups/{g}/articles/{id}` | The article ID, intended membership and exact submission until confirmed |

Retrieval returns the immutable `article` alongside personal `reader` state. Fetching a body leaves the read flag unchanged. Use `PUT /groups/{g}/articles/{id}/read` to change the reader's own flag. No other member sees the change.

## Specification

[Start with the model](specification/model.md) or [browse the complete specification](specification/README.md).

| Part | Chapters |
| --- | --- |
| Reader protocol | [Accounts and memberships](specification/reader/access.md) · [Articles and threads](specification/reader/articles.md) · [Synchronization](specification/reader/synchronization.md) |
| Administration | [Create groups, invite and remove members](specification/administration.md) |
| Extensions | [Attachments](specification/extensions/attachments.md) · [Long polling](specification/extensions/long-polling.md) |
| Federation | [Distribution policies and peer exchange](specification/federation/README.md) |
| Transports | [HTTPS and discovery](specification/transports/https.md) · [Optional line protocol](specification/transports/line.md) |
| Security | [Trust, credentials and migration](specification/security.md) |

Check all three worked examples locally with `python3 conformance/check.py -v`. The check uses the Python standard library and makes no network requests. [Conformance cases](conformance/README.md) describe the exchanges two independent implementations should demonstrate together.

## Post-quantum migration

The baseline requires TLS 1.3 or later. Operators can additionally require hybrid key agreement before any request. [Try it with two TLS libraries](conformance/README.md#try-hybrid-tls-locally). The [migration plan](specification/security.md#migration-plan) covers authentication, archives and future signed content separately. Private groups trust their operator to handle plaintext.

## Draft boundary

The first milestone is a private, invitation-only group. A server can implement the entire draft on an isolated network. An implementation can store articles however it likes. No public directory, DNS-based identity provider, email account, push service or peer is required.

## Implementation priorities

1. Implement the private reader and administration operations over HTTPS.
2. Test independent servers and readers against one another, including retries, offline recovery and readmission.
3. Try `attachments-2` and `sync-wait-1`. Device enrollment is the next design question. Operators currently issue additional sessions.
4. Test the optional `federation-2` companion with independent operators. Shared groups begin with empty history and require explicit consent.
5. Try the [line protocol over TLS](examples/native.md) alongside HTTPS and retry a publication across both transports.

These are priorities for testing. A server with HTTPS and the core alone is complete. Search and subscriptions remain open questions.

## Working on the draft

Start with the [contribution guide](CONTRIBUTING.md) to report an ambiguity or [propose a change](proposals/README.md). The current wire version is `0.2`. The [earlier 0.1 drafts](ietf/README.md#earlier-revisions) remain available. Record the Git commit alongside implementation results so readers can reproduce a test as the draft evolves.

The [MIT License](LICENSE) covers the specification, examples, conformance tools and all other files in this repository.
