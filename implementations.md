# NNTP 3.0 implementations

These projects give implementers something to try. Listing a project does not certify conformance. The [specification](README.md#specification) defines the protocol.

| Project | Role | Version | Extensions |
| --- | --- | --- | --- |
| [HEAT](https://github.com/hungryfoolishwork/heat) | Go server and CLI reader, TCP/TLS by default with optional HTTPS | 0.3 development build | `attachments-2`, `sync-wait-1`, `profiles-1`, `charter-1` |
| [Native](conformance/line.py) and [HTTPS](conformance/live.py) conformance clients | Independent Python clients for a disposable server | Draft 0.3 | Exercise `attachments-2`, `sync-wait-1`, `profiles-1` and `charter-1` when advertised |

The [federation test](conformance/README.md#try-federation-locally) runs three synthetic peers. It demonstrates the proposed exchange separately from HEAT. Independent implementations of `federation-3` are still needed.

The [mixed test](conformance/native.py) checks that a publication can be retried across both transports. A second independent 0.3 server remains an open interoperability test.

The [migration guide](specification/migration.md) describes the wire changes. For a 0.1 board, use the matching conformance clients at `b0f6dd1`.

## Try an implementation

Run [the live checks](conformance/README.md#try-the-line-protocol) against an isolated server. The client creates accounts and articles. Use a fresh installation and a disposable owner token.

To add a project, include its public source or documentation, client or server role, supported wire versions and extensions. If you publish test results, identify the implementation revision, specification commit, peer implementation and cases exercised.
