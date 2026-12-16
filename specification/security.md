# Security and post-quantum migration

**What private means here.** The operator controls the server and decides who has an account. The server can read the articles. Every account can read every group, so the server is the privacy boundary. Everything except discovery and JOIN needs a session. A discussion for a different audience needs a separate server. A reader can save or forward a copy. Disabling an account stops subsequent access through the server. It cannot recall past downloads. Draft 0.4 provides no end-to-end encryption, independent proof of authorship or guarantee about encryption at rest.

**What public means here.** Public means two things. Published articles and files can be redistributed indefinitely, and anyone who can reach the server can [read them without an account](reader/access.md#read-without-an-account). That includes group names, articles, attached files, each group's charter with its owners' names, author names and IDs on articles, and profiles whose owner allowed redistribution. A public server has no reading boundary. Require an account to post, mark read, upload or make any other change. Disabling an account ends its sessions, posting and personal read state. That person can still read anonymously, like anyone else. The same is true of an expired or revoked session. Check [server mode](model.md#one-mode-per-server) before sending secrets and before reading anonymously. Obtain explicit consent before any upload or publication. Keep drafts, uncommitted uploads, account and owner lists and read state out of peer feeds.

## Baseline requirements

- Require [TLS 1.3](https://www.rfc-editor.org/rfc/rfc9846.html) or later for every connection, including discovery, with [server identity verification](https://www.rfc-editor.org/rfc/rfc9525.html). Support TLS 1.3 for interoperability. Configure trust locally for a private network. Disable early data (0-RTT) for all operations to avoid replay. See [RFC 9852](https://www.rfc-editor.org/rfc/rfc9852.html) and [TLS replay considerations](https://www.rfc-editor.org/rfc/rfc9846.html#section-8).
- Generate session and invitation secrets independently with at least 32 bytes from a cryptographically secure random generator. Encode as unpadded base64url. Bind each to its purpose, server and expiry. Keep only protected verifiers on the server, compare them safely and invalidate them on revocation or withdrawal. Protect tokens in client storage.
- Never log credentials, invitation bodies, article contents or cursors. Keep secrets out of links, analytics and error messages. Limit repeated failed attempts. A reverse proxy must follow the same rules. [Bearer token handling](https://www.rfc-editor.org/rfc/rfc6750.html#section-5) applies throughout the path.
- Deny access by default. Authenticate every operation and every page, and check the caller's permission each time, including for previously accepted IDs. The only exceptions are discovery, JOIN and, on a public server, the [commands open to anonymous readers](reader/access.md#read-without-an-account). Never treat an invalid token as anonymous. On a private server the server is the boundary. Only an enabled account can reach a group, and it can reach all of them. Keep caches isolated, including an anonymous cache from any account's. Render user data as text. Do not load external resources automatically. See [OWASP authorization guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).
- On a public server, rate-limit anonymous requests, including a waiting SYNC. An operator may also restrict who can reach the listener with network controls. That is outside the protocol.
- Keep all protocol identifiers independent of certificates, public keys, hashes and signature algorithms. An operator must be able to rotate keys without renaming accounts, breaking replies or invalidating article links.

## Optional policy for hybrid key agreement

An operator in either mode may require **hybrid key agreement** today. This is a transport policy, independent of the JSON version. It aims to protect recorded connections against a future adversary able to break classical key exchange. This is a priority for long-lived discussions because stored network captures can outlast today's keys. See [NIST's transition guidance](https://www.nist.gov/news-events/news/2026/10/nist-report-provides-guidelines-transition-post-quantum-cryptography).

For this draft, the common group for implementations offering this policy is `X25519MLKEM768` in TLS 1.3. It combines X25519 with [ML-KEM](https://csrc.nist.gov/pubs/fips/203/final). Use the implementation in a maintained TLS library as specified by [RFC 10024](https://www.rfc-editor.org/rfc/rfc10024.html). Keep custom key exchange, negotiation headers and cryptographic payloads out of NNTP.

**Requirements when the policy is selected**

1. Configure it locally before connecting, including on the first visit. Restrict the TLS endpoint to the required group. A client must enforce it before sending any application data, including discovery. A server must refuse connections that cannot satisfy it. A response arrives too late to establish this property.
2. Require fresh hybrid key agreement on every connection, including resumed sessions. Disable resumption where that cannot be enforced. Do not reuse a connection opened under weaker settings. Early data remains disabled.
3. On unsupported platforms or an unacceptable negotiation, stop and report the policy failure. Never retry with weaker settings. A client that cannot control or verify the handshake cannot claim enforcement. An ordinary browser may need the operator to enforce this at the TLS endpoint.
4. If a proxy terminates TLS, it is trusted with plaintext. Protect every subsequent network hop under the same policy before claiming coverage for the entire route. Inventory peer, media and backup connections separately.

Report the negotiated key agreement and authentication separately. A hybrid exchange with a classical certificate still uses classical authentication. TLS 1.3 alone makes no claim about which group was selected. A discovery field such as `"post_quantum":true` would prove neither property.

## Migration plan

These are design milestones. Only the baseline and the conditional rules above apply to Draft 0.4.

| Stage | Work | Evidence before claiming support |
| --- | --- | --- |
| 1 · Traffic confidentiality | Offer hybrid key agreement, test it across two TLS stacks, then consider requiring it by default. | Inspect negotiated groups on full and resumed connections. A classical-only peer fails under the strict policy before HTTP. |
| 2 · Endpoint authentication | Migrate handshake signatures, certificate chains, trust distribution and key rotation when supported by the deployment's trust system. Track [NIST ML-DSA](https://csrc.nist.gov/pubs/fips/204/final) and the [IETF work on ML-DSA for TLS](https://datatracker.ietf.org/doc/draft-ietf-tls-mldsa/). | Independent implementations validate the entire trust path and refuse obsolete credentials under the selected policy. Rotate a certificate without changing protocol IDs. |
| 3 · Archives and recovery | Inventory the live store, offline caches, exports and backups. Version encryption and key-wrapping formats. Migrate existing wrapped keys or re-encrypt data as required. Retire obsolete copies according to retention policy. | Restore a migrated backup with the new keys. Document which historical copies remain exposed. A new TLS configuration cannot protect an old backup. |
| 4 · Optional signed or encrypted content | For [federation](federation/README.md) or future end-to-end confidentiality, specify signed bytes, algorithm and key identifiers, key changes, revocation, account changes, history access and device recovery. | Publish interoperable test vectors, including revoked keys, unsupported algorithms and downgrade attempts. Test realistic key, certificate and signature sizes. |

Maintain an inventory of algorithms, trust anchors, libraries and protected data lifetimes. Define when a policy becomes mandatory and when to retire an older one. A failed upgrade must leave an explicit failure, never a silent policy change. [NIST's guidance on cryptographic agility](https://csrc.nist.gov/pubs/cswp/39/upd1/considerations-for-achieving-crypto-agility/final) describes the operational work.

The federation companion specifies server signatures and key changes. Its signatures cover the published article. They do not protect stored content from readers with server access or authenticate individual people across servers.

A server can adopt hybrid transport while clients continue exchanging exactly the same [articles](reader/articles.md). The [security checks](../conformance/README.md#transport-and-key-rotation) distinguish that milestone from post-quantum authentication and archive protection.
