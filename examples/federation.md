# A seed swap on three servers

Ada posts at Alpha. Bo uses Bravo. Cy uses Cedar. Each school operates its own server. The schools share a public seed catalog. Only Alpha and Bravo share the private garden discussion. A third group for Alpha's staff stays on Alpha.

```text
Public seed catalog           Alpha ───► Bravo ───► Cedar
                                └─────────────────► Cedar

Private garden discussion     Alpha ◄──► Bravo

Staff                         Alpha
```

Arrows show delivery. The receiving server initiates each HTTPS request. The operators exchanged URLs, certificate pins and signing keys and approved the directions shown. Each connection uses mutual TLS. All identifiers and keys below are for testing.

## One post, two paths

Ada publishes “Seed swap” on Alpha. Bravo has already pulled a copy. Cedar asks Bravo for its first page. Here `/pull` is the path Bravo gave Cedar during setup. The response includes Alpha's original signature. HTTP header lines use CRLF and the formatted JSON uses LF with no final newline.

```http
POST /pull HTTP/1.1
Host: bravo.example
Content-Type: application/json
Content-Length: 92

{"protocol":"federation-2","sharedGroupID":"3e5b6eb5-9259-45a4-a9cf-632df21f5032","limit":1}

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Content-Length: 940

{
  "protocol": "federation-2",
  "sharedGroupID": "3e5b6eb5-9259-45a4-a9cf-632df21f5032",
  "records": [
    {
      "record": {
        "alg": "Ed25519",
        "article": {
          "author": {
            "id": "p7",
            "name": "Ada"
          },
          "body": "Bring seeds.",
          "id": "257a28cc-d803-4d9a-bf13-8b25a65e4f83",
          "parentID": null,
          "publishedAt": "2026-12-14T08:00:00Z",
          "subject": "Seed swap",
          "threadID": "257a28cc-d803-4d9a-bf13-8b25a65e4f83"
        },
        "audience": [],
        "distribution": "public",
        "format": "federation-2",
        "keyID": "k1",
        "originServerID": "alpha",
        "parentHash": null,
        "sharedGroupID": "3e5b6eb5-9259-45a4-a9cf-632df21f5032"
      },
      "signature": "eTJ2QqWdHoVJRNCs8baS3W3UqlvC-cnCPvN1lvdrl3P5U0GAZUcbescLqSFd7ImCiUvf6Wj9AFq1qEBgkP2uAA"
    }
  ],
  "cursor": "B1",
  "more": false
}
```

Cedar first checks the page and the public group's distribution and audience. Its operator pinned this unpadded base64url Ed25519 public key for Alpha's `k1` in this group.

```text
Ueom_V96GIusGh7bsM9BPc-0LM_qENFyPNm24FK0G28
```

To verify, canonicalize just `record` using [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785.html). Prefix the bytes with `NNTP3 federation-2` and a single LF. Verify the decoded signature over that entire sequence. The SHA-256 of the canonical record alone is the `parentHash` to use in a reply.

```text
6ec09301aebf918c80add8ab7cf33f8cc83b2103e032e7a6f3290593dfb63927
```

Cedar inserts the post, shows it as unread to Cy and saves `B1` together. Cy marks it read. When Cedar pulls directly from Alpha, the same signed record arrives again. Cedar saves Alpha's position independently. Cy still has one post, marked read. Neither supplier learns about the read.

## Catch up

Cedar checks Bravo again. There have been no new publications. The position stays put.

```http
POST /pull HTTP/1.1
Host: bravo.example
Content-Type: application/json
Content-Length: 95

{"protocol":"federation-2","sharedGroupID":"3e5b6eb5-9259-45a4-a9cf-632df21f5032","since":"B1"}

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Content-Length: 122

{"protocol":"federation-2","sharedGroupID":"3e5b6eb5-9259-45a4-a9cf-632df21f5032","records":[],"cursor":"B1","more":false}
```

If Bravo loses its stored positions and Cedar repeats that request, Bravo replies `409` with `{"error":"reset"}`. Cedar repeats the initial scan, keeping the known article IDs, digests, suppressed threads and Cy's read flag. A file or signature failure must leave the previous page uncommitted.

## A private feed stays private

Cedar knows the restricted group's `sharedGroupID` and tries a cursor from the public feed. Bravo checks access first. Cedar gets exactly the response it would get for a nonexistent group.

```http
POST /pull HTTP/1.1
Host: bravo.example
Content-Type: application/json
Content-Length: 95

{"protocol":"federation-2","sharedGroupID":"3e5b6eb5-9259-45a4-a9cf-632df21f5031","since":"B1"}

HTTP/1.1 404 Not Found
Content-Type: application/json
Cache-Control: no-store
Content-Length: 21

{"error":"not_found"}
```

Even Alpha cannot use Bravo as a relay for another school's private article. Only Bravo's own private publications may leave Bravo. If Alpha withdraws Bravo's private grant, Bravo can still serve what it had already downloaded under its own retention policy. It loses access to new transfers from Alpha, including requests for the bytes of a previously referenced file.

[Read the rules](../specification/federation/README.md) · [Download the signature fixture](../conformance/testdata/federation.json) · [Run the tests](../conformance/README.md#try-federation-locally)
