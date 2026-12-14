# NNTP 3.0 implementations

These projects give implementers something to try. Listing a project does not certify conformance. The [specification](README.md#specification) defines the protocol.

| Project | Role | Version | Extensions |
| --- | --- | --- | --- |
| [HEAT](https://github.com/hungryfoolishwork/heat) | Go server and command-line reader | Draft 0.1, starting with HEAT commit `bbfd194` | `attachments-1`, `wait-1` |
| [Live conformance client](conformance/live.py) | Independent Python test client for a disposable server | Draft 0.2 | Exercises `attachments-2` and `sync-wait-1` when advertised |

The [federation test](conformance/README.md#try-federation-locally) runs three synthetic peers. It demonstrates the proposed exchange separately from HEAT. Independent implementations of `federation-2` are still needed.

The earlier HEAT line protocol experiment used 0.1. The [Python line client](conformance/native.py) now targets 0.2 and checks that a publication can be retried across both transports on a disposable board.

The [migration guide](specification/migration.md) describes the wire changes. No 0.2 server results are claimed here. For a 0.1 board, use the matching conformance clients at `b0f6dd1`.

## Try an implementation

Run [the live checks](conformance/README.md#exercise-a-live-server) against an isolated server. The client creates accounts and articles. Use a fresh installation and a disposable owner token.

To add a project, include its public source or documentation, client or server role, supported wire versions and extensions. If you publish test results, identify the implementation revision, specification commit, peer implementation and cases exercised.
