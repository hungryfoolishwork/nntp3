# NNTP 3.0 Internet-Drafts

These documents propose experiments. None is an RFC or an IETF standard.

## Working revisions

These local review copies describe [wire version 0.4](../specification/README.md). On a public server anyone who can reach it can read without an account. A private server requires a session for everything except discovery and JOIN. No submission is made by the build. The project name NNTP 3.0 makes no assignment in the NNTP VERSION capability defined by [RFC 3977, Section 3.3.2](https://www.rfc-editor.org/rfc/rfc3977.html#section-3.3.2).

| Document | Scope |
| --- | --- |
| [Network News Transfer Protocol 3.0 (NNTP 3.0)](draft-borror-nntp3-05.md) | Server modes, anonymous reading on public servers, server-wide accounts and threaded discussion over TCP with TLS, attachments, profiles, group charters, owners, pins and long polling |
| [NNTP 3.0 Public Federation](draft-borror-nntp3-federation-05.md) | Public servers only, with `PEER`, `PULL`, `FETCH` and optional `PROFILE` over mutual TLS |
| [NNTP 3.0 over HTTPS](draft-borror-nntp3-https-04.md) | Optional HTTP mapping and trusted gateway to a native server, including anonymous reading on public servers |

## Earlier revisions

The previous 0.3 sources are [core 04](draft-borror-nntp3-04.md), [federation 04](draft-borror-nntp3-federation-04.md) and [HTTPS 03](draft-borror-nntp3-https-03.md). The new working revisions replace per-group memberships with server-wide accounts, server invitations and group owners. They also let anyone who can reach a public server read without an account. Find the matching chapters, examples and test tools at `e31c47a`.

Earlier 0.3 sources include [core 03](draft-borror-nntp3-03.md), [federation 03](draft-borror-nntp3-federation-03.md) and [HTTPS 02](draft-borror-nntp3-https-02.md). Their successors defined optional `charter-1` for local group metadata and ordered pins.

Before those came [core 02](draft-borror-nntp3-02.md), [federation 02](draft-borror-nntp3-federation-02.md) and [HTTPS 01](draft-borror-nntp3-https-01.md). Their successors added optional `profiles-1` without changing the base wire version.

Previous sources for wire 0.2 remain available in [core 01](draft-borror-nntp3-01.md), [federation 01](draft-borror-nntp3-federation-01.md) and [HTTPS 00](draft-borror-nntp3-https-00.md).

The [0.1 core](draft-borror-nntp3-00.md) is the [posted individual Internet-Draft](https://datatracker.ietf.org/doc/draft-borror-nntp3/00/). The [0.1 federation source](draft-borror-nntp3-federation-00.md) corresponds to [submission 174257](https://datatracker.ietf.org/submit/status/174257/). Find the matching examples, line protocol source and test tools at `b0f6dd1`. See [migration notes](../specification/migration.md) for incompatible changes. Revision suffixes such as `-01` count editorial revisions independently of the wire version.

## Reviewing the core

1. **Scope and discovery.** Sections 1 and 3 describe private and public servers. Check the operator-supplied host, port and trust configuration, the anonymous greeting and `HELLO 0.4`. The previously unsubmitted native companion is now part of the core.
2. **Access and synchronization.** Read Appendix A alongside the [worked conversation](../examples/line.md). Every account can list, read and post in every group. When the operator disables an account, every request with one of its sessions gets 401, including a waiting SYNC. After the operator re-enables it and issues a new session, the old token still gets 401 and a saved cursor continues.
3. **Anonymous reading.** Read the "Reading without an account" section with Appendix B. On a public server GROUPS, SYNC, ARTICLE and, where advertised, DOWNLOAD, CHARTER without an object and FINGER for a redistributable profile work without a session. Check that `reader.read` is always false, that the anonymous stream holds publications only, and that READ, POST and every other command get 401. A bad token is never treated as anonymous. An account's cursor without a session and an anonymous cursor with one both get 409 `reset`. A private server answers the same commands with 401 before any lookup. The `public` mode in discovery is the only signal. There is no new discovery field or extension name. Disabling an account on a public server does not stop that person from reading anonymously.
4. **Evidence.** The experiment and implementation status sections distinguish the proposed experiment from the implementations tested so far. A second independent server remains an open test. See the [conformance cases](../conformance/README.md).
5. **Author review.** Before a future submission, review the author address, date, references, [IETF contribution terms](https://www.ietf.org/about/note-well/) and generated boilerplate. Confirm that readers can reach the implementation links and that the cited behavior is available there.

## Reviewing federation

Read the [implementation chapter](../specification/federation/README.md) alongside the [three-server example](../examples/federation.md). Check immutable mode, author consent, peer grants and verification of relayed articles. Appendix A has a reproducible signature. Appendix B shows the permitted delivery paths. [Run the tests](../conformance/README.md#try-federation-locally) before changing the wire format.

## Reviewing HTTPS access

Compare the [command mapping](../specification/transports/https.md) and [retry example](../examples/native.md). Review discovery before credentials, authorization of each command, bounded lines and binary file framing. Exercise [both transports on one server](../conformance/README.md#try-the-line-protocol). Check that a gateway isolates concurrent sessions, validates the upstream and advertises only end-to-end capabilities. On a public server, check that the mapped reading requests succeed without an Authorization header, that every 401 still carries a Bearer challenge, that a bad token is never downgraded to anonymous and that a gateway neither adds nor drops credentials.

## Build locally

The source uses [Mmark](https://github.com/mmarkdown/mmark) Markdown. The following commands run from the repository root and keep the tools under `ietf/.tools`. They assume Python 3 and Go. The checker for `--check` needs Node.js and npm. If those are missing, run `python3 -m pip install nodejs-wheel==24.19.0` inside the activated environment before the npm step.

```sh
python3 -m venv ietf/.tools
. ietf/.tools/bin/activate
python3 -m pip install xml2rfc==3.35.0
GOBIN="$VIRTUAL_ENV/bin" go install github.com/mmarkdown/mmark/v2@v2.2.51
npm install --prefix "$VIRTUAL_ENV" --ignore-scripts --no-save @ietf-tools/idnits@3.4.0
export PATH="$VIRTUAL_ENV/node_modules/.bin:$PATH"
python3 ietf/build.py --check
python3 ietf/build.py --draft federation --check
python3 ietf/build.py --draft https --check
```

The first build retrieves public RFC bibliography entries from the IETF. Until the new core is published, the build resolves each companion's core reference from the local core source. Once the RFC entries are cached, `python3 ietf/build.py --offline --check` reuses them. The build has no upload step.

The default build selects the core. Use `--draft federation` or `--draft https` to build a companion, including in offline mode. Open the matching HTML file under `ietf/build/`, for example `draft-borror-nntp3-https-04.html`. The same directory contains paginated plain text (`.txt`) and self-contained RFCXML (`.xml`). Edit the Markdown source and rebuild. Git ignores the generated files and bibliography cache.

`--check` runs [idnits](https://github.com/ietf-tools/idnits) in normal and submission modes on the XML and text. Errors and warnings fail the build with one documented exception. The normal check reports `NORMATIVE_REFERENCE_TO_DRAFT` for each companion's required reference to `draft-borror-nntp3-05`. This is a real publication dependency. A companion cannot become an RFC ahead of its core dependency. Submission mode remains strict. Offline checks skip Datatracker and live RFC metadata lookups. Run `python3 conformance/check.py` separately to check the worked exchanges.

## Revising the document

Keep the chapters, examples and Internet-Draft aligned when a protocol rule changes. Update the date in the Markdown header before submission. Keep `-00` through review of the initial version. For a subsequent published revision, change the filename, the header's `seriesInfo.value` and the source filename in `build.py` together. The [IETF author guide](https://authors.ietf.org/submitting-your-internet-draft) describes the separate submission process.
