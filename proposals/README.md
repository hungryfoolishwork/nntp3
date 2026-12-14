# Protocol proposals

Proposals are design discussions. An implementation can rely on a rule once it appears in a versioned [specification chapter](../README.md#specification).

Start a Markdown file here with a short descriptive name. Use the following outline.

1. **Problem.** Describe the user action or interoperability problem and the two endpoints involved.
2. **Exchange.** Show the smallest complete request and response, followed by one failure.
3. **Compatibility.** Specify capability discovery and behavior when one side lacks support. Explain any need for a new wire version.
4. **Privacy.** State who can see the new information, what happens when access is revoked and whether anything leaves a private server.
5. **Recovery.** Account for retries, duplicate requests, interrupted transfers and a reader returning after time offline.
6. **Evidence.** Give a test another implementer can run. Link to any implementation experiments and record unresolved questions.

When a proposal is incorporated, link it to the resulting chapter and conformance cases.
