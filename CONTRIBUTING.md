# Contributing to NNTP 3.0

A useful contribution can start with two reasonable implementations that disagree. Describe the smallest exchange that reproduces the difference, the behavior you expected and the rule each side followed. Use invented accounts and placeholders for credentials.

## Improve an existing rule

Edit the relevant [chapter](specification/README.md) and [working Internet-Draft](ietf/README.md), update the [worked example](examples/private-group.md) if the exchange changes, and add a [conformance case](conformance/README.md) that another implementation can run. Keep server storage, client interface choices and deployment instructions in their own projects.

Run the offline check from this repository's root with Python 3.

```sh
python3 conformance/check.py -v
```

Keep published and submitted revisions intact. Use `id` for an object's own identifier and uppercase `ID` in compound names such as `membershipID`.

For [federation](specification/federation/README.md) changes, update the [companion draft](ietf/draft-borror-nntp3-federation-04.md) and [signed example](examples/federation.md) together. Run the [three-server test](conformance/README.md#try-federation-locally).

For changes to core wire behavior, also try the [live client](conformance/README.md#exercise-a-live-server) on a disposable server. Record the cases you ran and what remains untested. No particular server implementation is required.

## Propose new behavior

Use the [proposal outline](proposals/README.md). Explain how a small private server and a client without the change continue to work. Include a failure case and describe the effects on access, cached data and offline clients.

The [MIT License](LICENSE) applies to this repository.
