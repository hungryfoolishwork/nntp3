# A seed swap on three servers

Alpha, Bravo and Cedar are independent public servers. Each school has its own namespace and reader accounts. Anyone who can reach one of these servers can read there without an account, but posting needs a local account. They bind the same feed ID to one group each. Alpha also runs a separate private server for staff. That installation has no feed.

```text
Seed catalog      Alpha ───► Bravo ───► Cedar
                    └─────────────────► Cedar
```

Arrows show delivery. The receiving server initiates each connection. The operators exchanged peer addresses, certificate pins and signing keys and approved the directions shown. Each connection uses mutual TLS. All identifiers and keys below are for testing.

## One post, two paths

Ada publishes “Seed swap” on Alpha. Bravo has already pulled a copy. Cedar asks Bravo for its first page. After mutual TLS, Cedar checks Bravo's identity. The response to PULL includes Alpha's original signature. Direction markers are illustrative. Every JSON object occupies a single line.

```text
< 200 NNTP3 ready
> PEER 0.4 cedar
< 200 {"serverID":"bravo","protocol":"federation-3"}
```

```text
> PULL {"protocol":"federation-3","sharedGroupID":"3e5b6eb5-9259-45a4-a9cf-632df21f5032","limit":1}
< 200 {"protocol":"federation-3","sharedGroupID":"3e5b6eb5-9259-45a4-a9cf-632df21f5032","records":[{"record":{"alg":"Ed25519","article":{"author":{"id":"p7","name":"Ada"},"body":"Bring seeds.","id":"257a28cc-d803-4d9a-bf13-8b25a65e4f83","parentID":null,"publishedAt":"2026-12-14T08:00:00Z","subject":"Seed swap","threadID":"257a28cc-d803-4d9a-bf13-8b25a65e4f83"},"format":"federation-3","keyID":"k1","originServerID":"alpha","parentHash":null,"sharedGroupID":"3e5b6eb5-9259-45a4-a9cf-632df21f5032"},"signature":"Ys-UG_om_gvfJeUoiLCSU2ry8muAS6x5qzOWqnD26caT72-cMxuVyj2SR8y4K29nXAiAhWGE-cEp8vfTZq5cCg"}],"cursor":"B1","more":false}
```

Cedar first checks the page, the feed binding and Bravo’s authority to supply it. Its operator pinned this unpadded base64url Ed25519 public key for Alpha's `k1` in this group.

```text
Ueom_V96GIusGh7bsM9BPc-0LM_qENFyPNm24FK0G28
```

To verify, canonicalize just `record` using [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785.html). Prefix the bytes with `NNTP3 federation-3` and a single LF. Verify the decoded signature over that entire sequence. The SHA-256 of the canonical record alone is the `parentHash` to use in a reply.

```text
333e324b1c2a8e1307ccf52763d2da6003deffcff0c523cba21e8a0d70cdd411
```

Cedar inserts the post, shows it as unread to Cy and saves `B1` together. Cy marks it read. When Cedar pulls directly from Alpha, the same signed record arrives again. Cedar saves Alpha's position independently. Cy still has one post, marked read. Neither supplier learns about the read.

## Catch up

Cedar checks Bravo again. There have been no new publications. The position stays put.

```text
> PULL {"protocol":"federation-3","sharedGroupID":"3e5b6eb5-9259-45a4-a9cf-632df21f5032","since":"B1"}
< 200 {"protocol":"federation-3","sharedGroupID":"3e5b6eb5-9259-45a4-a9cf-632df21f5032","records":[],"cursor":"B1","more":false}
```

If Bravo loses its stored positions and Cedar repeats that request, Bravo replies `409` with `{"error":"reset"}`. Cedar repeats the initial scan, keeping the known article IDs, digests, suppressed threads and Cy's read flag. A file or signature failure must leave the previous page uncommitted.

## An ungranted feed

Cedar tries the cursor against a different public feed that Bravo has not granted to Cedar. Bravo checks the grant before interpreting the cursor.

```text
> PULL {"protocol":"federation-3","sharedGroupID":"3e5b6eb5-9259-45a4-a9cf-632df21f5031","since":"B1"}
< 404 {"error":"not_found"}
```

The missing grant blocks this transfer. It cannot prevent a different recipient from passing on public copies.

[Read the rules](../specification/federation/README.md) · [Download the signature fixture](../conformance/testdata/federation.json) · [Run the tests](../conformance/README.md#try-federation-locally)
