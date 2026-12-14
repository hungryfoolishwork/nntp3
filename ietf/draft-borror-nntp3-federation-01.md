%%%
title = "NNTP 3.0 Selective Federation"
abbrev = "NNTP 3.0 Selective Federation"
ipr = "trust200902"
date = 2026-12-14T00:00:00Z
area = "Applications and Real-Time"
keyword = ["Netnews", "peering", "federation"]
tocDepth = 2
sortRefs = true

[seriesInfo]
name = "Internet-Draft"
value = "draft-borror-nntp3-federation-01"
stream = "IETF"
status = "experimental"

[[author]]
initials = "N."
surname = "Borror"
fullname = "Nathan Borror"
  [author.address]
  email = "nathan@nathanborror.com"
%%%

.# Abstract

This document specifies an optional protocol for independent news
servers to serve the same threaded discussion. Each operator controls
local accounts, moderation, and storage. A private group stays on its
original server. A separately provisioned shared group can limit delivery
to a fixed set of servers or permit public redistribution. Servers
retrieve signed articles and referenced files using mutual TLS over TCP. The experiment tests whether a conversation can survive a network
partition, alternate delivery paths, and differing moderation decisions
without sharing credentials or personal reading history.

{mainmatter}

# Introduction

Two schools want to share a garden discussion. Each serves its own
readers, including during a network outage. A third school can help
distribute a public seed catalog, but must never receive the private
discussion. The two discussions might have exactly the same name.

This is the server exchange counterpart to NNTP 3.0 wire version
0.2 [@!I-D.borror-nntp3#01], called the core below. It borrows the
idea of peering from Section 3.4.1 of [@RFC3977] and the distinction
between serving and relaying from [@RFC5537]. It makes no allocation
in the NNTP VERSION capability. It does not speak legacy NNTP.

A shared group is one distributed discussion. Its `sharedGroupID`
identifies it across servers. Each participating server binds it to
one local group. The system has no central
directory, global login, leader, or agreed total order. Delivery is
eventual, subject to connectivity, retention, grants, and local policy.
Servers can disagree about which articles to keep. This protocol
does not replicate a server's accounts or provide failover login.

## Requirements and terminology

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT",
"SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and
"OPTIONAL" in this document are to be interpreted as described in BCP 14
[@!RFC2119] [@!RFC8174] when, and only when, they appear in all capitals,
as shown here.

In the peer protocol, an origin is the server that accepts a local
author's publication. Its ID is independent of its network address.
A supplier is the server answering a pull. A receiver initiates that
pull. A relay supplies a record signed by another origin. A grant is
one operator's local decision to allow a specific peer to fetch a
specific shared group. A receiver separately decides which suppliers
to contact and which origins to trust.

# Distribution and provisioning {#policy}

## Three distribution policies

Ordinary groups have policy `local`. A server **MUST NOT** distribute
their existence, articles, attachments, or activity to peers. Creating
a group through the core always produces a private group, even on a
server with active peer connections. Installing this extension cannot
change that decision.

An owner and operator explicitly establish a new shared group with one
of the following immutable policies. Both require a fresh local group,
fresh memberships, and an initially empty history. There is no
operation for exporting a private group's existing contents.

* `restricted` permits direct delivery from the signing origin
  to a member of a fixed server roster. Every delivery also requires
  an active grant. A receiver **MUST NOT** relay an imported record or
  its files, even to another listed server. For full exchange, every
  pair needs a path in both directions.
* `public` permits onward distribution, including through relays.
  Peers still authenticate and obtain grants. A grant to fetch does
  not authorize local posting or admission. Anonymous reader access remains
  optional.

Participation is optional per server and per shared group. An operator
can refuse or remove a grant at any time. No grant follows from a name,
a valid certificate, local group ownership, or a grant in the reverse
direction. No protocol operation converts an existing group from
one policy to another.

## Identifiers and configuration

Generate a random version 4 UUID [@!RFC9562] for the shared group once,
using lowercase canonical text. Distribute it through an authenticated
operator channel. A server binds this ID to one local group ID and one
policy. Local group IDs and names can differ across servers. Never
infer a binding by comparing group names or their dotted prefixes.

Use the persistent core server ID for each server. The `audience` is
an empty array for `public`. For `restricted` it is a sorted
array of 2 to 64 distinct server IDs in ascending ASCII byte order,
including the origin and every intended server. Every participant
pins the same array. A new roster or policy requires a new shared group.
A revoked server remaining in the array has no right to fetch. Each
origin must independently withdraw any grant to it. On uncertainty
about a restricted roster, suspend delivery.

Configure the following locally on each side before opening a feed.

1. Pin the shared group ID, distribution, audience, local group binding,
   and local owner. Reject conflicting bindings.
2. For each peer, bind its server ID to TLS credentials, allowed
   directions, and an independent grant generation per direction.
   Configure the supplier's peer hostname or IP address and port at
   the receiver. Grant changes invalidate affected cursors and queued
   transfers. Regranting requires a fresh decision about history.
3. For each permitted origin, bind its ID and signing key IDs to
   verified public keys and allowed shared groups. This applies even
   when a different peer supplies its records. Key distribution and
   enrollment are administrative operations in this experiment.

For a restricted group a server **MUST NOT** accept a grant or grant
access outside the pinned audience. The supplier and receiver must
both belong to that audience. An ordinary private group has no
shared group ID or peer binding.

A new grant permits access to all retained, exportable history for that
shared group. Make this consequence explicit to the operator. The first
version has no partial history grant.

# Reader integration {#reader}

An implementation offering shared groups advertises `federation-2`
in the selected version's `extensions` array. Discovery remains anonymous
and contains no group, peer, or roster data. Without this advertisement
a client **MUST NOT** attempt the shared operations. Peer endpoints are
provisioned separately. A reader advertisement never opens a feed.

Shared memberships form a separate collection. Core-only readers keep
their existing private groups. They cannot discover a shared group
through the ordinary group list, publish into it by guessing its ID,
or redeem a shared invitation through the core join operation. Conversely,
the shared collection excludes ordinary private groups. Reject a
wrong-collection resource with 404 and a wrong-collection invitation
with 400 `invalid_invite` without consuming it.

## Opting in

Use the core account and session on the reader connection. Prefix
GROUPS, JOIN, MEMBERS, INVITE, REMOVE, SYNC, ARTICLE, POST, READ,
UPLOAD and DOWNLOAD with `SHARED` and one space to address the
shared collection. Preserve arguments, framing, authentication and
errors, including the two JOIN forms. For example, `SHARED GROUPS`
lists only shared memberships. Require the corresponding additional
extension for files or waiting. Scope all local state and queued
operations to the collection as well as the core identifiers.

The shared group list is complete and independent. Each entry extends
the core group view with `sharedGroupID`, `distribution`, and `audience`
as defined in (#policy). For example, one school's response is

~~~json
{
  "groups": [{
    "id": "g7", "name": "school.garden",
    "membershipID": "m3", "role": "writer",
    "sharedGroupID": "3e5b6eb5-9259-45a4-a9cf-632df21f5031",
    "distribution": "restricted",
    "audience": ["alpha", "bravo"]
  }]
}
~~~

Provisioning replaces creation in this collection. There is no
SHARED CREATE command. Owners administer
local memberships as in the core. A shared invitation response
includes the same three additional fields. Convey these with the
secret to the recipient. For a shared join, add the three fields
to the corresponding core join request. Check for a valid session
when supplied, then require the three values to match the invitation.
Missing or mismatched values yield 400 `invalid_invite` without
consuming the secret. Include these three fields in the activated `group` returned on success. A
membership authorizes access at one server only. No roster entry
confers membership on its users.

## Posting and reading

Before publication, show the author the selected account, group,
distribution and, for a restricted group, every recipient server.
Explain that operators can keep copies. Require deliberate opt-in.
`SHARED POST` commands in this collection add the same three fields to the
core submission, which includes `membershipID`. Missing fields yield 400 `invalid_request`. A
distribution mismatch yields 409 `conflict`. A stale membership
yields 409 `membership_changed` as in the core. Recheck these values, the local role,
and the membership before releasing any queued write. If discovery
loses the extension or a local binding changes, suspend the shared
view and pending operations until the binding is verified. A draft
composed for a private group **MUST NOT** silently move into a shared group.

Apply core publication, reply, and retry rules locally. Reserve the ID,
sign and durably store the record, install the article, and schedule
its availability to eligible peers atomically before returning 201.
A retry by the same local account with identical content returns 200
without signing again. A collision with a remote article yields 409.
A successful local write does not assert remote delivery.

On retrieval and in sync, set `article.originServerID` to the signing
server ID from the record. Display it alongside the author. Use a stable
local account-shaped
ID for each remote (shared group ID, signing server ID, author ID)
tuple, disjoint from
local accounts and other tuples. Preserve the originating name as
untrusted text. Never grant a remote author a session or a local role.
The origin's own readers see the core local author ID. This local ID
never appears in the signed record.

Use core synchronization within the shared collection. A long poll
uses `wait` on sync and returns the ordinary page. Refresh the
shared group list separately when reconciling memberships. A new
import is unread for each local membership. Repeated delivery **MUST NOT**
generate a second change, reset a flag, or generate a second alert.
Honor `sync-wait-1` and `attachments-2` only when separately negotiated.
A reader without attachment support still gets the text. Group lists,
read flags, device state, sessions, invitations, local account IDs,
moderation decisions, and reader cursors never enter a peer feed.

On loss of local access, retire the view and its cached data using
the core rules. Loss of a peer link alone does not revoke a local
membership. A reader can still use the articles the operator retains.

# Signed publications {#signed}

## Record format

A record consists of exactly the following fields. The example shows
a public root article before signing.

~~~json
{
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
}
~~~

`format` and `alg` have the literal values shown. `originServerID` is the
signing server ID. `keyID` is an immutable key identifier scoped to
that origin, using core server ID syntax. Never reassign a key ID.
The three distribution fields bind the record to the shared group.

`article` contains the immutable core article fields,
with the same constraints and types, plus an optional `attachments`
array as defined in (#files). Omit the entire `reader` object, the
local `membershipID` and the reader-facing copy of `originServerID`.
The outer record identifies the signing server. The origin chooses a stable, random
group-specific author ID using core account ID syntax. Keep the
mapping to the authenticated account private. Its display name is
visible to participants. Do not include an email address or other
account data automatically.

The publication key is (shared group ID, article ID). For a root, `parentID`
and `parentHash` are null and `threadID` equals `id`. For a reply,
`parentID` is the immediate parent's UUID and `parentHash` is the
lowercase hexadecimal SHA-256 digest [@!RFC6234] of that parent's
canonical record, excluding the signature and signing prefix. The
parent belongs to the same shared group. Inherit its `subject` and
`threadID`. These checks prevent a conflicting copy of a parent from
silently acquiring another article's replies.

## Signing and verification

Use UTF-8 JSON [@!RFC8259]. Reject duplicate property names before
decoding, invalid Unicode, unrecognized fields, and values outside
the prescribed types and limits. Use only unsigned decimal integers
without a fraction or exponent for sizes and limits. There are no
floating point fields. Do not normalize strings.

1. Serialize the record using the JSON Canonicalization Scheme
   [@!RFC8785]. Its canonical form **MUST** fit in 524288 octets.
2. Prefix those octets with the ASCII string `NNTP3 federation-2`
   followed by a single line feed (hexadecimal 0A). There is no
   trailing line feed after the canonical record.
3. Sign that byte sequence using pure Ed25519 [@!RFC8032]. Encode
   the 64-octet signature as unpadded base64url [@!RFC4648].
4. Transmit an envelope with exactly two fields, `record` containing
   the JSON object and `signature` containing the encoded string.

Verify using the configured 32-octet public key for the exact
(`sharedGroupID`, `originServerID`, `keyID`, `alg`) tuple. Reject noncanonical base64url,
unrecognized algorithms, unknown or revoked keys, and invalid
signatures. Recompute the signed bytes from the received record.
Relays **MUST** preserve all signed fields and the original signature.
A relay's TLS credentials cannot vouch for an unknown origin.
The signature attests to what a server accepted. Individual human
authorship still depends on that server's account controls.

# Peer protocol {#peer}

## Transport and identity

Use a dedicated peer TCP listener, separate from reader endpoints.
Apply the core TLS policy. Support TLS 1.3 [@!RFC9846].
Require TLS 1.3 or later, mutual certificate authentication in the
initial handshake, and
verification of the server's service identity [@!RFC9525]. Disable early data
and session resumption for these peer connections. The supplier
requires a valid client certificate. Both parties validate the
certificate chain against configured trust anchors and match the
SHA-256 fingerprint of the leaf certificate's DER encoding to the
configured peer ID. A fingerprint maps to exactly one peer at a time.

Never derive destinations from names, signed
records, or remote file metadata. Never send a reader token, cookie,
or invitation to a peer endpoint. Reject reader credentials at those
endpoints. Recheck peer identity, direction, distribution, and grant
generation on every request and before releasing data. Close pooled
connections after relevant trust changes.

## Peer session

Use core command and response framing, with the following changes.
After mutual TLS the supplier sends `200 NNTP3 ready`. The receiver
sends `PEER 0.2 serverID`, substituting its own provisioned server ID.
The supplier **MUST** match this to the certificate identity before
replying. On success return 200 with the supplier's `serverID` and
`protocol` equal to `federation-2`. The receiver **MUST** check both
values against its configuration before sending further commands.

~~~
S: 200 NNTP3 ready
C: PEER 0.2 bravo
S: 200 {"serverID":"alpha","protocol":"federation-2"}
~~~

Here S labels the supplier and C the receiver. A mismatched peer
identity yields 404 and closes the connection. Use QUIT as in the
core. HELLO, AUTH and other reader commands are invalid here. A
wrong version, repeated PEER, invalid command sequence or malformed
framing yields 400 and closes the connection. Peer commands are
invalid on reader connections.

After PEER, send `PULL object` or `FETCH object` one at a time.
Use the JSON rules in (#signed). Fields are required unless
explicitly optional. Bound the request object to 4096 octets and
response lines to 16777216 octets including status and space,
excluding the terminator. Enforce limits while reading. On overflow
return 413 where possible and close. Send compact JSON on one
line. The examples below show objects expanded for readability.

## Incremental pull {#pull}

The receiver sends `PULL object`. The following request
starts a scan for the public group from (#signed).

~~~json
{
  "protocol": "federation-2",
  "sharedGroupID": "3e5b6eb5-9259-45a4-a9cf-632df21f5032",
  "limit": 4
}
~~~

`protocol` and `sharedGroupID` are required. `limit` is optional, ranges
from 1 through 16, and defaults to 8. Optional `since` carries the
opaque cursor saved with the previous page. Cursors use the core
cursor alphabet and length. They are separate from reader cursors.

The supplier filters the feed by shared group, peer grant, distribution,
origin authorization, retention, and local moderation. For restricted
groups, a supplier exports only its own publications. A public
supplier can relay accepted records. An empty successful response
has status 200 and this shape.

~~~json
{
  "protocol": "federation-2",
  "sharedGroupID": "3e5b6eb5-9259-45a4-a9cf-632df21f5032",
  "records": [],
  "cursor": "C1",
  "more": false
}
~~~

All five fields are required. Echo `protocol` and `sharedGroupID`.
`records` is an array of zero through `limit` signed envelopes.
Never include placeholders for withheld entries. `cursor` covers
precisely the delivered prefix. `more` is true if another entry
was available at the cutoff. A page with `more` true cannot be
empty. A nonempty page must advance the position.
A quiet incremental response returns `since` unchanged.

Without `since`, fix a snapshot of eligible history. Deliver each
publication once in local admission order, parents before children
when both are exportable. Finish the snapshot before sending newer
entries. Append newly eligible records to the feed even if their
publication times are old. A change during a scan must appear on
that scan or a subsequent page. No global clock or sequence number
is exposed.

Bind a position to both server IDs, the shared group, outgoing direction,
and grant generation. A repeat with the same limit **MUST** reproduce
the same prefix, possibly extended with new entries, or return a
reset. Invalidate a position before replay would reveal withheld
data. Activity outside this feed **MUST NOT** advance a quiet cursor.
For each supplier, allow one outstanding pull per shared group. Poll
with backoff when idle. Continue immediately while `more` is true.

## Receiving a page

1. Verify the local grant is still current, the echoed parameters,
   response structure, and cursor progress. Reject the whole page
   on malformed framing or an invalid signature. Stop that feed
   for diagnosis without moving the saved position. Do not continuously
   retry an unverifiable page.
2. For every envelope check the shared group binding, origin authority,
   signature, and article constraints. Require the immediate supplier
   to be the signing origin for restricted distribution. A missing trust
   binding pauses processing until the operator intervenes.
3. Look up the publication key across all suppliers for this shared group.
   An identical record is a no-op. A different canonical digest for
   the same key is a conflict. Keep the first accepted record, isolate
   the conflict, and alert the operator. Never overwrite or relay a
   conflicting record.
4. Apply local moderation. For a withheld publication remember its
   key and digest without publishing or relaying it. Suppress its
   descendants. A receiver **MAY** decline an origin or an entire thread.
5. Validate each parent and fetch any required files. A reply missing
   its parent can arrive through a different path. Hold it durably,
   invisible to readers and peers, until the exact parent arrives.
   Release children in dependency order. Reject cycles, self-replies,
   a parent hash mismatch, and a different subject or thread. Bound
   pending storage and age. On expiry keep a suppression marker.
   Invalid parent relationships also require suppression.
6. Recheck grants before committing. Make the accepted articles,
   pending records, suppression markers, file references, local
   changes, and new cursor durable together. Concurrent imports **MUST**
   serialize on the publication key. A crash or transient file failure
   leaves the old position safe to replay. Discard an uncommitted page
   if the grant has changed.

Each publication can enter a supplier's feed at most once per grant
generation. This rule and durable deduplication terminate cycles even
when the origin ultimately receives its own article back. Pending
articles have no effect on a reader cursor until admitted.

## Files {#files}

An attachment travels only with an article authorized for distribution.
The signed ordered descriptors use the core `attachments-2` constraints,
including at most eight files of at most 16777216 octets each.
Do not forward upload grants. Pending uploads never enter a feed.

A receiver sends `FETCH object` with the following four fields
to the same supplier that delivered the envelope. This negative
example uses the text-only article in (#signed) and the digest of
the three octets `abc`. The response is 404 even if the supplier
holds those bytes for another article.

~~~json
{
  "protocol": "federation-2",
  "sharedGroupID": "3e5b6eb5-9259-45a4-a9cf-632df21f5032",
  "id": "257a28cc-d803-4d9a-bf13-8b25a65e4f83",
  "sha256":
  "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
}
~~~

Authorize the exact (peer, shared group ID, article ID, digest) against the
current exportable record. Otherwise return 404, even when identical
bytes exist elsewhere. On success send `200 BYTES n` and the original bytes using the
core DOWNLOAD framing, count limits and verification rules.
If the supplier's copy fails verification, return 503. Verify length
and SHA-256 before making an article visible or relaying it. Never
rewrite or drop the
signed descriptor list. A receiver unable to retain an attachment
can suppress the whole article under local policy.

On 404 during a transfer, recheck the feed grant. If access was
withdrawn, stop. Otherwise restart the scan to reconcile changed
eligibility. If the same record still lacks a promised file, pause
and report it. No request to another origin is implied.

## Errors, recovery, and withdrawal

A failed TLS handshake yields no greeting. Application errors
carry exactly one `error` string. Use the following pairs.

| Status | Value | Receiver action |
|---|---|---|
| 400 | invalid_request | Correct the request |
| 404 | not_found | Stop use of the unavailable resource |
| 409 | reset | Start a fresh scan without since |
| 413 | too_large | Reduce the request |
| 429 | rate_limited | Back off |
| 503 | unavailable | Retry from committed state |

Check the grant before inspecting the cursor or disclosing any
group-specific detail. Return the same 404 for a missing, local,
ungranted, or revoked shared group. An unauthorized peer cannot learn
whether its old cursor remains valid. A malformed cursor yields 400.
An authorized peer with a well-formed but unknown, expired, or
misbound cursor gets 409 `reset`. Back off with
jitter on transport and temporary failures.

A reset discards the affected feed position. Keep accepted records,
deduplication state, suppression markers, and local read flags.
A scan describes what one supplier can currently distribute.
Absence from it cannot erase an article received through another path.

Revocation stops new transfers under that grant, including pending
file responses. Invalidate cursors and abandon queued exports. A
separate receiver-side withdrawal cancels in-flight imports and
discards uncommitted bytes. No server can recall previous downloads.
When a participant in a restricted group is removed, each remaining operator must
withdraw its own grants. No server can promise global revocation.

# Local moderation and retention

Servers decide independently which origins, authors, articles, and
threads to serve. Suppressing a previously visible article removes
it and its descendants from local views and onward feeds. Invalidate
reader positions that could retain those entries and affected peer
positions. Advance affected grant generations when narrowing access.
Do not send moderation votes, moderator identities, deletion requests,
or bans as peer records.

For a reader reset after local removals, discard the obsolete view,
including cached bodies and files. Rebuild from the local group
snapshot. A queued reply to a removed article must fail as a reply
to an unavailable parent.

Keep a minimal publication key and digest for every admitted or
suppressed record for the lifetime of the shared group binding, even
after dropping content. A restore must recover those markers or
suspend ingestion until reconciliation. A relay must stop offering a
record before releasing any required file. An origin's retention
decision cannot erase another operator's copy. Replies to a missing
ancestor might never become visible on a short-retention server.

# Security Considerations

A valid peer connection proves only the immediate hop. Require separate
authority to sign, serve, and receive each shared group. Distribution
and audience are signed to prevent a relay from widening restricted
delivery or changing a record to public. These measures cannot prevent
a malicious authorized participant from copying plaintext outside
the protocol. Authenticate peer and key configuration changes through
a separate channel. Never trust a new key just because it arrived
over a feed.

Use independent keys for article signing and TLS. To rotate an origin
key, provision a fresh key ID and public key at receivers before use.
Preserve historical verification keys while old records remain eligible.
Never re-sign history as part of routine rotation. After compromise
suspend imports and onward delivery under the affected key, quarantine
affected material, and review it out of band. A self-reported publication
time does not prove that a signature predates compromise.

An origin could equivocate by signing conflicting articles. A receiver
detecting a collision preserves evidence locally. Different first
arrivals can leave servers with different histories. This experiment
does not resolve equivocation by voting. Limit pending chains, file
storage, page processing time, incoming connections, and retry rates.
Treat all text and files as untrusted. Check resource limits before
allocating memory and verify grants before expensive work.

## Post-quantum migration

Operators can independently require hybrid TLS key agreement. When
selected, apply the core policy for X25519MLKEM768 [@!RFC10024] to
both peer endpoints before the greeting. Require fresh key
agreement and fail closed, including on every file transfer. A relay
can attest only to its own connections.

Ed25519 signatures and conventional certificate authentication remain
classical. Hybrid key agreement alone gives no post-quantum guarantee
for stored articles, signatures, backups, or subsequent hops. This
version accepts only the specified signature algorithm. A future
profile can define a new signed format and explicit verification
requirements for post-quantum or combined signatures. Keep the
shared group and article IDs stable through migration. Never reinterpret
a failed signature under a different algorithm or silently reduce
a configured verification policy.

# Privacy Considerations

All authorized servers can read and retain shared content. Explain
to members that public redistribution may be indefinite and restricted
distribution includes the named operators. The restricted roster exposes
participating server IDs to each member. A private group should remain
local when that disclosure would be unacceptable.

Origin names, timestamps, repeated display names, attachment hashes,
and traffic patterns can link activity across shared groups even with
separate author IDs. Keep feed bodies, credentials, identities,
file hashes, and cursor values out of ordinary logs. Do not embed
remote resources or follow supplied URLs. No reader needs to contact
a peer to read a locally retained article. A supplier can observe
which peer requests a file. Fetching files before admission avoids
a direct signal when a reader opens an attachment.

# IANA Considerations

This document requests no IANA actions.

# Experiment and evaluation

Test three independent installations with a public cycle and a
separate two-server restricted roster. Each should also host a private
group with the same name. Record the local group bindings, software
revisions, and test outcomes using synthetic data.

1. Partition the public network. Accept a local post and reply,
   reconnect, and replay a page over a second path. Each receiver
   should see one copy and one local creation per accepted article.
2. Deliver a reply before its parent through different suppliers.
   Verify that readers see the correct thread only after validation.
3. Try a modified record, an untrusted origin, a conflicting ID,
   and a corrupt file. No invalid article should become visible.
4. Withdraw a restricted grant during transfer. Verify that the third
   server receives no restricted history and that reader state remains
   local. Try to retrieve a file by a known digest after withdrawal.
5. Suppress a root locally, reset a feed, and replay the history.
   Suppression should survive without causing another server to
   delete its own copies.

Measure recovery time, duplicate transfers, and the storage required
for deduplication. Review the cost of direct peering for restricted groups and the
operational burden of key and roster changes before extending this
experiment. Multi-hop forwarding for restricted groups, automatic enrollment, and
global removal are outside this version.

{backmatter}

# Signing test vector

For the public root in (#signed), the verification key and signature
below use unpadded base64url. Concatenate the two signature lines
without whitespace. The digest is the value a direct reply puts in
`parentHash`. These values are for testing only.

~~~
Public key
Ueom_V96GIusGh7bsM9BPc-0LM_qENFyPNm24FK0G28

SHA-256 of canonical record
6ec09301aebf918c80add8ab7cf33f8cc83b2103e032e7a6f3290593dfb63927

Signature
eTJ2QqWdHoVJRNCs8baS3W3UqlvC-cnCPvN1lvdrl3P
5U0GAZUcbescLqSFd7ImCiUvf6Wj9AFq1qEBgkP2uAA
~~~

# Example of two paths

Alpha and Bravo share a restricted group. Cedar joins them in a
separate public group. Arrows below show article delivery.
PULL and FETCH commands travel in the reverse direction.

~~~
Private       Alpha <------> Bravo       Cedar has no grant

Public        Alpha -------> Bravo
                |              |
                +----------> Cedar
~~~

Alpha publishes the public article from (#signed). Bravo retrieves
it. Cedar pulls first from Bravo and then from Alpha. In both pages
the signature belongs to Alpha. Cedar commits one reader-visible
creation and advances two distinct peer cursors. If a faulty Bravo sends
a restricted
record in a public page, Cedar rejects the entire page without
advancing Bravo's cursor.

If Cedar instead asks Bravo for the restricted group, Bravo returns
404 with the following body, regardless of the supplied cursor.

~~~json
{"error":"not_found"}
~~~
