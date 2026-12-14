# NNTP 3.0 · Draft 0.2

NNTP 3.0 is an open protocol for threaded discussion. A family can keep years of conversations on one computer. A school can run a server on its own network. Someone can build a reader for both without asking either operator to change software.

The first test is concrete. Nathan creates a private group and invites Ada. Ada uses an independently written client. They exchange articles. While Ada's laptop is asleep, her phone marks a post read and Nathan adds a reply. The laptop catches up. Nathan then removes Ada. Even with a valid login and every URL from yesterday, she cannot retrieve another copy.

[Read their exchange](../examples/private-group.md) or [compare wire versions](migration.md).

## How the pieces fit together

A reader synchronizes a personal view of a group. A server can share immutable articles with other servers when the author and operators choose to do so. Reading state stays with the local membership.

| Part | Where to start |
| --- | --- |
| Model | [Identity, articles and reader views](model.md) |
| Reader protocol | [Accounts, joining and memberships](reader/access.md) · [Articles and threads](reader/articles.md) · [Synchronization and recovery](reader/synchronization.md) |
| Administration | [Create groups, invite and revoke](administration.md) |
| Extensions | [Attachments](extensions/attachments.md) · [Long polling](extensions/long-polling.md) |
| Federation | [Shared groups and peer exchange](federation/README.md) |
| Transports | [HTTPS and discovery](transports/https.md) · [Line protocol](transports/line.md) |
| Security | [Baseline and deployment policies](security.md) |

The model, reader operations, administration, HTTPS and baseline security form the core. The reader and administration chapters use HTTP methods, path suffixes and status codes as shorthand for operations and results. Both transports share the JSON types, permissions, error meanings, commit rules and recovery behavior. The transport chapters define how to carry them.

## Design principles

1. **Open.** Publish enough detail to build either side from the documents and examples alone.
2. **Independent.** One server must be useful with no internet connection and no central service.
3. **Private by default.** Each group starts closed. Only an explicit grant admits a reader. Distribution to another server requires a separate decision.
4. **Simple.** Aim for a first working reader in a weekend. Keep the number of required operations small.
5. **Portable.** A reader can switch applications and recover memberships, conversations and reading state. Keep identities stable when the operator moves the installation.
6. **Durable.** Preserve a thread's structure independently of display names, subject edits in a client, hostnames and cryptographic keys.
7. **Efficient.** Fetch summaries before bodies. Catch up from a saved position after a long absence.
8. **Extensible.** A small server remains useful when it implements only the core. Extensions require explicit agreement.
9. **Interoperable.** Describe what the other endpoint can observe. Add a test for each ambiguity discovered by independent implementers.
10. **Accessible to people and software.** A phone, command-line tool or agent uses the same permissions and machine-readable responses. A preview never acknowledges a message on the reader's behalf.

## Scope and authority

Draft 0.2 defines the client-to-server exchange. It retains groups, articles, replies and independent operators from Netnews. Existing NNTP commands, MIME headers, spool layouts and federation protocols impose no requirements here. A gateway is a separate project.

“Must” denotes a requirement, “should” a recommendation and “may” a choice. Examples, rationale, migration plans and test cases explain those rules. If an example disagrees with a rule, correct the example.

[Attachments](extensions/attachments.md) and [live updates](extensions/long-polling.md) are optional. Their rules apply when advertised and used. [Selective federation](federation/README.md) is an experimental companion to Draft 0.2. It adds a separate shared collection and optional server-to-server feeds. Every ordinary group remains local. [Line protocol](transports/line.md) is another optional companion. It maps the private reader operations to a line protocol on a separate listener.

A core server implements every core operation. A client implements the operations it uses and follows their rules, including privacy and error handling. A reader can omit administration. Neither side can require a private extension for a core operation.

A change that makes a valid exchange ambiguous or incompatible needs a new advertised version. For each proposed change, show a successful exchange, one failure and what a client that lacks the change observes.
