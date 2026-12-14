# 0009 · Selective federation

Two schools can run their own news servers and share a garden discussion. Ada signs in at Alpha. Bo signs in at Bravo. Both servers keep a local copy of the thread. Either school can keep reading and accepting replies during an outage. When the link returns, both catch up. Neither school needs the other's passwords or reading history.

**Status.** Experimental companion to wire version `0.1`. This chapter introduces the optional `federation-1` extension. The [companion draft](../ietf/draft-borror-nntp3-federation-00.md) defines the precise fields, validation and failure rules. [Follow a signed article across three servers](../examples/federation.md) or [run the exchange](../conformance/README.md#try-federation-locally).

## Choose a distribution policy

| Policy | Who can serve the discussion? | Can a server forward an imported article? |
| --- | --- | --- |
| `private` | Only the original server. Every core group has this policy. | No peer transfer. |
| `federated-private` | The named operators on a fixed roster of 2–64 servers. Each origin grants each recipient access directly. | No, including to another roster member. |
| `public` | Independent operators who arrange feeds. Anyone receiving the content may redistribute it. | Yes, preserving the origin's signature. |

`public` describes redistribution. Every server still controls who can sign in, read, publish or fetch a feed. A server with no peers can continue to implement the entire core.

A group created with `POST /groups` stays private. Installing software, connecting a peer, or choosing a matching group name never exports earlier conversations. The owner and operator must provision a **new, initially empty** shared group. Changing its distribution or private roster requires a new community and fresh memberships.

## Set up a community

1. Agree on one random UUIDv4 for the discussion. Bind it to one local group and owner on each server. Local names and IDs may differ. A shared community ID connects the copies.
2. Pin the policy and audience on each server. A private roster lists distinct persistent server IDs in ascending ASCII order. Use `[]` for public distribution.
3. Configure a separate grant for each direction. To deliver Alpha's posts to Bravo, Alpha permits Bravo to fetch, and Bravo configures Alpha's complete HTTPS pull and file URLs. Repeat in reverse for replies. A grant covers retained exportable history.
4. Verify TLS identities and signing keys independently through a trusted operator channel. Use TLS 1.3 or later with mutual authentication, certificate validation and leaf pins. Disable early data and resumption. Never follow redirects. A receiver must trust each signing origin for the community, even behind a relay.

A new peer obtains no reader membership. A new member obtains no peer permission. No central account, directory or server assigns article order.

## Reader changes

Discover `federation-1` in `GET /nntp3`. A client that lacks support continues to see all of its ordinary private groups. A supporting reader uses the same account and session and requests the shared collection separately. Paths below are relative to `/nntp3/0.1`.

| Action | Request | Change from the core |
| --- | --- | --- |
| List shared memberships | `GET /federation/groups` | Entries add `community`, `distribution` and `audience`. Creation is administrative. |
| Invite a reader | `POST /federation/groups/{g}/memberships` | Give the recipient the three extra fields from the response along with the invitation. |
| Accept an invitation | `POST /federation/join` | Add those three fields to either form of join. Wrong values or collection yield `400 invalid_invite` without consuming the secret. |
| Publish | `PUT /federation/groups/{g}/articles/{id}` | Confirm the distribution and recipients, then echo the same three fields. |
| Read and synchronize | `GET /federation/groups/{g}/articles/{id}` and `POST /federation/groups/{g}/sync` | Show the signing `origin` alongside the author in articles and summaries. |

Apply the same path change to the remaining group operations, including read flags, membership administration, uploads and downloads. Scope caches, memberships and queued drafts to the collection as well as the core IDs. A wrong-collection group lookup returns `404`. Stop shared operations if the advertisement disappears. Never retry a shared write on a core path.

For example, Ada starts a discussion for the two schools. Her reader shows Alpha and Bravo before sending this body.

```json
{
  "subject": "School garden",
  "body": "Who can water on Friday?",
  "community": "3e5b6eb5-9259-45a4-a9cf-632df21f5031",
  "distribution": "federated-private",
  "audience": ["alpha", "bravo"]
}
```

The server checks the membership and rejects missing distribution fields with `400 invalid_request` or a different audience with `409 conflict`. A `201` confirms local publication. Other servers may be offline, decline a thread, or keep a shorter history.

## Peer exchange

The peer endpoints are operator-supplied HTTPS URLs. Send no reader credentials. All peer requests are JSON POSTs. Responses carry `Cache-Control: no-store`.

1. **Sign at publication.** Replace the account ID with a stable per-community author alias. Omit read state. Sign the canonical record, including the origin, community, policy, audience, parent digest and any file descriptors. Keep that signature across hops. The [test vector](../conformance/testdata/federation.json) provides a key, envelope and record hash.
2. **Pull a page.** Send `protocol`, `community`, optional `since` and optional `limit` (1–16, default 8). Check the grant before interpreting the cursor. The response echoes the protocol and community and includes `records`, `state` and `more`.
3. **Validate before committing.** Verify every origin and signature against local configuration. Key the article by community and article UUID across all paths. Ignore repeats, isolate conflicting versions and hold replies until the exact parent arrives. A bad signature stops the page without advancing the cursor.
4. **Fetch referenced files.** Request `protocol`, `community`, article `id` and `sha256` at the same supplier's file URL. Check the grant and the article's signed attachment list. Verify length and digest before publishing. Never expose a general lookup by digest.
5. **Commit together.** Store records, pending replies, suppression markers, file references, reader changes and the supplier's new position atomically. A repeat cannot reset a read flag. Continue while `more` is true, then poll with backoff.

Each server controls moderation and retention. Withholding a root suppresses its descendants locally. Keep enough state to prevent replay from undoing suppression. Reset affected reader and peer cursors when removing articles. Absence from a supplier's snapshot never deletes a different server's copy.

## Withdrawal and recovery

A revoked peer gets `404 not_found`, even with a formerly valid cursor or a file digest. Recheck the grant before releasing data and discard uncommitted transfers on withdrawal. On readmission, return `409 reset` for the old position. Restart without `since`, retaining duplicate detection, local moderation and reading state.

Each operator must withdraw its own grants. No revocation can recall downloaded copies. A private roster limits permitted recipients but each recipient can read the plaintext. Keep sensitive discussions local if those operators cannot be trusted.

The [migration plan](0006-security.md#migration-plan) applies hop by hop. Peers can require hybrid key agreement. The current Ed25519 article signatures and conventional certificate authentication are classical. A future signing profile needs a new signed format and explicit verification rules.
