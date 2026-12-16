# NNTP 3.0 · Draft 0.4

NNTP 3.0 is an open protocol for threaded discussion. A family can keep years of conversations on one computer. A school can run a server on its own network. Someone can build a reader for both without asking either operator to change software.

The first test is concrete. Nathan invites Ada to his private server and creates a group. Ada uses an independently written client. They exchange articles. While Ada's laptop is asleep, her phone marks a post read and Nathan adds a reply. The laptop catches up. Later the operator disables Ada's account. Her saved session and every article ID from yesterday stop working. She cannot retrieve another copy.

[Read their exchange](../examples/line.md) or [compare wire versions](migration.md).

## How the pieces fit together

A reader synchronizes a personal view of a group. A server can share immutable articles with other servers when the author and operators choose to do so. Reading state stays with the local account.

| Part | Where to start |
| --- | --- |
| Model | [Identity, articles and reader views](model.md) |
| Reader protocol | [Accounts, joining and groups](reader/access.md) · [Articles and threads](reader/articles.md) · [Synchronization and recovery](reader/synchronization.md) |
| Administration | [Create groups, invite people and disable accounts](administration.md) |
| Extensions | [Group charters, owners and pins](extensions/charters.md) · [Personal profiles](extensions/profiles.md) · [Attachments](extensions/attachments.md) · [Long polling](extensions/long-polling.md) |
| Federation | [Public servers and peer exchange](federation/README.md) |
| Transports | [Core TCP/TLS protocol](transports/line.md) · [Optional HTTPS mapping](transports/https.md) |
| Security | [Baseline and deployment policies](security.md) |

The core consists of the model, TCP/TLS line protocol, reader operations, administration and baseline security. Start with `HELLO 0.4`. The optional HTTPS mapping uses the same JSON types, permissions, result codes, commit rules and recovery behavior.

## Design principles

1. **Open.** Publish enough detail to build either side from the documents and examples alone.
2. **Independent.** One server must be useful with no internet connection and no central service.
3. **Private by default.** Each server starts private unless explicitly created public. Only an invitation or the operator admits a person. Every account can read and post in every group, so a private server is the privacy boundary. A public server also lets anyone who can reach it [read without an account](reader/access.md#read-without-an-account). All groups inherit the server’s immutable mode.
4. **Simple.** Aim for a first working reader in a weekend. Keep the number of required operations small.
5. **Portable.** A reader can switch applications and recover groups, conversations and reading state. Keep identities stable when the operator moves the installation.
6. **Durable.** Preserve a thread's structure independently of display names, subject edits in a client, hostnames and cryptographic keys.
7. **Efficient.** Fetch summaries before bodies. Catch up from a saved position after a long absence.
8. **Extensible.** A small server remains useful when it implements only the core. Extensions require explicit agreement.
9. **Interoperable.** Describe what the other endpoint can observe. Add a test for each ambiguity discovered by independent implementers.
10. **Accessible to people and software.** A phone, command-line tool or agent uses the same permissions and machine-readable responses. A preview never acknowledges a message on the reader's behalf.

## Scope and authority

Draft 0.4 defines the client-to-server exchange. It retains groups, articles, replies and independent operators from Netnews. As on a classic Usenet site, an account belongs to the server and not to a group. A discussion for a different audience needs a separate server. Existing NNTP commands, MIME headers, spool layouts and federation protocols impose no requirements here. A gateway to traditional NNTP is a separate project.

“Must” denotes a requirement, “should” a recommendation and “may” a choice. Examples, rationale, migration plans and test cases explain those rules. If an example disagrees with a rule, correct the example.

[Group charters, owners and pins](extensions/charters.md), [personal profiles](extensions/profiles.md), [attachments](extensions/attachments.md) and [long polling](extensions/long-polling.md) are optional. Their rules apply when advertised and used. [Public federation](federation/README.md) adds optional server-to-server feeds over mutually authenticated TLS on public servers only. Use the same reader commands on both server modes. A server can offer [HTTPS](transports/https.md) directly or through a trusted gateway.

A core server implements every core operation. A client implements the operations it uses and follows their rules, including privacy and error handling. A reader can omit administration. Neither side can require a private extension for a core operation.

A change that makes a valid exchange ambiguous or incompatible needs a new advertised version. For each proposed change, show a successful exchange, one failure and what a client that lacks the change observes.
