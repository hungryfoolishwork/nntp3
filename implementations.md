# NNTP 3.0 implementations

These projects give implementers something to try. Listing a project does not certify conformance. The [specification](README.md#specification) defines the protocol.

| Project | Role | Version | Extensions |
| --- | --- | --- | --- |
| [HEAT](https://github.com/hungryfoolishwork/heat) | Go server and CLI reader, TCP/TLS by default with optional HTTPS | 0.4 development build | `attachments-3`, `sync-wait-1`, `profiles-1`, `charter-2` |
| [Native](conformance/line.py) and [HTTPS](conformance/live.py) conformance clients | Independent Python clients for a disposable server | Draft 0.4 | Exercise `attachments-3`, `sync-wait-1`, `profiles-1` and `charter-2` when advertised |

The [federation test](conformance/README.md#try-federation-locally) runs three synthetic peers. It demonstrates the proposed exchange separately from HEAT. Independent implementations of `federation-3` are still needed.

The [mixed test](conformance/native.py) checks that a publication can be retried across both transports. A second independent 0.4 server remains an open interoperability test.

The [migration guide](specification/migration.md) describes the wire changes. For an earlier board, use the matching conformance clients at `e31c47a` (0.3), `74e6751` (0.2) or `b0f6dd1` (0.1).

## Try an implementation

Run [the live checks](conformance/README.md#try-the-line-protocol) against an isolated server. The client creates accounts, groups, invitations and articles. Use a fresh installation and a disposable token for an account that can create groups and invite.

To add a project, include its public source or documentation, client or server role, supported wire versions and extensions. If you publish test results, identify the implementation revision, specification commit, peer implementation and cases exercised.
