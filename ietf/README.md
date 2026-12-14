# NNTP 3.0 Internet-Drafts

These documents propose experiments. None is an RFC or an IETF standard.

| Document | Status | Scope |
| --- | --- | --- |
| [Core source](draft-borror-nntp3-00.md) | [Posted individual Internet-Draft](https://datatracker.ietf.org/doc/draft-borror-nntp3/00/) | Private threaded discussion over HTTPS, attachments and live updates |
| [Selective federation](draft-borror-nntp3-federation-00.md) | [IETF submission 174257](https://datatracker.ietf.org/submit/status/174257/) | Optional `federation-1` reader and peer operations |
| [Native TLS transport](draft-borror-nntp3-native-00.md) | Local review copy, unsubmitted | Optional line protocol for private readers |

The [specification chapters](../README.md#specification) at revision `559f83a` describe the same wire version, `0.1`. The `-00` suffix identifies the first Internet-Draft revision. The project name makes no assignment in the NNTP VERSION capability defined by [RFC 3977, Section 3.3.2](https://www.rfc-editor.org/rfc/rfc3977.html#section-3.3.2).

## Reviewing the core

1. **Scope and discovery.** Sections 1 and 3 describe operator-provisioned private groups. The experiment keeps the deployed paths so existing implementations can interoperate. Review the option of supplying a discovery URL and returning resource links before widening deployment. See [RFC 9205, Section 4.4](https://www.rfc-editor.org/rfc/rfc9205.html#section-4.4).
2. **Access and synchronization.** Read Appendix A alongside the [worked conversation](../examples/private-group.md). A former member gets 404. After readmission, that member's old cursor gets 409. A queued reply still needs the author's consent.
3. **Evidence.** Sections 11 and 12 distinguish the proposed experiment from the implementations tested so far. A second independent server remains an open test. See the [conformance cases](../conformance/README.md).
4. **Author review.** Before a future submission, review the author address, date, references, [IETF contribution terms](https://www.ietf.org/about/note-well/) and generated boilerplate. Confirm that readers can reach the implementation links and that the cited behavior is available there.

## Reviewing federation

Read the [implementation chapter](../specification/0009-federation.md) alongside the [three-server example](../examples/federation.md). Check the cost of direct private peering, the fixed roster, the decision to start with empty history, and whether the separate reader collection gives authors enough control. Appendix A has a reproducible signature. Appendix B shows the permitted delivery paths. [Run the tests](../conformance/README.md#try-federation-locally) before changing the wire format.

## Reviewing native TLS

Compare the [command mapping](../specification/0010-native.md) and [retry example](../examples/native.md). Review discovery before credentials, authorization of each command, bounded lines and binary file framing. Exercise [both transports on one server](../conformance/README.md#try-native-tls). HTTPS remains required.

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
python3 ietf/build.py --draft native --check
```

The first build retrieves public bibliography entries from the IETF. After that, `python3 ietf/build.py --offline --check` reuses the cache. The build has no upload step.

The default build selects the core. Use `--draft federation` or `--draft native` to build a companion, including in offline mode. Open the matching HTML file under `ietf/build/`, for example `draft-borror-nntp3-native-00.html`. The same directory contains paginated plain text (`.txt`) and self-contained RFCXML (`.xml`). Edit the Markdown source and rebuild. Git ignores the generated files and bibliography cache.

`--check` runs [idnits](https://github.com/ietf-tools/idnits) in normal and submission modes on the XML and text. Errors and warnings fail the build with one documented exception. The normal check reports `NORMATIVE_REFERENCE_TO_DRAFT` for each companion's required reference to `draft-borror-nntp3-00`. This is a real publication dependency. A companion cannot become an RFC ahead of its core dependency. Submission mode remains strict. Offline checks skip Datatracker and live RFC metadata lookups. Run `python3 conformance/check.py` separately to check the worked exchanges.

## Revising the document

Keep the chapters, examples and Internet-Draft aligned when a protocol rule changes. Update the date in the Markdown header before submission. Keep `-00` through review of the initial version. For a subsequent published revision, change the filename, the header's `seriesInfo.value` and the source filename in `build.py` together. The [IETF author guide](https://authors.ietf.org/submitting-your-internet-draft) describes the separate submission process.
