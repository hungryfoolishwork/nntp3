# Internet-Draft for review

[NNTP 3.0: Private Threaded Discussion over HTTPS](draft-borror-nntp3-00.md) is the source for a proposed individual Internet-Draft with an intended status of Experimental. This is a local review copy. It has no IETF standing.

The [specification chapters](../README.md#specification) at revision `559f83a` describe the same wire version, `0.1`. The `-00` suffix identifies the first Internet-Draft revision. The project name makes no assignment in the NNTP VERSION capability defined by [RFC 3977, Section 3.3.2](https://www.rfc-editor.org/rfc/rfc3977.html#section-3.3.2).

## What to review

1. **Scope and discovery.** Sections 1 and 3 describe operator-provisioned private groups. The experiment keeps the deployed paths so existing implementations can interoperate. Review the option of supplying a discovery URL and returning resource links before widening deployment. See [RFC 9205, Section 4.4](https://www.rfc-editor.org/rfc/rfc9205.html#section-4.4).
2. **Access and synchronization.** Read Appendix A alongside the [worked conversation](../examples/private-group.md). A former member gets 404. After readmission, that member's old cursor gets 409. A queued reply still needs the author's consent.
3. **Evidence.** Sections 11 and 12 distinguish the proposed experiment from the implementations tested so far. A second independent server remains an open test. See the [conformance cases](../conformance/README.md).
4. **Author review.** Before a future submission, review the author address, date, references, [IETF contribution terms](https://www.ietf.org/about/note-well/) and generated boilerplate. Confirm that readers can reach the implementation links and that the cited behavior is available there.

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
```

The first build retrieves public bibliography entries from the IETF. After that, `python3 ietf/build.py --offline --check` reuses the cache. The build has no upload step.

Open `ietf/build/draft-borror-nntp3-00.html` to read the draft. The same directory contains paginated plain text (`.txt`) and self-contained RFCXML (`.xml`). Edit the Markdown source and rebuild. Git ignores the generated files and bibliography cache.

`--check` runs [idnits](https://github.com/ietf-tools/idnits) in normal and submission modes on the XML and text. Warnings and errors fail the build. Offline checks skip Datatracker and live RFC metadata lookups. Run `python3 conformance/check.py` separately to check the worked exchange.

## Revising the document

Keep the chapters, examples and Internet-Draft aligned when a protocol rule changes. Update the date in the Markdown header before submission. Keep `-00` through review of the initial version. For a subsequent published revision, change the filename, the header's `seriesInfo.value` and the source filename in `build.py` together. The [IETF author guide](https://authors.ietf.org/submitting-your-internet-draft) describes the separate submission process.
