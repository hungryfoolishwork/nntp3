%%%
title = "Network News Transfer Protocol 3.0 (NNTP 3.0)"
abbrev = "NNTP 3.0"
ipr = "trust200902"
date = 2026-12-14T00:00:00Z
area = "Applications and Real-Time"
keyword = ["Netnews", "server modes", "synchronization"]
tocDepth = 2
sortRefs = true

[seriesInfo]
name = "Internet-Draft"
value = "draft-borror-nntp3-04"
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

This document describes a client-server protocol for threaded
discussions on an independently operated server. An operator can admit
readers to individual groups without a public directory or an external
identity provider. Readers can switch applications, synchronize several
devices, and read downloaded articles offline. The protocol uses line commands
over TCP with TLS and JSON objects. Optional extensions support file
attachments, personal profiles, group charters, pinned threads
and waiting for changes. The experiment tests whether independently developed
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
Each server is private or public. The core requires no public signup,
global account namespace, or article editing operation. A separate
extension defines peer transfer between public servers.

## Relationship to NNTP

The project takes groups, articles, and threaded replies from Netnews.
Section 3.3.2 of [@RFC3977] governs assignment of version numbers in
the Network News Transfer Protocol (NNTP) VERSION capability. This
document neither assigns such a version nor updates or obsoletes
[@RFC3977]. A participant does not advertise VERSION 3 or negotiate
this protocol through an NNTP connection. A gateway would need a
separate specification.

The project name is NNTP 3.0. The wire version for the protocol
described here is `0.3`. The Internet-Draft revision is a separate
editorial identifier.

## Requirements and scope

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT",
"SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and
"OPTIONAL" in this document are to be interpreted as described in BCP 14
[@!RFC2119] [@!RFC8174] when, and only when, they appear in all capitals,
as shown here.

The baseline for interoperability is the command protocol over TCP
with TLS defined here. A conforming server **MUST** offer that
protocol. Optional HTTPS access and public federation are separate
experiments. A private server needs neither a web service nor peers.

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
account. A group is a named collection of articles. An active
membership connects one account to one group, with one role. An invitation is a
single-use secret for claiming a pending membership.

Server, account, group, and membership IDs are case-sensitive strings
of 1 to 64 ASCII letters, digits, hyphens, or underscores. The server
**MUST** generate collision-resistant random IDs, preserve them across
restores, and never reassign them. Knowing an ID confers no authority.
Account display names may repeat. Group names are unique per server. An account object contains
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
Bind credentials to the enrolled transport, host, port and server ID.
A change requires explicit enrollment. A new membership in a familiar
group starts with a new local view.

## Server mode

A logical server **MUST** have one immutable `mode`, either `private`
(the default) or `public`. Choose it before creating any groups.
All groups inherit it. The server **MUST NOT** accept overrides in
group creation or change mode under the same server ID, including on
restore. To change mode start a distinct empty server with new
credentials. Never migrate articles or grants to public automatically.

Private servers **MUST NOT** exchange peer feeds. A public server
permits redistribution of every published article and attachment,
even if it has no peers today. A recipient can retain or relay copies.
Neither mode permits anonymous reader access. Both enforce identical
group memberships and roles. Federation support is optional and
only public servers can advertise `federation-3`.

Check the mode before sending credentials, redeeming invitations
or uploading data. Clients **MUST** pin it with the enrolled server
ID, display it to users, and stop on missing, unknown, inconsistent
or changed mode. Keep drafts bound to that mode. An earlier reader
that cannot recognize public redistribution must never be offered
a private-compatible fallback for a public server.

# Connection and session {#session}

## Provisioning

The operator provides the hostname or IP address, the TCP port and
the certificate trust configuration. No default port is defined.
Provision each endpoint explicitly. A server ID in an anonymous
response cannot authorize sending a secret to a different endpoint.

## Connecting {#connecting}

Use TCP with TLS 1.3 [@!RFC9846] or later from the first octet.
Support TLS 1.3. Verify the chain and the intended server identity
[@!RFC9525] before reading the greeting. Disable TLS early data.
Apply (#hybrid) where required before exchanging application data.
A client **MUST NOT** probe in cleartext, negotiate a TLS upgrade
inside the protocol or fall back automatically to a different
transport after any failure.

## Opening exchange

After the handshake, the server sends the exact greeting below.

~~~
200 NNTP3 ready
~~~

To begin a session the client sends `HELLO 0.3`. The success response is
200 with `serverID`, `mode` and a `versions` map. Require the `0.3` entry
and its `extensions` array of distinct strings. The only public
fields are `serverID`, `mode` and `versions`. The native `0.3` entry contains
only `extensions`. Ignore other versions and unknown extensions. Advertise only extensions usable on this
connection. Use only advertised extensions. The following JSON
object follows the 200 status and a space on the same line.

~~~
{"serverID":"s","mode":"private","versions":{"0.3":{"extensions":[]}}}
~~~

An empty array advertises a core-only listener. No group, account or
activity information is exposed. A missing or incorrect greeting,
unsupported version,
invalid discovery object or unexpected server ID requires the client
to stop before sending a token, invitation, cursor or publication.
Repeat discovery on each new connection.

## Authorization

After discovery the client is anonymous. `AUTH token` supplies one
session token with the bearer credentials syntax of Section 2.1 of [@!RFC6750]. Omit the
Bearer scheme name. The token contains at most 4096 ASCII octets.
An accepted AUTH returns 200 with the result of `ME`, including
`account` and `canCreateGroups`. Check the account and expected
server before using saved data. An invalid session returns 401
`unauthorized` and closes the connection.

AUTH binds the token to subsequent commands on this connection.
The server **MUST** revalidate the session, current account and
applicable membership for every operation, including each access
check during a wait. An open connection cannot prolong a grant.
A second AUTH while authenticated yields 400 `invalid_request`
and closes the connection.

`JOIN object` can be sent anonymously to redeem an invitation for a
new account. The 201 response contains `account`, the activated
`group`, `token` and `expires`. The connection remains anonymous until AUTH succeeds.
When authenticated, JOIN operates on the current account and returns
200 with the account and activated group on success. A failed
authentication **MUST NOT** be retried as an anonymous join. Except for HELLO, anonymous JOIN and QUIT, operations
other than AUTH require a current session.

`LOGOUT` revokes the session on every transport, returns 204 and
restores the anonymous state. `QUIT` is valid after the greeting
in any state. The server sends `205 Goodbye` and closes. QUIT, EOF
and timeouts do not revoke the token. A client can simply close a
connection without sending QUIT.

# Framing {#frames}

Commands and responses alternate. Send exactly one request and read
the complete response before the next request. There is no command
pipelining, unsolicited notification or multiplexing. A server
**MUST** process any buffered commands in order. A reader can open
a separate connection for waiting.

Send UTF-8 lines terminated by CRLF. Receivers also accept a single
LF as the terminator. Embedded CR, LF and NUL are forbidden. Use
uppercase command names and one ASCII space between arguments.
There is no leading or trailing space outside a JSON argument. Each
positional argument is a single token. The final JSON argument,
where specified, starts with an opening brace and occupies the rest
of the line. Encode newlines inside strings as JSON escapes.

Use JSON [@!RFC8259]. A JSON argument can use
at most 524288 octets. The entire command line can use at most
524544 octets. The entire response line can use at most 16777216
octets. Line limits exclude the terminator. Enforce limits while
reading. Use compact JSON when needed. A server unable to fit a
complete response returns 413 `too_large`. Never truncate an object
or advance a cursor based on an incomplete response.

A response begins with three ASCII decimal digits. The greeting,
QUIT response and binary download header have the literal formats
specified here. For status 204 send only the digits and terminator.
All other responses have one space followed by exactly one JSON
object. For errors use the core object containing only `error`.
For example, an inaccessible group produces this line.

~~~
404 {"error":"not_found"}
~~~

## JSON objects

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

| Code | Error | Meaning |
|---|---|---|
| 400 | invalid_request | Invalid syntax, value, or field |
| 400 | invalid_invite | Unusable invitation |
| 401 | unauthorized | Missing or unusable session |
| 403 | forbidden | Insufficient role on a visible resource |
| 404 | not_found | Missing or inaccessible resource |
| 409 | charter_changed | Stale charter revision |
| 409 | pin_limit | More than five pins |
| 409 | conflict | Conflicting write or membership |
| 409 | membership_changed | Write targets another membership |
| 409 | reset | Invalid synchronization position |
| 409 | upload_required | Missing upload grant or size mismatch |
| 413 | too_large | Request or field exceeds its byte limit |
| 429 | rate_limited | Too many requests |
| 503 | unavailable | Temporary server failure |

For a well-formed command, check authentication before disclosing any
resource information.
Check membership before inspecting group-specific inputs or cursors
and role before looking up protected objects. Use identical 404 bodies
for absent and invisible objects. A rejected 4xx operation **MUST** leave
accounts, memberships, articles, and reading state unchanged.

After transport failure or a 5xx response, a write may already have
committed. Use (#retry) for publication and reconcile current state
before repeating other writes. Back off after repeated temporary
failures. A failed group listing provides
no evidence about membership.

A command before HELLO other than QUIT, a repeated HELLO, a wrong
version, an unknown command, invalid positional syntax or malformed
framing yields 400 `invalid_request` and closes the connection.
For an oversized frame return 413 `too_large` and close. For an
incomplete transfer close without attempting to recover the next
line. A terminal failure during an upload may prevent receipt of
the error response. A client detecting a malformed response closes
and discards the incomplete result.

A well-framed request with invalid JSON or invalid fields returns
the corresponding core error. Do not change the authenticated
account on an application error. A 401 always closes the connection.
For a 429 `rate_limited` reconnect after backing off. On 503
`unavailable` delay and retry only operations safe to repeat.
For an unavailable membership return 404 before reporting a stale
cursor. If authorized again with a different membership, the old
cursor gets 409 `reset`. Clear the old view and request a fresh
snapshot. Never replay a pending publication under a new grant
without explicit author approval.

# Commands {#commands}

The following tables give the core commands after discovery. See
(#attachments) for UPLOAD and DOWNLOAD and (#profiles) for FINGER
and PLAN. See (#charters) for CHARTER, PIN and UNPIN. These
commands are optional.
Arguments below are placeholders. Use the core identifiers and
constraints. `g` is a local group ID, `m` a membership ID, `id`
a lowercase canonical article UUIDv4, `hash` a lowercase SHA-256 digest and `n` an octet count.
`object` is the corresponding core request body. Never infer a
destination from a previous command or substitute a group name.
Group operations are relative to the core group with ID `g`.

## Accounts and groups

| Command | Core operation | Success |
|---|---|---|
| AUTH token | Authenticate and identify | 200 |
| ME | Get current account | 200 |
| LOGOUT | Revoke current session | 204 |
| JOIN object | Redeem an invitation | 200 or 201 |
| GROUPS | List active memberships | 200 |
| CREATE object | Create a group | 201 |
| MEMBERS g | List memberships | 200 |
| INVITE g object | Invite a reader or writer | 201 |
| REMOVE g m | Withdraw a grant | 204 |
| QUIT | Close this connection | 205 |

For example, `CREATE {"name":"local.garden"}` creates a
group. `INVITE g7 {"role":"writer"}` returns a pending membership
and a single-use secret. The invitation carries no transport-specific
authority. The invitee must have an independently trusted endpoint
for the issuing server.

## Articles and synchronization

| Command | Core operation | Success |
|---|---|---|
| SYNC g | Initial empty query | 200 |
| SYNC g object | Request a page | 200 |
| ARTICLE g id | Retrieve a full article | 200 |
| POST g id object | Publish or retry | 201 or 200 |
| READ g m id true | Mark read | 204 |
| READ g m id false | Mark unread | 204 |

`SYNC g` is shorthand for `SYNC g {}`. To continue with a smaller
page use, for example, `SYNC g7 {"since":"C1","limit":2}`.
Use the ordinary snapshot, paging and reset rules. A cursor is bound
to the server, account, group and membership. It is independent of
the connection and transport. A reader using a different enrolled
endpoint must verify the same identities and current grant before
resuming saved work.

# Accounts and group access

## Sessions

The operator provisions the first account, permission to create groups,
and an initial session locally. The operator **MUST** be able to issue
another session for an account, revoke any session, and disable an
account. Sessions expire at a server-selected time. Disabling an
account invalidates all its sessions. Re-enabling it cannot revive
them. Authenticate every request, including on a reused connection.

`ME` returns 200 with the authenticated account and a boolean
indicating permission to create groups.

```json
{"account":{"id":"u1","name":"Nathan"},"canCreateGroups":true}
```

Verify the expected account ID before using stored data. To sign out,
send `LOGOUT`. The server invalidates that session and returns
204. Other devices retain their sessions. The operator supplies
replacement credentials through a trusted channel.

## Group creation and listing

`CREATE object` takes `{"name":"local.garden"}`. Require
`canCreateGroups` or return 403. Names contain 1 to 128 ASCII octets.
Each dot-separated component begins with a lowercase ASCII letter
followed by zero or more lowercase ASCII letters, digits, or hyphens.
Group names **MUST** be unique across the server, including groups
the caller cannot see. Check creation permission before testing the
name. Atomically reject a duplicate with 409 `conflict` without
returning identifiers or membership data. Operators should delegate
creation only to trusted accounts since a conflict discloses that a
name is in use. A dot confers no permissions. Retain IDs across renames.

Create the group and the creator's owner membership atomically.
Return 201 with the group's ID, name, membership ID, and role.

```json
{"id":"g7","name":"local.garden","membershipID":"m1","role":"owner"}
```

`GROUPS` returns 200 with a `groups` array containing one such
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

Only the owner can send `INVITE g object`. The body
contains exactly one field, `role`, with value `reader` or `writer`.
Create a pending membership and return 201.

```json
{
  "id": "m2", "role": "writer",
  "invite": "INVITE", "expires": "2026-12-14T18:00:00Z"
}
```

Return the secret only in this response. The owner privately conveys
the secret and trusted endpoint to the recipient. The server
**MUST** impose a finite lifetime and limit attempts to redeem the secret.
Possession suffices to claim the invitation.

After discovery, the recipient sends `JOIN object` to the issuing
server. There are two forms.

* For a new account, omit AUTH and send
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

Only the owner can use `MEMBERS g`. Return 200 with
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

The owner sends `REMOVE g m` to withdraw a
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
Use `membershipID` in POST and the positional `m` in READ and UPLOAD. This value is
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
transmission. An owner or writer sends `POST g id object`.
Include `membershipID` as in (#binding). Choose one of these forms. An optional attachment list
is defined in (#attachments).

On a public server the client **MUST** explain redistribution and
obtain explicit agreement before a post or its uploads. Include
`"redistribute":true` in every public POST object, including replies
and exact retries. The server **MUST** reject omissions, non-true
values and use of this field on a private server with 400
`invalid_request`. This acknowledges the server's policy and cannot
change it. Keep the acknowledgement with the saved request.

The examples below use a private server. For a root article, supply a
subject and a body.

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

After an uncertain result, repeat the POST with the saved ID and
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

`ARTICLE g id` returns 200 with a reader view or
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
On public servers every article and summary **MUST** include
`originServerID`, the accepting server's ID, preserved across relays.
Display it with the author. Private servers omit this field.
Only `reader.read` varies by membership. A summary omits only
`article.body`. ARTICLE never marks an article read or advances a cursor.
When filling a cache, store the immutable body without replacing
newer synchronized flags.

A member sets their own flag with `READ g m id true` or clears it
with `READ g m id false`. Use the literal lowercase boolean.
Apply (#binding). Return 204 or, for an absent article, 404. The last
committed value wins across devices. A transition yields one change for
this membership alone. Repeating the current value succeeds silently.

A client **MUST NOT** mark an article read merely because of a preview,
link traversal, or background fetch. Send the update only after an
intentional read or explicit choice. Reconcile uncertain updates
through synchronization before overwriting a choice on another device.

# Synchronizing a group {#sync}

## Request and result

Send `SYNC g object`. The core body has two optional fields.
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

| Command | Core operation | Success |
|---|---|---|
| UPLOAD g m hash n | Stage one file | 204 |
| DOWNLOAD g id hash | Fetch one attached file | 200 |

Represent `n` as the shortest unsigned decimal spelling of an integer
from 0 to 16777216 inclusive. No sign or leading zero is allowed
except the single digit zero. The sender writes the UPLOAD command
line and immediately follows its terminator with exactly `n` octets.
Do not wait for an intermediate reply. A successful DOWNLOAD response
starts with `200 BYTES n` and its terminator, followed immediately
by exactly `n` octets. There is no trailing delimiter in either
direction. These bytes can contain any value. An error response
has no binary suffix.

A receiver **MUST** use the same buffered input for the line and
counted bytes. Read exactly the stated count, even when a read also
obtains part of the next frame. Handle an empty file without waiting
for another byte. Verify digest and length against the requested
upload or article descriptor. Never create a grant for an incomplete
upload. A download requires that exact article to reference the
digest and the reader to have current access.

An owner or writer computes SHA-256 [@!RFC6234] over the exact file
octets and sends `UPLOAD g m hash n`.
Check the uploader's intended membership as in (#binding). The digest is
64 lowercase hexadecimal characters. Return 413 for excess size
or 400 `invalid_request` for a digest mismatch.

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
`DOWNLOAD g id hash`.
Require current membership and a matching reference on this article.
Return 404 otherwise. On integrity failure return 503 `unavailable`.
Return 200 with the verified bytes as specified above. Retrieval leaves read
state unchanged. Verify size and digest before exposing the bytes to
the user. Treat names as untrusted labels, ask the user where to save,
and prevent unintended overwrites.

## Waiting for changes {#wait}

A server offering long polling advertises `sync-wait-1`. After a
committed page with `more` false, a reader can send a normal
`SYNC g object` with an additional integer `wait` from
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

## Personal profiles {#profiles}

The optional `profiles-1` extension lets a reader look up the
current personal note (plan) and picture of a participant. It does
not require attachment support. Use these commands only after
authentication and only when advertised.

* `FINGER` returns the authenticated account's own profile.
* `FINGER g u` takes a local group ID and the author ID seen by
  this reader in that group. Require current membership of the
  requester. A local target must hold active membership in that
  group and have an enabled account. For an imported author,
  require a visible article in that group and a verified, available
  public profile bound to its origin and group alias. Return the
  same 404 `not_found` for every absent or inaccessible target.
  Do not forward the reader's query or provide a directory.
* `PLAN object` atomically replaces only the caller's own profile.
  All account roles can use it. Omitting a field removes it.
  `PLAN {}` clears both content and redistribution consent.
  Never accept another account's ID, a revision or an author name
  in the request. Do not retry an uncertain update automatically.
  Read FINGER first and resolve any conflicting edit with the user.

Success returns 200 with the current profile. Include the local
`id` and `name` as for an account, `revision` (a nonnegative
integer up to 9007199254740991) and boolean `redistribute`. On
public servers also include `originServerID` using the article
attribution rules. Include `plan` and `avatar` only when set.
An empty local profile returns the same fields without content.
Start the local revision at zero. Increment once per distinct
committed replacement, including a change of consent or a clear.
An identical replacement leaves the revision unchanged. Return 409
`conflict` on exhaustion. Do not recycle revisions on restore.

Example on a private server, with line wrapping for display:

~~~
C: PLAN {"plan":"Collecting seeds for Saturday."}
S: 200 {"id":"u2","name":"Ada","revision":1,
        "plan":"Collecting seeds for Saturday.",
        "redistribute":false}
C: FINGER g7 u2
S: 200 {"id":"u2","name":"Ada","revision":1,
        "plan":"Collecting seeds for Saturday.",
        "redistribute":false}
~~~

The PLAN object permits only these optional fields:

* `plan` is plain text following the article body rules with a
  maximum of 8192 UTF-8 octets. Return 413 for excess length.
* `avatar` contains exactly `sha256` and `data`. Use lowercase
  hexadecimal SHA-256 over the original image octets and canonical
  padded base64 (Section 4 of [@!RFC4648]) without line breaks.
  Accept only PNG or JPEG, at most 262144 decoded octets and
  512 pixels in either dimension. Verify the digest, bound decoded
  image dimensions before allocating pixels and reject invalid
  images. The bounded inline field permits one atomic replacement
  without an article upload or an external URL. Use the same
  representation in responses.
* `redistribute`, if present, **MUST** be true, requires content
  and is permitted only on public servers. Its absence always
  means local sharing only. Reject invalid fields or combinations
  with 400 `invalid_request`.

Profile publication is independent of article consent. Before
setting `redistribute`, obtain explicit consent to redistribute
this entire replacement, including image metadata, through all
current and future public feeds where the account authors an
article. Identical content can link group aliases. Withdrawal
cannot recall retained copies. A private server **MUST NOT** share
profiles with peers. Never derive profile data from login activity,
contact records, group lists or reading state.

Display the plan as untrusted text. Never fetch embedded links
automatically. Profile updates **MUST NOT** mutate articles, advance
article cursors, mark articles read or create alerts. Refresh on
lookup. Scope cached views to the authenticated account, server,
group, membership and local author. Drop affected views on access
loss or removal. If unavailable, retain article attribution alone.

## Group charters and pins {#charters}

The optional `charter-1` extension lets an owner describe a group
and highlight discussions on either server mode. Advertise this
extension independently of `profiles-1`. It adds four commands
without changing GROUPS, articles or SYNC.

* `CHARTER g` reads the local group record.
* `CHARTER g object` updates selected fields and can reorder pins.
* `PIN g id` appends a thread to the local ordered list.
* `UNPIN g id` removes a thread from that list.

Check authorization on every operation. Return 404 without group
access. Any current member can read. For the last three commands
require the group's owner or return 403 before looking up articles.
Serialize writes with access checks and other changes to this
record. On success return 200 and the entire resulting record.

A new group's record contains the group `id`, dotted `name`,
integer `revision` zero and empty `pinnedThreads` array. Always
return these four fields. Omit unset optional fields. For example:

~~~ json
{"id":"g7","name":"local.garden","revision":1,
 "title":"Seed exchange","pinnedThreads":[]}
~~~

A CHARTER write **MUST** supply the last observed `revision` and
one or more fields below. Preserve omitted fields. Clear a text
field or icon with JSON null. Replace the whole array to reorder
pins or supply an empty array to clear them.

* `title` and `description` follow subject rules with limits of
  128 and 512 UTF-8 octets respectively. These are display fields.
  Neither changes the group name or ID.
* `charter` follows article body rules, up to 8192 UTF-8 octets.
  Return 413 for excess text in any field.
* `icon` uses exactly the avatar representation, size limits and
  validation in (#profiles), including the image digest.
* `pinnedThreads` is an ordered array of up to five distinct root
  article IDs. Use local article IDs, including for imported roots.

Return 409 `charter_changed` for a stale revision. Re-read and
reconcile before resubmitting. PIN and UNPIN operate atomically
on the current list without a revision argument. PIN of an existing
pin preserves its position, including at capacity. UNPIN of a
visible unpinned root succeeds without a change.

Require each specified root to be visible in this group or return
404. Reject replies, duplicate array entries, invalid images and
other malformed fields with 400 `invalid_request`. Return 409
`pin_limit` for more than five pins. Failed operations leave the
record unchanged. Advance the revision by one per actual change,
including a rename or removal of a pin whose root becomes
unavailable. The maximum is 9007199254740991. Reject writes that
would overflow with 409 `conflict`. Never expose inaccessible
roots.

Treat fields as untrusted content. Display text literally. Keep
the dotted name visible. Never load remote images automatically.
Image metadata can identify the uploader. Refresh when opening
the group. Scope cached records to server, account, group and
membership. Discard affected records on access loss or reset.

A group inbox SHOULD show pinned roots once, in order above
ordinary threads, even when read. Readers can collapse the section
locally and skip unavailable roots pending synchronization.
Changes to charters or pins **MUST NOT** alter articles, read
flags, saved items, synchronization positions or alerts. These
records **MUST NOT** be exchanged with peers.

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
A client **MUST** verify compliance before sending any command.
A server **MUST** reject connections that cannot meet the policy.
Require a fresh hybrid exchange on every connection, including resumed
connections. Disable resumption if that condition cannot be enforced.
Do not reuse a connection established under weaker settings.

Report an unsupported configuration or failed negotiation and stop.
Never retry with a weaker policy. An implementation without control
over negotiation or a way to verify the result cannot claim to
enforce this policy. A response cannot establish the protection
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
Restrict access to command logs and avoid retaining identifying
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
owner and the invited member. Run the core cases with all extensions
disabled, then repeat with each supported extension. The following
outcomes are observable without access to the server's database.

1. Join a group with a single-use invitation. Race two redemptions.
   Exactly one succeeds. Race two authorized creations of a new name.
   Expect one 201 and one 409. On another server that name is available.
2. Drop the response to a committed publication. Retry the identical
   request, then change just the body and retry again. Expect 200,
   then 409, with one creation in the reader's index.
3. Page a snapshot one entry at a time. Change a flag on a second
   device and publish between pages. Interrupt and replay a page.
   The final index agrees with a fresh snapshot. The other account
   sees no event or cursor movement for the private flag transition.
4. Remove the member, then reuse a saved cursor and a known article
   ID. Both requests yield 404. A subsequent invitation supplies a
   new membership. An old cursor now yields 409 and an unsent reply
   stays private. A delayed write naming the old membership
   gets 409 `membership_changed`.
5. Where supported, remove access while a wait is outstanding. A wait
   still pending at revocation yields 404. A known attachment digest
   on the same article cannot restore download access.
6. Where hybrid policy is available, verify full and resumed handshakes
   with independent TLS stacks. A classical-only peer cannot complete
   the connection under the strict policy.
7. Where group charters are supported, pin a read thread and
   verify that it stays read without cursor movement. Have two
   editors reorder the pins at the same revision. One update
   succeeds and the other receives 409 `charter_changed`.

Record peer versions, roles, enabled extensions, results, and any
assumptions needed to implement missing rules. Identify skipped cases
separately. Investigate any release of new data to a former member, lost
change, or duplicate publication before wider deployment. Review
the deployment layout, snapshot costs, and recovery behavior with the
implementers before proposing another version.

# Implementation Status

This section follows [@RFC7942] and should be removed before RFC
publication. The HEAT development server and reader in Go
(<https://github.com/hungryfoolishwork/heat>) and the Python
conformance client (<https://github.com/hungryfoolishwork/nntp3>)
target wire version 0.3. Independent server tests remain outstanding.

{backmatter}

# Example of removal during synchronization

In this example a reader has already authenticated to server s1.
The symbols C and S label directions and are not part of the line.

~~~
C: SYNC g7 {"since":"C1","wait":15}
S: 404 {"error":"not_found"}
C: GROUPS
S: 200 {"groups":[]}
C: QUIT
S: 205 Goodbye
~~~

The owner removed the membership during the wait. Discard its active
view and isolate pending work. If the account later rejoins g7, use
the new membership ID and start with an empty SYNC query.
