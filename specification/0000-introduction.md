# 0000 · Introduction

NNTP 3.0 is an open protocol for threaded discussion. A family can keep years of conversations on one computer. A school can run a server on its own network. Someone can build a reader for both without asking either operator to change software.

The first test is concrete. Nathan creates a private group and invites Ada. Ada uses an independently written client. They exchange articles. While Ada's laptop is asleep, her phone marks a post read and Nathan adds a reply. The laptop catches up. Nathan then removes Ada. Even with a valid login and every URL from yesterday, she cannot retrieve another copy.

[Read their exchange](../examples/private-group.md) or [start with the vocabulary](0001-terminology.md).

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

Draft 0.1 defines the client-to-server exchange. It retains groups, articles, replies and independent operators from Netnews. Existing NNTP commands, MIME headers, spool layouts and federation protocols impose no requirements here. A gateway is a separate project.

Chapters 0001–0005 and the baseline and conditional requirements in [0006](0006-security.md) define the protocol. “Must” denotes a requirement, “should” a recommendation and “may” a choice. Examples, rationale, migration plans and test cases explain those rules. If an example disagrees with a rule, correct the example.

[Attachments](0007-attachments.md) and [live updates](0008-live-updates.md) are optional. Their rules apply when advertised and used. [Selective federation](0009-federation.md) is an experimental companion to Draft 0.1. It adds a separate shared collection and optional server-to-server feeds. Every ordinary group remains local. [Native TLS](0010-native.md) is another optional companion. It maps the private reader operations to a line protocol on a separate listener.

A core server implements every core operation. A client implements the operations it uses and follows their rules, including privacy and error handling. A reader can omit administration. Neither side can require a private extension for a core operation.

A change that makes a valid exchange ambiguous or incompatible needs a new advertised version. For each proposed change, show a successful exchange, one failure and what a client that lacks the change observes.
