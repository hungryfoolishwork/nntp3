%%%
title = "NNTP 3.0: Private Threaded Discussion over HTTPS"
abbrev = "NNTP 3.0"
ipr = "trust200902"
date = 2026-12-14T00:00:00Z
area = "Applications and Real-Time"
keyword = ["Netnews", "private groups", "synchronization"]
tocDepth = 2
sortRefs = true

[seriesInfo]
name = "Internet-Draft"
value = "draft-borror-nntp3-01"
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

This document describes a client-server protocol for private, threaded
discussions on an independently operated server. An operator can admit
readers to individual groups without a public directory or an external
identity provider. Readers can switch applications, synchronize several
devices, and read downloaded articles offline. The protocol uses HTTP
over TLS and JSON. Optional extensions support file attachments and
waiting for changes. The experiment tests whether independently developed
clients and servers agree on access revocation, safe retries, and private
reading state. The project name, NNTP 3.0, reflects the influence of the
Network News Transfer Protocol.

{mainmatter}

# Introduction

Consider a community garden that runs a discussion server on its local
network. A member posts a question from a laptop, loses the connection
before seeing the response, and retries. Another member reads the
question on a phone while a tablet is offline. When the tablet reconnects,
there should be one question, already marked read for that member. The
author should learn nothing about the other member's reading activity.
The operator should be able to withdraw access even while a reader is
waiting for a reply.

This document specifies the exchanges needed for that example. Each
installation can operate in isolation. The core covers group access,
immutable articles, replies, and synchronization. A deployment can
choose its storage, local account administration, and user interface.
There is no cross-server article transfer, public signup requirement,
global account namespace, or article editing operation.

## Relationship to NNTP

The project takes groups, articles, and threaded replies from Netnews.
Section 3.3.2 of [@RFC3977] governs assignment of version numbers in
the Network News Transfer Protocol (NNTP) VERSION capability. This
document neither assigns such a version nor updates or obsoletes
[@RFC3977]. A participant does not advertise VERSION 3 or negotiate
this protocol through an NNTP connection. A gateway would need a
separate specification.

The project name is NNTP 3.0. The discovery string for the protocol
described here is `0.2`. The Internet-Draft revision is a separate
editorial identifier.

## Requirements and scope

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT",
"SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and
"OPTIONAL" in this document are to be interpreted as described in BCP 14
[@!RFC2119] [@!RFC8174] when, and only when, they appear in all capitals,
as shown here.

A server **MUST** implement all core operations. A client **MAY** implement a
subset, such as reading without group administration. It **MUST** follow
all requirements for the operations it uses, including access checks,
error handling, and cache isolation. An extension cannot be required for
a core operation. Unless explicitly marked optional, every field shown
in a message definition is required. Example identifiers and secrets
are illustrative and unsuitable for deployment.

# Data model

A server is one administrative domain. Its server ID survives a change
of hostname, certificate, or key. An independently operated copy **MUST**
receive a new server ID. One account identifies a person or agent on a
server. Each device can use a separate revocable session for that
account. A group is a private collection of articles. An active
membership connects one account to one group, with one role. An invitation is a
single-use secret for claiming a pending membership.

Server, account, group, and membership IDs are case-sensitive strings
of 1 to 64 ASCII letters, digits, hyphens, or underscores. The server
**MUST** generate collision-resistant random IDs, preserve them across
restores, and never reassign them. Knowing an ID confers no authority.
Names are display labels and may repeat. An account object contains
`id` and `name`, for example `{"id":"u2","name":"Ada"}`. The account
ID establishes authorship within the server.

An article is immutable text in one group. A thread consists of one
root article and all its descendants. The root article's ID identifies
the thread. The object's own identifier is `id`. Compound identifiers
use the uppercase suffix `ID`, as in `threadID`. Each member has a separate read flag for each article.
A summary consists of the article metadata and the requesting member's
read flag. A cursor identifies a position in that membership's stream
of summaries. It cannot authenticate a request.

A client **MUST** partition stored private state by server ID and account
ID, and group data by group ID and membership ID within that partition.
Credentials are also bound to the enrolled discovery URL and selected
HTTPS base path. In particular,
a new membership in a familiar group starts with a new local view.

# Transport and discovery

## Provisioning and resource locations {#locations}

An operator supplies a trusted HTTPS discovery URL and trust
configuration. An example deployment uses these two locations.

```
Discovery    https://board.example/nntp3/discovery
API base     https://board.example/nntp3/0.2
```

The discovery URL and advertised base path **MUST** use paths composed
of one or more slash-prefixed segments. Each segment matches
`[A-Za-z0-9_-][A-Za-z0-9._-]*` in its entirety. No user information,
authority within a path, escapes, empty segments, query, or fragment
are allowed. This permits deployment below an operator-selected path
following [@RFC8820] and Section 4.4 of [@RFC9205]. No well-known
URI [@RFC8615] is assumed.

Use the discovery origin. Append each operation suffix directly to
the selected base path. In this example `GET /me` addresses
`https://board.example/nntp3/0.2/me`. Replace `{g}`, `{m}`, `{id}`,
and `{sha256}` with a group ID, membership ID, article ID, and file
digest respectively. Paths are case sensitive. Do not append a
slash or query string. When supporting the older 0.1 deployment,
serve its incompatible discovery document on a separate path.

## Connecting {#connecting}

Use HTTPS [@!RFC9110]. Endpoints **MUST** support HTTP/1.1 [@!RFC9112]
and TLS 1.3 [@!RFC9846]. They **MAY** negotiate later versions. Every
connection, including discovery, **MUST** use TLS 1.3 or later, consistent
with [@RFC9852]. Verify the server certificate and service identity
[@!RFC9525] using the configured trust anchors. A private operator can
provide a private trust anchor. Complete the handshake before sending
any request. Endpoints **MUST** disable TLS early data for all operations.

A client **MUST NOT** follow redirects, forward credentials to a different
origin, or fall back to cleartext or traditional NNTP. A connection
cannot supply authorization for a later request. A client enforcing
hybrid key agreement applies the policy in (#hybrid) before discovery.

## Discovering capabilities

Send a GET to the discovery URL without credentials. A successful
response has status 200 and exactly the following public fields.

```json
{
  "serverID": "s1",
  "versions": {
    "0.2": {
      "basePath": "/nntp3/0.2",
      "extensions": ["attachments-2", "sync-wait-1"]
    }
  }
}
```

The `serverID` identifies the installation. The `versions` object
maps exact version strings to capabilities. A client **MUST** require
an entry for `0.2` with a valid `basePath` and an `extensions` array
of distinct strings. Ignore other versions. A core-only server
supplies an empty array. Use only extensions advertised for the
selected version and explicitly requested by the client. Ignore
unknown names. Discovery **MUST NOT** disclose names, membership
counts, or activity, or override local security policy.

Repeat discovery on reconnect. Stop on missing or malformed required
data. A changed discovery URL, selected base path, or server ID
requires explicit enrollment before any invitation, token, cursor,
or queued write is sent. A matching ID alone cannot authorize a move.

## Message format

Except for discovery and new-account redemption, send
`Authorization: Bearer TOKEN` on every request. Use the Bearer
credentials syntax in Section 2.1 of [@!RFC6750]. The server issues
the tokens. This protocol does not define an OAuth grant flow.
Do not use cookies, URLs, or cursors for authentication.

Request and response bodies are UTF-8 JSON objects [@!RFC8259] with
`Content-Type: application/json`, except for the binary transfers
in (#attachments). GET and DELETE carry no request body. A 204
response carries no content. All responses, including errors, **MUST**
include `Cache-Control: no-store` [@!RFC9111]. Readers manage offline
copies explicitly in private application storage.

Field names are case sensitive. Reject duplicate keys, invalid Unicode,
incorrect types, and unknown request fields. Clients ignore unknown
response fields. If a required field is absent or malformed, the client
**MUST** stop processing the response without advancing its cursor.

Count text limits in UTF-8 octets after JSON decoding. Preserve the
decoded strings exactly. The maximum JSON request size is 524288 octets
on the wire. Implementations **MUST** handle a maximum-sized article in
compact JSON. Represent timestamps in UTC with whole seconds and a
trailing Z, for example `2026-12-13T18:00:00Z` [@!RFC3339]. Expiry
occurs when the server clock reaches the indicated instant.
Cursors determine synchronization order independently of timestamps.

## Failures

An application error has a status code and an `error` string, for
example `{"error":"not_found"}`. The following pairs apply to the
operations defined here.

| HTTP | Error | Meaning |
|---|---|---|
| 400 | invalid_request | Invalid syntax, value, or field |
| 400 | invalid_invite | Unusable invitation |
| 401 | unauthorized | Missing or unusable session |
| 403 | forbidden | Insufficient role on a visible resource |
| 404 | not_found | Missing or inaccessible resource |
| 409 | conflict | Conflicting write or membership |
| 409 | membership_changed | Write targets another membership |
| 409 | reset | Invalid synchronization position |
| 409 | upload_required | Missing upload grant or size mismatch |
| 413 | too_large | Request or field exceeds its byte limit |
| 415 | unsupported_media_type | Wrong request media type |
| 429 | rate_limited | Too many requests [@!RFC6585] |
| 503 | unavailable | Temporary server failure |

Include `WWW-Authenticate: Bearer` on 401. For a well-formed route,
check authentication before disclosing any resource information.
Check membership before inspecting group-specific inputs or cursors
and role before looking up protected objects. Use identical 404 bodies
for absent and invisible objects. A rejected 4xx operation **MUST** leave
accounts, memberships, articles, and reading state unchanged.

After transport failure or a 5xx response, a write may already have
committed. Use (#retry) for publication and reconcile current state
before repeating other writes. Honor Retry-After when present and back
off after repeated temporary failures. A failed group listing provides
no evidence about membership.

# Accounts and group access

## Sessions

The operator provisions the first account, permission to create groups,
and an initial session locally. The operator **MUST** be able to issue
another session for an account, revoke any session, and disable an
account. Sessions expire at a server-selected time. Disabling an
account invalidates all its sessions. Re-enabling it cannot revive
them. Authenticate every request, including on a reused connection.

`GET /me` returns 200 with the authenticated account and a boolean
indicating permission to create groups.

```json
{"account":{"id":"u1","name":"Nathan"},"canCreateGroups":true}
```

Verify the expected account ID before using stored data. To sign out,
send `DELETE /session`. The server invalidates that session and returns
204. Other devices retain their sessions. The operator supplies
replacement credentials through a trusted channel.

## Group creation and listing

`POST /groups` takes `{"name":"local.garden"}`. Require
`canCreateGroups` or return 403. Names contain 1 to 128 ASCII octets.
Each dot-separated component begins with a lowercase ASCII letter
followed by zero or more lowercase ASCII letters, digits, or hyphens.
Duplicate names are allowed, preventing a naming conflict from revealing
a private group. A dot implies no relationship between permissions.

Create the group and the creator's owner membership atomically.
Return 201 with the group's ID, name, membership ID, and role.

```json
{"id":"g7","name":"local.garden","membershipID":"m1","role":"owner"}
```

`GET /groups` returns 200 with a `groups` array containing one such
object for each of the caller's active memberships, in any order.
Return the entire list, including `{"groups":[]}` when appropriate.
Exclude all information about other groups.

The roles confer progressively more rights.

1. A `reader` can read the retained history and set personal read flags.
2. A `writer` can also publish articles and replies.
3. The `owner` can also issue invitations and list and remove members.

A group has exactly one owner. There is no transfer operation. A
membership grants access to the whole retained history, including
articles published before admission. Group creation rights by
themselves confer no access to other groups.

## Invitations and redemption

Only the owner can send `POST /groups/{g}/memberships`. The body
contains exactly one field, `role`, with value `reader` or `writer`.
Create a pending membership and return 201.

```json
{
  "id": "m2", "role": "writer",
  "invite": "INVITE", "expires": "2026-12-14T18:00:00Z"
}
```

Return the secret only in this response. The owner privately conveys
the secret and trusted discovery URL to the recipient. The server
**MUST** impose a finite lifetime and limit attempts to redeem the secret.
Possession suffices to claim the invitation.

After discovery, the recipient sends `POST /join` to the issuing
server. There are two forms.

* For a new account, omit Authorization and send
  `{"invite":"INVITE","name":"Ada"}`. The display name occupies 1 to
  128 UTF-8 octets, contains a non-whitespace character, and excludes
  ASCII controls and DEL. Create an account without group creation
  rights. Return 201 with the account, activated group view, token, and expiry.
* For an existing account, authenticate and send `{"invite":"INVITE"}`.
  Return 200 with `account` and `group` only. Keep the session. Invalid supplied credentials **MUST** yield 401 even when
  the invitation is valid.

Both forms return `group` as the single activated entry in the
caller's group list. Its `membershipID` is the pending membership's
ID. An example 201 response follows.

```json
{
  "account": {"id":"u2","name":"Ada"},
  "group": {"id":"g7","name":"local.garden",
            "membershipID":"m2","role":"writer"},
  "token": "ADA", "expires": "2027-01-12T18:00:00Z"
}
```

The server **MUST** validate the secret and expiry, create any necessary
account and session, activate the membership, and consume the invitation
atomically. Only one concurrent redemption can succeed. Return 400
`invalid_invite` for an unknown, expired, withdrawn, or consumed
invitation. A current member redeeming another valid invitation to the
same group gets 409 `conflict`. Leave that invitation pending. If the
outcome is uncertain, seek operator assistance before creating another
account.

## Inspection and revocation {#revocation}

Only the owner can use `GET /groups/{g}/memberships`. Return 200 with
a `memberships` array containing the owner, other active memberships,
and all unexpired pending invitations. Pending entries have a null
account. On activation, keep the ID, supply the account, and set
`expires` to null. Session expiry has no effect on membership.

```json
{
  "memberships": [
    {"id":"m1","role":"owner","expires":null,
     "account":{"id":"u1","name":"Nathan"}},
    {"id":"m2","role":"writer","expires":"2026-12-14T18:00:00Z",
     "account":null}
  ]
}
```

The owner sends `DELETE /groups/{g}/memberships/{m}` to withdraw a
pending invitation or an active membership. Return 204 on removal,
409 `conflict` for the owner, and 404 for an absent, expired, or
unrelated membership.

Revocation **MUST** take effect across all sessions before the server
acknowledges success. Order competing writes and revocation atomically.
A write **MUST NOT** commit using a removed grant. Recheck authorization
when preparing each response, including retries, subsequent pages,
and responses to outstanding waits. Omit the group from subsequent
listings by that account and return 404 for operations on it even
when the request includes a previously valid ID or cursor.

The account, its other memberships, and its published articles survive.
A new grant has a fresh membership ID and fresh reading state. The
server cannot recall a response already sent or a copy already saved.

## Binding writes to memberships {#binding}

When publishing, setting a read flag, or staging an upload, a client
**MUST** send the membership ID saved with the intended destination.
Use `membershipID` in JSON or `{m}` in the upload path. This value is
a precondition. It gives no authority.

Check the session and membership first. Return 404 for a caller
without access. On a visible group, a missing or invalid required
JSON ID yields 400 `invalid_request`. For a well-formed ID different
from the caller's current membership, return 409 `membership_changed`.
Never look up the supplied ID on another account. Verify the match
and role before looking up protected objects, even on retries.
Serialize the checks and commit with revocation. A delayed write
after removal and readmission therefore fails even under the same
role. Refresh memberships and retire the old view on this error.
Never substitute a new grant without a fresh user decision.

# Articles and threads

## Publishing

The client generates a fresh random UUID version 4 [@!RFC9562] in
lowercase canonical text form. Save this ID and the submission before
transmission. An owner or writer sends `PUT /groups/{g}/articles/{id}`.
Include `membershipID` as in (#binding). Choose one of these forms. An optional attachment list
is defined in (#attachments).

For a root article, supply a subject and a body.

```json
{
  "membershipID":"m1", "subject":"When should we meet?",
  "body":"I can bring seedlings."
}
```

For a reply, supply the direct parent ID and a body.

```json
{
  "membershipID": "m2",
  "parentID": "c96d920a-9a48-4280-a046-532be1328177",
  "body": "Saturday at nine?"
}
```

A subject occupies 1 to 512 UTF-8 octets on one line. A plain-text body
occupies 1 to 65536 UTF-8 octets. Each contains at least one
non-whitespace character. Exclude ASCII controls and DEL, allowing
only line feed and horizontal tab as exceptions in the body. Reject
client-supplied authors, timestamps, thread IDs, flags, or markup
types.

For a root, set `parentID` to null and `threadID` to the new article ID.
For a reply, look up the parent in this group only. Return 404 if
absent. Inherit its subject and thread ID, including for nested
replies. Parent links determine the tree even when subjects coincide.

Record the authenticated author's account and the publication time.
Commit the article and its visibility to synchronization together.
Set the author's read flag to true and other members' flags to false.
Return 201 with the submitted ID, for example
`{"id":"c96d920a-9a48-4280-a046-532be1328177"}`.

## Retrying publication {#retry}

After an uncertain result, repeat the PUT with the saved ID and
submission. Check current permissions first. The server **MUST** serialize
all submissions for a given group and ID.

* If the ID is absent, process a new publication.
* If the authenticated account and decoded submission match the
  original, return 200 with the same ID. Preserve time and flags and
  emit no new change.
* Otherwise return 409 `conflict` without modifying the article.

Exclude the membership precondition from content equality. Compare
decoded strings exactly. Ignore object key order and JSON
formatting whitespace. Include the parent of a reply and any ordered
attachment list in the comparison. Do not search other groups. A
client generates globally unique IDs but always addresses an article
within its group.

## Retrieval and read state

`GET /groups/{g}/articles/{id}` returns 200 with a reader view or
404 for an absent article. This example shows a second member's view.

```json
{
  "article": {
    "id": "c96d920a-9a48-4280-a046-532be1328177",
    "threadID": "c96d920a-9a48-4280-a046-532be1328177",
    "parentID": null,
    "subject": "When should we meet?",
    "author": {"id":"u1","name":"Nathan"},
    "publishedAt": "2026-12-13T18:01:00Z",
    "body": "I can bring seedlings."
  },
  "reader": {"read":false}
}
```

The immutable `article` and private `reader` objects are required.
Only `reader.read` varies by membership. A summary omits only
`article.body`. A GET never marks an article read or advances a cursor.
When filling a cache, store the immutable body without replacing
newer synchronized flags.

A member sets their own flag with
`PUT /groups/{g}/articles/{id}/read` and
`{"membershipID":"m2","read":true}` or the same object with `read`
set to false. Apply (#binding). Return 204 or, for an absent article,
404. The last committed value wins across devices. A transition yields one change for
this membership alone. Repeating the current value succeeds silently.

A client **MUST NOT** mark an article read merely because of a preview,
link traversal, or background fetch. Send the update only after an
intentional read or explicit choice. Reconcile uncertain updates
through synchronization before overwriting a choice on another device.

# Synchronizing a group {#sync}

## Request and result

Send `POST /groups/{g}/sync`. The core body has two optional fields.
The extension in (#wait) adds an optional `wait` field.
Omit `since` to start a snapshot or supply the cursor from a committed
page. The integer `limit` ranges from 1 through 100 and defaults to 50.
The empty object requests an initial page with the default limit.

```json
{"since":"C1","limit":10}
```

Return 200 with `changes`, an ordered array of complete summaries,
`cursor`, the cursor after this page, and `more`, a boolean indicating
whether additional entries were available at the page cutoff. The
following example shows a quiet incremental response.

```json
{"changes":[],"cursor":"C1","more":false}
```

A cursor is an opaque string of 1 to 512 ASCII letters, digits,
hyphens, or underscores. Bind it to the server, account, group, and
particular membership. Advancing a device cannot consume a position
held by another device. Synchronization never changes a read flag.

## Server behavior

1. With no cursor, fix a snapshot at a committed boundary. Across
   its pages deliver each article present at that boundary once,
   with its flag at that boundary, in publication order with parents
   first. For a newly admitted member, existing articles start unread
   except those authored by that account.
2. With a cursor, finish any remaining snapshot pages. Then deliver
   article creations and this membership's flag transitions after the
   boundary in commit order. Each entry reflects the full summary at
   that change. The same article ID can occur several times.
3. Deliver at most `limit` entries per page. A nonempty page advances
   the cursor by exactly the entries delivered. Supply a usable cursor
   even on an empty initial page. On a quiet incremental request
   preserve the supplied cursor. A page with `more` true **MUST** contain
   at least one entry.
4. Include each concurrent commit on the current page or a later page.
   A repeated cursor after an interrupted response **MUST** reproduce the
   same ordered prefix, possibly followed by new changes, or yield a
   reset. A transition from snapshot to incremental delivery **MUST NOT**
   lose a commit.
5. Keep other members' flag changes and inaccessible groups out of
   the stream. Their activity alone **MUST NOT** alter a quiet cursor,
   trigger a reset, or expose a global sequence counter.

For example, at the snapshot boundary articles A and B are unread.
A client requests one item and receives A. A second device marks B
read and publishes C. The next snapshot page still shows B unread.
Subsequent pages show B read and then C. Coalescing the two entries
for B would change the meaning of a saved snapshot cursor.

## Reader behavior and recovery

On reconnect, verify the server and account, then reconcile the
complete group list before showing synchronized results. Refresh the
list periodically while connected. For each new membership, start
with an empty index. For a known membership, use its saved cursor.

Apply each page in order, replacing summaries by `article.id` while
retaining downloaded bodies for this membership. Persist the page
and its cursor atomically. Never advance a cursor after an interrupted
or invalid response. Serialize page application for a membership and
discard stale responses after a superseding request, removal, or
account change. A successful write does not move a cursor.

While `more` is true, immediately request the next page with `cursor`
as `since`. Otherwise, keep that cursor and synchronize again later.
Handle failures as follows.

* Return 400 `invalid_request` for a malformed cursor. For an
  authorized member with a well-formed but expired, unknown, or
  misbound cursor, return 409 `reset`. Discard the cursor and rebuild
  the index from an empty view. Keep private unsent work separate.
  Servers removing articles under a retention policy **MUST** invalidate
  positions that could leave stale entries in a reader's index.
* A group absent from a complete list, or 404 on synchronization,
  ends access. Stop requesting the group, retire its view, and remove
  cached summaries, bodies, and cursor. A changed membership ID
  requires retiring the former view and starting fresh. Access checks
  precede cursor checks, so a revoked reader gets 404 even with a
  stale cursor.
* On 401, stop authenticated work until enrolled again. Verify the
  account and memberships before resuming. On a timeout, temporary
  failure, or malformed response, retain the last complete local page
  and retry from its saved cursor.

Before replaying offline writes, verify the enrolled endpoint, server ID,
account ID, group ID, and membership ID against the saved destination.
If any value changed, require a fresh decision by the author. A later
invitation **MUST NOT** release queued work automatically.

# Optional extensions

## Attachments {#attachments}

A server offering attachments advertises `attachments-2`. A client
that cannot send the selected files **MUST** inform the author before
submission and **MUST NOT** silently omit files. A core-only reader can
ignore the extra response field and still render the article text.

An owner or writer computes SHA-256 [@!RFC6234] over the exact file
octets and sends `PUT /groups/{g}/memberships/{m}/uploads/{sha256}`.
Check the uploader's intended membership as in (#binding). The digest is
64 lowercase hexadecimal characters. Use
`Content-Type: application/octet-stream`. The permitted size is 0
through 16777216 octets. Return 413 for excess size, 415 for the
wrong media type, or 400 `invalid_request` for a digest mismatch.

After verifying the digest, record permission for this membership to
attach those bytes. Return 204 for both new and repeated uploads.
An upload alone **MUST NOT** expose a download, publish an article,
produce a change, or reveal whether a file existed elsewhere.

To publish, add an ordered `attachments` array of one to eight objects
to a root or reply. Each object has exactly four fields. This example
describes the three ASCII octets of `abc` without a newline.

```json
{
  "name": "sample.txt",
  "description": "Three ASCII letters",
  "size": 3,
  "sha256":
  "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
}
```

The name is a display label of 1 to 255 UTF-8 octets. Exclude the names
`.` and `..` and any forward or backward slash. The description uses
1 to 512 UTF-8 octets. Both follow the subject text rules. The integer
size is the file's octet count. The digest is the upload digest.

For a new publication, verify every reference, size, and membership
upload grant before committing. On missing data, a size mismatch, or
an absent grant, return 409 `upload_required` and create no article.
The client may repeat the upload and retry using the original ID.
An identical retry of an accepted article needs no new upload.
Include the ordered metadata in `article.attachments` in summaries
and full articles.
Omit the array when empty. Retain referenced bytes while downloads are
offered. Unreferenced uploads may be collected. Removal cancels
pending grants, which cannot transfer to a new membership.

To retrieve a file, send
`GET /groups/{g}/articles/{id}/attachments/{sha256}`.
Require current membership and a matching reference on this article.
Return 404 otherwise. On integrity failure return 503 `unavailable`.
Return 200 with the verified bytes, media type
`application/octet-stream`, `Content-Disposition: attachment`
[@!RFC6266], and the usual no-store directive. Retrieval leaves read
state unchanged. Verify size and digest before exposing the bytes to
the user. Treat names as untrusted labels, ask the user where to save,
and prevent unintended overwrites.

## Waiting for changes {#wait}

A server offering long polling advertises `sync-wait-1`. After a
committed page with `more` false, a reader can send a normal
`POST /groups/{g}/sync` with an additional integer `wait` from
1 through 15 seconds, for example `{"since":"C1","wait":15}`.
The `limit` field remains optional. A wait without `since`, an invalid
interval, or an unadvertised wait yields 400 `invalid_request`.
Requests without `wait` return immediately.

Return an available page immediately. Otherwise, hold the request
until changes are available or the requested interval expires.
Register interest before testing or recheck before sleeping to avoid
missing a commit. Only changes visible to this membership can yield
a nonempty page. Recheck authorization and cursor validity before
replying, including at timeout. Apply the ordinary 401, 404, and
409 rules. Release resources on disconnect.

Return a normal synchronization page. A quiet timeout has empty
`changes`, the unchanged `cursor`, and `more` false. Apply and
persist each page as in (#sync). Drain further pages without waiting.
On interruption, reconnect and resume from the last locally committed
cursor. A wait covers one group. Refresh memberships separately.

# Security Considerations

## Trust boundaries and credentials

An on-path attacker may try to read credentials, replay a write, or
redirect a client to an impostor. Apply the connection requirements
in (#connecting) on every hop. An operator providing a private trust
anchor needs an authenticated distribution channel. A public server ID
cannot establish trust. A TLS-terminating proxy sees plaintext and
shares the server's obligations.

Generate each invitation and session secret independently using at
least 32 octets from a cryptographically secure random generator.
Encode them as unpadded base64url as defined in Section 5 of
[@!RFC4648]. Bind verifiers to their purpose, server, and expiration.
Store only protected verifiers on the server, use timing-safe
comparison, and invalidate them on revocation. Protect client tokens
in private storage. Apply the bearer-token precautions in Section 5
of [@!RFC6750]. An intercepted invitation permits account creation or
admission. Share it separately from public group descriptions.

Deny access by default. Check permissions for every operation and
every page, including after a retry. An authenticated account might
probe guessed IDs, expired cursors, or known digests. The order of
checks and uniform error bodies reduce these disclosures. Timing and
response sizes can still reveal activity. Rate-limit credential
failures and redemption attempts. Bound pending waits, outstanding
uploads, request processing time, and storage to resist exhaustion.
An operator should plan for clients that leave uploads unreferenced
or abandon cursors indefinitely.

## Hybrid key agreement {#hybrid}

An operator or reader **MAY** require hybrid key agreement to limit the
exposure of recorded traffic to a future attack on classical key
exchange. This optional policy is configured locally and independently
of discovery. Implementations offering this policy for the experiment
**MUST** support the TLS 1.3 group X25519MLKEM768 [@!RFC10024].

When the policy is enabled, restrict negotiation to that group.
Enforce the policy during the handshake, including the first visit.
A client **MUST** verify compliance before sending any HTTP request.
A server **MUST** reject connections that cannot meet the policy.
Require a fresh hybrid exchange on every connection, including resumed
connections. Disable resumption if that condition cannot be enforced.
Do not reuse a connection established under weaker settings.

Report an unsupported configuration or failed negotiation and stop.
Never retry with a weaker policy. An implementation without control
over negotiation or a way to verify the result cannot claim to
enforce this policy. An HTTP response cannot establish the protection
of the request that elicited it. Apply the same policy to subsequent
network hops before claiming protection for the whole route.

Report key agreement and authentication separately. A classical
certificate still provides classical authentication. Migration of
certificate chains, trust anchors, and archived data requires separate
work. Keep protocol identifiers independent of keys and algorithms so
an operator can rotate them without renaming accounts or threads.

# Privacy Considerations

The server operator can read stored content, account information, and
reading state. The protocol provides no end-to-end encryption, proof
of authorship independent of the operator, or encryption at rest.
A member can retain or forward a copy. Revocation limits subsequent
server access. A disconnected device can continue to show its last
local copy until it learns about removal.

Servers, clients, and proxies **MUST** keep tokens, invitations, article
contents, and cursors out of logs, analytics, and error reports. A
digest can identify a known file even when the file is private.
Restrict access to request paths and avoid retaining identifying
metadata. Protect offline caches, backups, and queued submissions
according to the sensitivity of the discussion.

Render text and attachment labels as untrusted data. Do not load
external resources automatically. Such requests could reveal who
opened an article. A digest check detects a mismatch with the
published metadata but cannot establish that the content is safe.
Suppress private text in external notifications and lock-screen
previews unless the reader opts in. A change to a read flag **MUST**
remain private to the account even when another member is waiting.

# IANA Considerations

This document requests no IANA actions.

# Experiment and evaluation

The experiment asks whether independent teams can build interoperable readers
and servers from this document while keeping control of admission on
one private installation. It also tests whether a reader can recover
from interrupted operations without exposing another reader's activity.
An isolated network with a local trust anchor is a useful test
environment.

Use synthetic accounts on disposable servers. Have an independent
implementer build a second server from the document. Exercise each
client against each server, with different clients acting for the
owner and the invited member. Run the core cases with both extensions
disabled, then repeat with each supported extension. The following
outcomes are observable without access to the server's database.

1. Join a group with a single-use invitation. Race two redemptions.
   Exactly one succeeds. A second private group with the same name
   remains invisible to the guest.
2. Drop the response to a committed publication. Retry the identical
   request, then change just the body and retry again. Expect 200,
   then 409, with one creation in the reader's index.
3. Page a snapshot one entry at a time. Change a flag on a second
   device and publish between pages. Interrupt and replay a page.
   The final index agrees with a fresh snapshot. The other account
   sees no event or cursor movement for the private flag transition.
4. Remove the member, then reuse a saved cursor and a known article
   URL. Both requests yield 404. A subsequent invitation supplies a
   new membership. An old cursor now yields 409 and an unsent reply
   stays private. A delayed write naming the old membership
   gets 409 `membership_changed`.
5. Where supported, remove access while a wait is outstanding. A wait
   still pending at revocation yields 404. A known attachment digest
   on the same article cannot restore download access.
6. Where hybrid policy is available, verify full and resumed handshakes
   with independent TLS stacks. A classical-only peer cannot complete
   the connection under the strict policy.

Record peer versions, roles, enabled extensions, results, and any
assumptions needed to implement missing rules. Identify skipped cases
separately. Investigate any release of new data to a former member, lost
change, or duplicate publication before wider deployment. Review
the deployment layout, snapshot costs, and recovery behavior with the
implementers before proposing another version.

# Implementation Status

This section follows [@RFC7942] and should be removed before RFC
publication. The 0.1 experiment used the HEAT Go server and reader
at <https://github.com/hungryfoolishwork/heat>. Its results do not
establish interoperability for this revision. The updated examples
and Python conformance client at
<https://github.com/hungryfoolishwork/nntp3> target 0.2.
Independent server tests for 0.2 remain outstanding.

{backmatter}

# Example of removal during synchronization

This informative exchange uses the deployment in (#locations).
The reader holds a session for Ada and has committed cursor C1 for
membership m2 in group g7. The owner withdraws access while Ada is
offline. Framing, Host, and other common fields are omitted. The
short credentials stand for separate random secrets.

```http
DELETE /nntp3/0.2/groups/g7/memberships/m2 HTTP/1.1
Authorization: Bearer OWNER

HTTP/1.1 204 No Content
Cache-Control: no-store
```

Ada reconnects and verifies the original server and account.
A complete group list omits g7. If an outstanding client instead
attempts to synchronize that group, the server checks access before
examining the saved cursor.

```http
POST /nntp3/0.2/groups/g7/sync HTTP/1.1
Authorization: Bearer ADA
Content-Type: application/json

{"since":"C1"}

HTTP/1.1 404 Not Found
Content-Type: application/json
Cache-Control: no-store

{"error":"not_found"}
```

Ada later accepts a fresh invitation using her existing account. The
group ID is unchanged and the membership ID is now m3. A conforming
reader starts a new snapshot. A test client deliberately reuses the
old cursor to check the server's response.

```http
POST /nntp3/0.2/groups/g7/sync HTTP/1.1
Authorization: Bearer ADA
Content-Type: application/json

{"since":"C1"}

HTTP/1.1 409 Conflict
Content-Type: application/json
Cache-Control: no-store

{"error":"reset"}
```

The two responses distinguish loss of permission from loss of position.
At no point can a cursor restore permission.
