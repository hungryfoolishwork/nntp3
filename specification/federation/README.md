# Selective federation

Two schools can run their own news servers and share a garden discussion. Ada signs in at Alpha. Bo signs in at Bravo. Both servers keep a local copy of the thread. Either school can keep reading and accepting replies during an outage. When the link returns, both catch up. Neither school needs the other's passwords or reading history.

**Status.** Experimental companion to wire version `0.2`. This chapter introduces the optional `federation-2` extension. The [companion draft](../../ietf/draft-borror-nntp3-federation-01.md) defines the precise fields, validation and failure rules. [Follow a signed article across three servers](../../examples/federation.md) or [run the exchange](../../conformance/README.md#try-federation-locally).

## Choose a distribution policy

| Policy | Who can serve the discussion? | Can a server forward an imported article? |
| --- | --- | --- |
| `local` | Only the original server. Every core group has this policy. | No peer transfer. |
| `restricted` | The named operators on a fixed roster of 2–64 servers. Each origin grants each recipient access directly. | No, including to another roster member. |
| `public` | Independent operators who arrange feeds. Anyone receiving the content may redistribute it. | Yes, preserving the origin's signature. |

`public` describes redistribution. Every server still controls who can sign in, read, publish or fetch a feed. A server with no peers can continue to implement the entire core.

A group created with `CREATE object` stays private. Installing software, connecting a peer, or choosing a matching group name never exports earlier conversations. The owner and operator must provision a **new, initially empty** shared group. Changing its distribution or roster requires a new shared group and fresh memberships.

## Set up a shared group

1. Agree on one random UUIDv4 for the discussion. Bind it to one local group and owner on each server. Local names and IDs may differ. The `sharedGroupID` connects the copies.
2. Pin the policy and audience on each server. A restricted roster lists distinct persistent server IDs in ascending ASCII order. Use `[]` for public distribution.
3. Configure a separate grant for each direction. To deliver Alpha's posts to Bravo, Alpha permits Bravo to fetch, and Bravo configures Alpha's peer host, port and certificate identity. Repeat in reverse for replies. A grant covers retained exportable history.
4. Verify TLS identities and signing keys independently through a trusted operator channel. Use TLS 1.3 or later with mutual authentication, certificate validation and leaf pins. Disable early data and resumption. Never follow redirects. A receiver must trust each signing origin for the shared group, even behind a relay.

A new peer obtains no reader membership. A new member obtains no peer permission. No central account, directory or server assigns article order.

## Reader changes

Discover `federation-2` in the selected [version entry](../transports/line.md#open-a-connection). A client that lacks support continues to see all of its ordinary private groups. A supporting reader uses the same account and session and requests the shared collection separately. Shared commands begin with `SHARED` as shown below.

| Action | Request | Change from the core |
| --- | --- | --- |
| List shared memberships | `SHARED GROUPS` | Entries add `sharedGroupID`, `distribution` and `audience`. Creation is administrative. |
| Invite a reader | `SHARED INVITE g object` | Give the recipient the three extra fields from the response along with the invitation. |
| Accept an invitation | `SHARED JOIN object` | Add those three fields to either form of join. The returned `group` includes them too. Wrong values or collection yield `400 invalid_invite` without consuming the secret. |
| Publish | `SHARED POST g id object` | Confirm the distribution and recipients, then echo the same three fields along with the local `membershipID`. |
| Read and synchronize | `SHARED ARTICLE g id` and `SHARED SYNC g object` | Show `article.originServerID` alongside the author in articles and summaries. |

Apply the same prefix to the remaining group operations, including read flags, membership administration, uploads and downloads. Scope caches, memberships and queued drafts to the collection as well as the core IDs. A wrong-collection group lookup returns `404`. Stop shared operations if the advertisement disappears. Never retry a shared write in a private group.

For example, Ada starts a discussion for the two schools. Her reader shows Alpha and Bravo before sending this body.

```json
{
  "membershipID": "m3",
  "subject": "School garden",
  "body": "Who can water on Friday?",
  "sharedGroupID": "3e5b6eb5-9259-45a4-a9cf-632df21f5031",
  "distribution": "restricted",
  "audience": ["alpha", "bravo"]
}
```

The server [checks the intended membership](../reader/access.md#bind-a-write-to-a-membership) before publication, including on retries. It rejects missing distribution fields with `400 invalid_request` or a different audience with `409 conflict`. A `201` confirms local publication. Other servers may be offline, decline a thread, or keep a shorter history.

## Peer exchange

Use `federation-2` as both the peer `protocol` and signed `format`. Each signed record names the signing server in `originServerID` and the verification key in `keyID`. The signing prefix is `NNTP3 federation-2` followed by one LF. Readers receive `article.originServerID` from the record's outer `originServerID`. A peer must never translate the fields of an older signed record or reuse its signature.


Provision a dedicated TCP port for mutually authenticated TLS. Pin each certificate to the configured server ID. Disable early data and resumption. Never send reader credentials. After `200 NNTP3 ready`, Bravo sends `PEER 0.2 bravo`. Alpha checks the ID against the client certificate and replies `200 {"serverID":"alpha","protocol":"federation-2"}`. Verify the response before requesting anything. Use the [core framing](../transports/line.md#frame-the-stream) with at most 4096 bytes per request object. Send one command at a time. Recheck each grant before releasing data. `QUIT` ends the session.

1. **Sign at publication.** Replace the account ID with a stable per-group author alias. Keep `reader` and `membershipID` out of the record. Sign the canonical record, including `originServerID`, `sharedGroupID`, policy, audience, parent digest and any file descriptors. Keep that signature across hops. The [test vector](../../conformance/testdata/federation.json) provides a key, envelope and record hash.
2. **Pull a page.** Send `PULL object` with `protocol`, `sharedGroupID`, optional `since` and optional `limit` (1–16, default 8). Check the grant before interpreting the cursor. The response echoes the protocol and shared group ID and includes `records`, `cursor` and `more`.
3. **Validate before committing.** Verify every signing server and signature against local configuration. Key the article by shared group ID and article UUID across all paths. Ignore repeats, isolate conflicting versions and hold replies until the exact parent arrives. A bad signature stops the page without advancing the cursor.
4. **Fetch referenced files.** Send `FETCH object` with `protocol`, `sharedGroupID`, article `id` and `sha256` to the same supplier. Success uses the core `200 BYTES n` framing. Check the grant and the article's signed attachment list. Verify length and digest before publishing. Never expose a general lookup by digest.
5. **Commit together.** Store records, pending replies, suppression markers, file references, reader changes and the supplier's new position atomically. A repeat cannot reset a read flag. Continue while `more` is true, then poll with backoff.

Each server controls moderation and retention. Withholding a root suppresses its descendants locally. Keep enough state to prevent replay from undoing suppression. Reset affected reader and peer cursors when removing articles. Absence from a supplier's snapshot never deletes a different server's copy.

## Withdrawal and recovery

A revoked peer gets `404 not_found`, even with a formerly valid cursor or a file digest. Recheck the grant before releasing data and discard uncommitted transfers on withdrawal. On readmission, return `409 reset` for the old position. Restart without `since`, retaining duplicate detection, local moderation and reading state.

Each operator must withdraw its own grants. No revocation can recall downloaded copies. A restricted roster limits permitted recipients but each recipient can read the plaintext. Keep sensitive discussions local if those operators cannot be trusted.

The [migration plan](../security.md#migration-plan) applies hop by hop. Peers can require hybrid key agreement. The current Ed25519 article signatures and conventional certificate authentication are classical. A future signing profile needs a new signed format and explicit verification rules.
