# Public federation

NNTP 3.0 wire version `0.3` reserves peer exchange for **public servers**. Public means every published article and attachment may be redistributed, even before the operator establishes the first feed. Private servers never offer a peer listener, send articles to peers or accept imports. For confidential discussions, run a separate private server with its own identity, storage and namespace.

The [public federation draft](../../ietf/draft-borror-nntp3-federation-02.md) defines `federation-3`. See a [three-server relay](../../examples/federation.md) and [run it locally](../../conformance/README.md#try-federation-locally).

## Connect two public servers

1. Give the discussion a random UUIDv4, the `sharedGroupID`. On each public server bind it to exactly one local group. The same group can be `school.garden` at Alpha and `community.garden` at Bravo. Keep the local group IDs. Never infer a binding from the name.
2. Configure each feed direction explicitly. Alpha grants Bravo permission to fetch retained publications for this binding. Bravo chooses to import them. A static, one-way feed suffices for a mirror. Add the reverse grant and import to exchange replies.
3. Verify TLS identities, certificate pins and each origin's signing keys independently. Bravo may supply Alpha's signed record to Cedar if Bravo grants that feed to Cedar. Cedar must trust Alpha as a signing origin. No central service or recipient list is needed.

Peer permissions control access to a particular feed. They cannot limit onward distribution. Membership is always local. A peer gains no reader account and a member gains no peer permission.

## Reader behavior

Check the server's `mode` during discovery. Both modes use one `GROUPS` list and the ordinary commands for joining, posting and synchronization. A public server with peer support advertises `federation-3`. Consent applies even if this optional extension is absent. For a public post confirm redistribution before uploading anything, then use the core POST object.

```json
{"membershipID":"m3","subject":"School garden","body":"Who can water on Friday?","redistribute":true}
```

Show `article.originServerID` alongside the author in public articles and summaries. Map remote authors to local IDs distinct from account IDs. Preserve personal read flags locally. Never include a credential, membership, reader state or local account ID in a peer record.

## Peer exchange

Use `federation-3` as both the peer `protocol` and signed `format`. Each signed record names the signing server in `originServerID` and the verification key in `keyID`. The signing prefix is `NNTP3 federation-3` followed by one LF. Readers receive `article.originServerID` from the record's outer `originServerID`. A peer must never translate the fields of an older signed record or reuse its signature.


Provision a dedicated TCP port for mutually authenticated TLS. Pin each certificate to the configured server ID. Disable early data and resumption. Never send reader credentials. After `200 NNTP3 ready`, Bravo sends `PEER 0.3 bravo`. Alpha checks the ID against the client certificate and replies `200 {"serverID":"alpha","protocol":"federation-3"}`. Verify the response before requesting anything. Use the [core framing](../transports/line.md#frame-the-stream) with at most 4096 bytes per request object. Send one command at a time. Recheck each grant before releasing data. `QUIT` ends the session.

1. **Sign at publication.** Replace the account ID with a stable per-group author alias. Keep `reader` and `membershipID` out of the record. Sign the canonical record, including `originServerID`, `sharedGroupID`, parent digest and any file descriptors. Keep that signature across hops. The [test vector](../../conformance/testdata/federation.json) provides a key, envelope and record hash.
2. **Pull a page.** Send `PULL object` with `protocol`, `sharedGroupID`, optional `since` and optional `limit` (1–16, default 8). Check the grant before interpreting the cursor. The response echoes the protocol and shared group ID and includes `records`, `cursor` and `more`.
3. **Validate before committing.** Verify every signing server and signature against local configuration. Key the article by shared group ID and article UUID across all paths. Ignore repeats, isolate conflicting versions and hold replies until the exact parent arrives. A bad signature stops the page without advancing the cursor.
4. **Fetch referenced files.** Send `FETCH object` with `protocol`, `sharedGroupID`, article `id` and `sha256` to the same supplier. Success uses the core `200 BYTES n` framing. Check the grant and the article's signed attachment list. Verify length and digest before publishing. Never expose a general lookup by digest.
5. **Commit together.** Store records, pending replies, suppression markers, file references, reader changes and the supplier's new position atomically. A repeat cannot reset a read flag. Continue while `more` is true, then poll with backoff.

Each server controls moderation and retention. Withholding a root suppresses its descendants locally. Keep enough state to prevent replay from undoing suppression. Reset affected reader and peer cursors when removing articles. Absence from a supplier's snapshot never deletes a different server's copy.

## Withdrawal and recovery

A revoked peer gets `404 not_found`, even with a formerly valid cursor or a file digest. Recheck the grant before releasing data and discard uncommitted transfers on withdrawal. On readmission, return `409 reset` for the old position. Restart without `since`, retaining duplicate detection, local moderation and reading state.

A withdrawn grant stops new transfers on that link. Recipients can retain and redistribute existing copies. Changing a private server to public is prohibited.

The [migration plan](../security.md#migration-plan) applies hop by hop. Peers can require hybrid key agreement. The current Ed25519 article signatures and conventional certificate authentication are classical. A future signing profile needs a new signed format and explicit verification rules.
