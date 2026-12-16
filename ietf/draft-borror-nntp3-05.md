%%%
title = "Network News Transfer Protocol 3.0 (NNTP 3.0)"
abbrev = "NNTP 3.0"
ipr = "trust200902"
date = 2026-12-15T00:00:00Z
area = "Applications and Real-Time"
keyword = ["Netnews", "server modes", "synchronization"]
tocDepth = 2
sortRefs = true

[seriesInfo]
name = "Internet-Draft"
value = "draft-borror-nntp3-05"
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
people to the server without a public directory or an external
identity provider. Every account can read and post in every group on
that server. A server is private or public. On a public server anyone
who can reach it can read without an account. Readers can switch
applications, synchronize several
devices, and read downloaded articles offline. The protocol uses line commands
over TCP with TLS and JSON objects. Optional extensions support file
attachments, personal profiles, group charters with owners, pinned threads
and waiting for changes. The experiment tests whether independently developed
clients and servers agree on access revocation, safe retries, and private
reading state. The project name, NNTP 3.0, reflects the influence of the
Network News Transfer Protocol.

{mainmatter}

# Introduction

Consider a community garden that runs a discussion server on its local
network. A gardener posts a question from a laptop, loses the connection
before seeing the response, and retries. Another gardener reads the
question on a phone while a tablet is offline. When the tablet reconnects,
there should be one question, already marked read for that reader. The
author should learn nothing about the other person's reading activity.
The operator should be able to withdraw access even while a reader is
waiting for a reply.

This document specifies the exchanges needed for that example. Each
installation can operate in isolation. An account belongs to the
server, not to a group. Every account can list every group, read all
retained history and post in any group. Each server is private or
public. A private server is the privacy boundary. A discussion for a
different audience needs a separate server. On a public server anyone
who can reach the server can read without an account. An account is
still needed to post. The core covers admission to a server, groups,
immutable articles, replies, and synchronization. A deployment can
choose its storage, local account administration, and user interface.
The core requires no public signup,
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
described here is `0.4`. The Internet-Draft revision is a separate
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
server. An account belongs to the server, not to a group. Each device
can use a separate revocable session for that
account. A group is a named collection of articles. Every account can
list every group, read its retained history and publish in it. On a
public server an anonymous reader, one with no session, can also list
and read as (#anonymous) specifies. An invitation is a
single-use secret for creating one account on the server.

Server, account, group, and invitation IDs are case-sensitive strings
of 1 to 64 ASCII letters, digits, hyphens, or underscores. The server
**MUST** generate collision-resistant random IDs, preserve them across
restores, and never reassign them. Knowing an ID confers no authority.
Account display names may repeat. Group names are unique per server. An account object contains
`id` and `name`, for example `{"id":"u2","name":"Ada"}`. The account
ID establishes authorship within the server.

An article is immutable text in one group. A thread consists of one
root article and all its descendants. The root article's ID identifies
the thread. The object's own identifier is `id`. Compound identifiers
use the uppercase suffix `ID`, as in `threadID`. Each account has a separate read flag for each article.
A summary consists of the article metadata and the requesting account's
read flag. A cursor identifies a position in that account's stream
of summaries for one group. It cannot authenticate a request.
The server keeps no read flag for an anonymous reader. Its summaries
always show the article unread and its cursor belongs to no account.

A client **MUST** partition stored private state by server ID and account
ID, and group data by group ID within that partition. Data read
without a session from a public server goes in a partition of its own
for that server, apart from every account's.
Bind credentials to the enrolled transport, host, port and server ID.
A change requires explicit enrollment.

## Server mode

A logical server **MUST** have one immutable `mode`, either `private`
(the default) or `public`. Choose it before creating any groups.
All groups inherit it. The server **MUST NOT** accept overrides in
group creation or change mode under the same server ID, including on
restore. To change mode start a distinct empty server with new
credentials. Never migrate articles or accounts to public automatically.

Private servers **MUST NOT** exchange peer feeds. A public server
permits redistribution of every published article and attachment,
even if it has no peers today. A recipient can retain or relay copies.
A public server also lets anyone who can reach it read without an
account, as specified in (#anonymous). A private server permits no
anonymous reader access. Both modes require an account to post, mark
read or upload. Both apply identical
account, invitation and permission rules. Federation support is optional and
only public servers can advertise `federation-3`.

Check the mode before sending credentials, redeeming invitations,
uploading data or reading without a session.
Clients **MUST** pin it with the enrolled server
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

To begin a session the client sends `HELLO 0.4`. The success response is
200 with `serverID`, `mode` and a `versions` map. Require the `0.4` entry
and its `extensions` array of distinct strings. The only public
fields are `serverID`, `mode` and `versions`. The native `0.4` entry contains
only `extensions`. Ignore other versions and unknown extensions. Advertise only extensions usable on this
connection. Use only advertised extensions. The following JSON
object follows the 200 status and a space on the same line.

~~~
{"serverID":"s","mode":"private","versions":{"0.4":{"extensions":[]}}}
~~~

An empty array advertises a core-only listener. No group, account or
activity information is exposed. A `mode` of `public` is what tells
a client that the reading in (#anonymous) is available without a
session. No other field and no extension name announces it.
A missing or incorrect greeting,
unsupported version,
invalid discovery object or unexpected server ID requires the client
to stop before sending a token, invitation, cursor or publication.
Repeat discovery on each new connection.

## Authorization

After discovery the client is anonymous. `AUTH token` supplies one
session token with the bearer credentials syntax of Section 2.1 of [@!RFC6750]. Omit the
Bearer scheme name. The token contains at most 4096 ASCII octets.
An accepted AUTH returns 200 with the result of `ME`, including
`account`, `canCreateGroups` and `canInvite`. Check the account and expected
server before using saved data. An invalid session returns 401
`unauthorized` and closes the connection. A public server does the
same. It never serves a rejected token as an anonymous reader.

AUTH binds the token to subsequent commands on this connection.
The server **MUST** revalidate the session and current account
for every operation, including each access
check during a wait. An open connection cannot prolong access.
A second AUTH while authenticated yields 400 `invalid_request`
and closes the connection.

`JOIN object` is sent anonymously to redeem an invitation and create
an account. The 201 response contains `account`,
`token` and `expires`. The connection remains anonymous until AUTH succeeds.
JOIN on an authenticated connection never creates an account. It gets
409 `conflict` and leaves the invitation pending. A failed
authentication **MUST NOT** be retried as an anonymous join. Except for HELLO, JOIN and QUIT, operations
other than AUTH require a current session on a private server. A
public server also accepts the reading commands in (#anonymous)
without a session. AUTH can follow them on the same connection, as it
can follow JOIN.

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
For example, an unknown group produces this line.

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
| 400 | invalid_invite | Unknown, expired, used or withdrawn invitation |
| 401 | unauthorized | Unusable session, or no session where one is required |
| 403 | forbidden | Missing permission or group ownership |
| 404 | not_found | Missing resource |
| 409 | charter_changed | Stale charter revision |
| 409 | pin_limit | More than five pins |
| 409 | owner_limit | More than sixteen owners |
| 409 | conflict | Duplicate group name, conflicting article ID, a JOIN that carries a session, removing a group's last owner, or other defined conflict |
| 409 | reset | Invalid synchronization position |
| 409 | upload_required | Missing upload permission or size mismatch |
| 413 | too_large | Request or field exceeds its byte limit |
| 429 | rate_limited | Too many requests |
| 503 | unavailable | Temporary server failure |

For a well-formed command, first decide whether the caller is
authenticated or, on a public server, whether the command is open to
anonymous readers under (#anonymous). Do this before disclosing any
resource information. A caller without a session on a private server
gets 401 before any lookup.
Then check the caller's permission (`canInvite`, `canCreateGroups`
or group ownership) before looking up protected objects. A 404 means
only that the group, article, parent, file or other named object does
not exist. Use identical 404 bodies for every absent object. A rejected 4xx operation **MUST** leave
accounts, invitations, articles, and reading state unchanged.

After transport failure or a 5xx response, a write may already have
committed. Use (#retry) for publication and reconcile current state
before repeating other writes. Back off after repeated temporary
failures. A failed group listing provides
no evidence that a group is gone.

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
For an unknown group return 404 before reporting a stale
cursor. A well-formed cursor bound to another server, account or
group gets 409 `reset`. On a public server an account's cursor sent
without a session and an anonymous cursor sent with a session get the
same 409. Clear that view and request a fresh
snapshot. After a 401, never replay a pending publication
without explicit author approval.

# Commands {#commands}

The following tables give the core commands after discovery. See
(#attachments) for UPLOAD and DOWNLOAD and (#profiles) for FINGER
and PLAN. See (#charters) for CHARTER, PIN, UNPIN, OWNER and
DISOWN. These commands are optional.
Arguments below are placeholders. Use the core identifiers and
constraints. `g` is a local group ID, `u` an account ID, `i` an
invitation ID, `id`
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
| JOIN object | Redeem an invitation | 201 |
| GROUPS | List all groups | 200 |
| CREATE object | Create a group | 201 |
| INVITE | Issue an invitation | 201 |
| INVITES | List pending invitations | 200 |
| UNINVITE i | Withdraw an invitation | 204 |
| QUIT | Close this connection | 205 |

JOIN is sent without a session. On a public server GROUPS needs no
session either. ME, LOGOUT, CREATE, INVITE, INVITES and UNINVITE
always need one.

For example, `CREATE {"name":"local.garden"}` creates a
group. `INVITE` takes no argument and returns a single-use secret
that admits one person to the server. The invitation carries no transport-specific
authority. The invitee must have an independently trusted endpoint
for the issuing server.

## Articles and synchronization

| Command | Core operation | Success |
|---|---|---|
| SYNC g | Initial empty query | 200 |
| SYNC g object | Request a page | 200 |
| ARTICLE g id | Retrieve a full article | 200 |
| POST g id object | Publish or retry | 201 or 200 |
| READ g id true | Mark read | 204 |
| READ g id false | Mark unread | 204 |

On a public server SYNC and ARTICLE need no session. POST and READ
always need one. The full rule is in (#anonymous).

`SYNC g` is shorthand for `SYNC g {}`. To continue with a smaller
page use, for example, `SYNC g7 {"since":"C1","limit":2}`.
Use the ordinary snapshot, paging and reset rules. A cursor is bound
to the server, account and group. An anonymous reader's cursor is
bound to the server and group only. A cursor is independent of
the connection, session and transport. A reader using a different enrolled
endpoint must verify the same server and account before
resuming saved work.

# Accounts and server access

## Sessions

The operator provisions the first account, with permission to create
groups and to invite, and an initial session locally. The interface for
local administration is implementation-defined. The operator **MUST** be able to issue
another session for an existing account, revoke any session, disable and
re-enable any account, and grant or withdraw each permission. No public
signup, email service or global account is required. Sessions expire at a server-selected time. Disabling an
account invalidates all its sessions. Re-enabling it cannot revive
them. Authenticate every request that carries or needs a session,
including on a reused connection.

`ME` returns 200 with the authenticated account and two required
booleans. `canCreateGroups` permits CREATE. `canInvite` permits
INVITE, INVITES and UNINVITE. The first account has both
permissions. An account created by JOIN has neither. Only the
operator grants or withdraws them.

```json
{
  "account": {"id":"u1","name":"Nathan"},
  "canCreateGroups": true, "canInvite": true
}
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
Group names **MUST** be unique across the server. Check creation permission before testing the
name. Atomically reject a duplicate with 409 `conflict`. A dot confers no permissions. Retain IDs across renames.

Return 201 with the group's ID and name. A group view contains
exactly these two fields. There is no operation to delete a group.

```json
{"id":"g7","name":"local.garden"}
```

`GROUPS` returns 200 with a `groups` array containing one such
object for every group on the server, in any order.
Return the entire list in one response, including `{"groups":[]}`
when the server has no groups. A new group appears to every reader
without notice.

Every group operation is open to every authenticated, enabled
account. In every group an account can read the whole retained
history, including articles published before the account was
created, set its own read flags, and publish articles and replies.
There is no per-group grant or removal. On a public server the
reading operations are also open without a session, as (#anonymous)
specifies. On a group operation, 404
means only that the group or an object named in it does not exist.
Permission to create groups or to invite confers no other right.

## Invitations and redemption

An invitation admits one person to the server. An account with
`canInvite` sends `INVITE` without an argument. Return 403 without
that permission.
Create a pending invitation and return 201.

```json
{
  "id": "i1", "invite": "INVITE",
  "expires": "2026-12-14T18:00:00Z"
}
```

Return the secret only in this response. It names no group and no
permission. The inviter privately conveys
the secret and trusted endpoint to the recipient. The server
**MUST** impose a finite lifetime and limit attempts to redeem the secret.
Possession suffices to claim the invitation. A pending invitation
stops working when its issuer is disabled or loses `canInvite`.
Restoring the issuer does not restore it.

`INVITES` requires `canInvite`. Return 200 with an `invitations`
array containing every pending invitation from any inviter, in any
order. An invitation is pending until it is redeemed, expires or is
withdrawn. Each entry contains the invitation `id`, the issuing
account as `invitedBy`, and `expires`. Never include the secret.

```json
{
  "invitations": [
    {"id":"i2","invitedBy":{"id":"u1","name":"Nathan"},
     "expires":"2026-12-14T18:00:00Z"}
  ]
}
```

`UNINVITE i` requires `canInvite` and withdraws a pending
invitation. Any account that can invite may withdraw any pending
invitation. Return 204 on withdrawal and 404 for an unknown,
redeemed, expired, or withdrawn ID.

After discovery, the recipient sends `JOIN object` to the issuing
server without a session. The body is
`{"invite":"INVITE","name":"Ada"}`. The display name occupies 1 to
128 UTF-8 octets, contains a non-whitespace character, and excludes
ASCII controls and DEL. Create an account with neither
permission. Return 201 with the account, token, and expiry.

```json
{
  "account": {"id":"u2","name":"Ada"},
  "token": "ADA", "expires": "2027-01-12T18:00:00Z"
}
```

The server **MUST** validate the secret and expiry, create the
account and its first session, and consume the invitation
atomically. Only one concurrent redemption can succeed. Return 400
`invalid_invite` for an unknown, expired, withdrawn, consumed, or
otherwise unusable invitation. Only an anonymous client can redeem an invitation. A JOIN
that carries a valid session gets 409 `conflict`. Leave that invitation pending.
Never create a second account for that caller or merge accounts
silently. Invalid supplied credentials **MUST** yield 401 even when
the invitation is valid. If the
outcome is uncertain, seek operator assistance before creating another
account.

## Reading without an account {#anonymous}

On a public server anyone who can reach the server can read without
an account. A caller is anonymous when its connection has no session
bound by AUTH. After HELLO a public server **MUST** accept the
following commands from an anonymous reader, with the options and
result shapes an account gets.

| Command | Scope |
|---|---|
| GROUPS | The complete list |
| SYNC g, SYNC g object | `since`, `limit` and, with `sync-wait-1`, `wait` |
| ARTICLE g id | Any article |
| DOWNLOAD g id hash | With `attachments-3` |
| CHARTER g | With `charter-2`, the whole record including owners |
| FINGER g u | With `profiles-1`, only a profile whose `redistribute` is true |

An extension command is open only when the listener advertises that
extension. For any other profile an anonymous `FINGER g u` returns
the same 404 `not_found` as for an unknown one.

Every other command sent without a session **MUST** get 401
`unauthorized`, on public and private servers alike. These are ME,
LOGOUT, CREATE, INVITE, INVITES, UNINVITE, POST, READ, UPLOAD, CHARTER
with an object, PIN, UNPIN, OWNER, DISOWN, FINGER without arguments
and PLAN. HELLO, JOIN and QUIT are unchanged. A private server
**MUST** also answer the commands in the table with 401 when they
arrive without a session. AUTH can follow anonymous reading on the
same connection, as it can follow JOIN. A 401 still closes the
connection.

A token that is invalid, expired, revoked or belongs to a disabled
account gets 401, at AUTH and on any later command of a connection
bound to it. A server **MUST NOT** treat a caller that supplied such
a token as anonymous.

Decide first whether the caller is authenticated or, on a public
server, whether the command is open to anonymous readers. An
anonymous caller on a private server **MUST** get 401 before any
lookup, so that nothing reveals whether a group or article exists.
After that the ordinary rules apply: 400 for malformed input, 404 for
an unknown group, article or file and 409 `reset` for a bad cursor.

The server keeps no state for an anonymous reader. Shapes do not
change. Every article and summary still carries the `reader` object,
which for an anonymous reader **MUST** be `{"read":false}`. The
anonymous stream of a group contains publications only. Deliver each
article once, in publication order, and never a flag transition. The
snapshot and paging rules of (#sync) apply. An anonymous cursor is
bound to the server and the group and to no account. On a public
server an account's cursor presented without a session, and an
anonymous cursor presented with a session, **MUST** get 409 `reset`.

A client **MUST** check that the discovered mode is `public` before
reading anonymously. Keep an anonymous cache separate from any
account's cache on the same server. A client can keep its own read
marks for anonymous reading locally. They never reach the server. A
person who later joins starts the account with the server's read
state, where everything is unread except the account's own posts.
Never upload local anonymous read marks automatically.

## Losing access {#revocation}

The operator disables an account to end its sessions, its posting and
its use of personal read state at once.
Every later request with one of its sessions gets 401
`unauthorized` on every transport, including a request that is
waiting for changes. `LOGOUT` or an operator revoking one session
ends only that device's session.

On a private server a person without a valid session has no access.
On a public server that person can still read anonymously, like
anyone else, as (#anonymous) allows. This holds after an account is
disabled and after a session expires or is revoked.

Revocation **MUST** take effect across all affected sessions before the server
acknowledges success. Order competing writes and revocation atomically.
A write **MUST NOT** commit for a revoked session or a disabled account. Recheck authorization
when preparing each response, including retries, subsequent pages,
and responses to outstanding waits. A request that began with a
session never completes as an anonymous one.

A disabled account keeps its ID, published articles, read flags and
cursors. Re-enabling it does not revive old tokens. The operator
issues a new session, and a saved cursor then continues. The
server cannot recall a response already sent or a copy already saved.

On 401 a client **MUST** stop authenticated work until enrolled
again. Never replay queued writes automatically. On a public server
the client can go on reading without a session, with a cache and
cursors kept apart from the account's. When a group
disappears from a complete `GROUPS` list or answers 404, drop that
group's view, cache and cursor.

# Articles and threads

## Publishing

The client generates a fresh random UUID version 4 [@!RFC9562] in
lowercase canonical text form. Save this ID and the submission before
transmission. Any account can send `POST g id object`.
Choose one of these forms. An optional attachment list
is defined in (#attachments).

On a public server the client **MUST** explain redistribution and
obtain explicit agreement before a post or its uploads. Include
`"redistribute":true` in every public POST object, including replies
and exact retries. The server **MUST** reject omissions, non-true
values and use of this field on a private server with 400
`invalid_request`. This acknowledges the server's policy and cannot
change it. Keep the acknowledgement with the saved request. Anyone
who can reach a public server can also read the post without an
account.

The examples below use a private server. For a root article, supply a
subject and a body.

```json
{
  "subject": "When should we meet?",
  "body": "I can bring seedlings."
}
```

For a reply, supply the direct parent ID and a body.

```json
{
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
Set the author's read flag to true. The article starts unread for
every other account, including accounts created later.
Return 201 with the submitted ID, for example
`{"id":"c96d920a-9a48-4280-a046-532be1328177"}`.

## Retrying publication {#retry}

After an uncertain result, repeat the POST with the saved ID and
submission. Check the session and account first. The server **MUST** serialize
all submissions for a given group and ID.

* If the ID is absent, process a new publication.
* If the authenticated account and decoded submission match the
  original, return 200 with the same ID. Preserve time and flags and
  emit no new change.
* Otherwise return 409 `conflict` without modifying the article.

Compare decoded strings exactly. Ignore object key order and JSON
formatting whitespace. Include the parent of a reply and any ordered
attachment list in the comparison. Do not search other groups. A
client generates globally unique IDs but always addresses an article
within its group.

## Retrieval and read state

`ARTICLE g id` returns 200 with a reader view or
404 for an absent article. This example shows the view of an account
other than the author.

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
Only `reader.read` varies by account. For an anonymous reader on a
public server it is always false. A summary omits only
`article.body`. ARTICLE never marks an article read or advances a cursor.
When filling a cache, store the immutable body without replacing
newer synchronized flags.

An account sets its own flag with `READ g id true` or clears it
with `READ g id false`. Use the literal lowercase boolean.
The flag belongs to the requesting account. Return 204 or, for an absent article, 404. The last
committed value wins across devices. A transition yields one change for
this account alone. Repeating the current value succeeds silently.
READ always needs a session. Without one it gets 401 on either mode.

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
hyphens, or underscores. Bind it to the server, account, and
group. It stays valid across sessions and devices of the same
account, including after the account is disabled and re-enabled. On a
public server bind an anonymous reader's cursor to the server and
group and to no account, as in (#anonymous).
Advancing a device cannot consume a position
held by another device. Synchronization never changes a read flag.

## Server behavior

1. With no cursor, fix a snapshot at a committed boundary. Across
   its pages deliver each article present at that boundary once,
   with its flag at that boundary, in publication order with parents
   first. For an account created later, existing articles start
   unread.
2. With a cursor, finish any remaining snapshot pages. Then deliver
   article creations and this account's flag transitions after the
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
5. Keep other accounts' flag changes and other groups out of
   the stream. Their activity alone **MUST NOT** alter a quiet cursor,
   trigger a reset, or expose a global sequence counter.
6. For an anonymous reader on a public server, deliver publications
   only. Each article appears once, in publication order, with
   `reader.read` false. There is never a flag transition. The
   snapshot, paging and replay rules above apply unchanged.

For example, at the snapshot boundary articles A and B are unread.
A client requests one item and receives A. A second device marks B
read and publishes C. The next snapshot page still shows B unread.
Subsequent pages show B read and then C. Coalescing the two entries
for B would change the meaning of a saved snapshot cursor.

## Reader behavior and recovery

On reconnect, verify the server and account, then reconcile the
complete group list before showing synchronized results. Refresh the
list periodically while connected, since new groups appear without
notice. For each new group, start
with an empty index. For a known group, use its saved cursor.
A reader without a session on a public server verifies the server ID
and mode instead of an account. It keeps its index, bodies and
cursors apart from any account's.

Apply each page in order, replacing summaries by `article.id` while
retaining downloaded bodies for this group. Persist the page
and its cursor atomically. Never advance a cursor after an interrupted
or invalid response. Serialize page application for a group and
discard stale responses after a superseding request, loss of access, or
account change. A successful write does not move a cursor.

While `more` is true, immediately request the next page with `cursor`
as `since`. Otherwise, keep that cursor and synchronize again later.
Handle failures as follows.

* Return 400 `invalid_request` for a malformed cursor. For a
  well-formed but expired, unrecognized, or
  misbound cursor, return 409 `reset`. Discard the cursor and rebuild
  the index from an empty view. Keep private unsent work separate.
  Servers removing articles under a retention policy **MUST** invalidate
  positions that could leave stale entries in a reader's index.
* A group absent from a complete list, or 404 on synchronization,
  is gone. Stop requesting the group and drop its view,
  cached summaries, bodies, and cursor. The server checks that the
  group exists before it checks the cursor, so a request for an
  unknown group gets 404 even with a
  stale cursor.
* On 401, stop authenticated work until enrolled again. Verify the
  server and account before resuming. Keep saved cursors, which stay
  valid for the same account. Do not send them without a session.
  On a timeout, temporary
  failure, or malformed response, retain the last complete local page
  and retry from its saved cursor.

Before replaying offline writes, verify the enrolled endpoint, server ID,
account ID, and group ID against the saved destination.
If any value changed, require a fresh decision by the author. A new
session after a 401 **MUST NOT** release queued work automatically.

# Optional extensions

## Attachments {#attachments}

A server offering attachments advertises `attachments-3`. A client
that cannot send the selected files **MUST** inform the author before
submission and **MUST NOT** silently omit files. A core-only reader can
ignore the extra response field and still render the article text.

| Command | Core operation | Success |
|---|---|---|
| UPLOAD g hash n | Stage one file | 204 |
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
upload or article descriptor. Never record an upload permission for an incomplete
upload. A download requires that exact article to reference the
digest. It also requires a current session, except from an anonymous
reader on a public server.

Any account can upload. UPLOAD always needs a session.
The uploader computes SHA-256 [@!RFC6234] over the exact file
octets and sends `UPLOAD g hash n`.
The digest is
64 lowercase hexadecimal characters. Return 413 for excess size
or 400 `invalid_request` for a digest mismatch.

After verifying the digest, record permission for this account to
attach those bytes in that group. Return 204 for both new and repeated uploads.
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

For a new publication, verify every reference, size, and the
author's upload permission before committing. On missing data, a size mismatch, or
bytes this account did not upload to this group, return 409 `upload_required` and create no article.
The client may repeat the upload and retry using the original ID.
An identical retry of an accepted article needs no new upload.
Include the ordered metadata in `article.attachments` in summaries
and full articles.
Omit the array when empty. Retain referenced bytes while downloads are
offered. Unreferenced uploads may be collected. Disabling an account
cancels its pending upload permissions.

To retrieve a file, send
`DOWNLOAD g id hash`.
Any account can download a file referenced by that exact article. On
a public server so can an anonymous reader.
Return 404 without a matching reference on this article. On integrity failure return 503 `unavailable`.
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
missing a commit. Only changes in this account's stream for the group can yield
a nonempty page. Recheck authorization and cursor validity before
replying, including at timeout. Apply the ordinary 401, 404, and
409 rules. A wait still pending when its session is revoked or its
account is disabled yields 401. It never continues as an anonymous
wait. On a public server an anonymous reader can wait in the same way
with an anonymous cursor. Only a publication in the group ends that
wait early. Release resources on disconnect.

Return a normal synchronization page. A quiet timeout has empty
`changes`, the unchanged `cursor`, and `more` false. Apply and
persist each page as in (#sync). Drain further pages without waiting.
On interruption, reconnect and resume from the last locally committed
cursor. A wait covers one group. Refresh the group list separately.

## Personal profiles {#profiles}

The optional `profiles-1` extension lets a reader look up the
current personal note (plan) and picture of a participant. It does
not require attachment support. Use these commands only when
advertised. They need a session, except that an anonymous reader on a
public server can send `FINGER g u`.

* `FINGER` returns the authenticated account's own profile.
* `FINGER g u` takes a local group ID and the author ID shown on
  articles in that group. The group matters for imported
  authors on a public server. For a local account, the group must
  exist and the account must be enabled. For an imported author,
  require an article by that author in that group and a verified, available
  public profile bound to its origin and group alias. Return the
  same 404 `not_found` for every absent or unavailable target.
  For an anonymous reader on a public server, also require the
  profile's `redistribute` to be true. Any other profile is
  unavailable to that reader.
  Do not forward the reader's query or provide a directory.
* `PLAN object` atomically replaces only the caller's own profile.
  Every account can use it. Omitting a field removes it.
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
  means local sharing only, with this server's accounts and with no
  anonymous reader. Reject invalid fields or combinations
  with 400 `invalid_request`.

Profile publication is independent of article consent. Before
setting `redistribute`, obtain explicit consent to redistribute
this entire replacement, including image metadata, through all
current and future public feeds where the account authors an
article. Such a profile can also be read without an account on its
own server. Identical content can link group aliases. Withdrawal
cannot recall retained copies. A private server **MUST NOT** share
profiles with peers. Never derive profile data from login activity,
contact records, group lists or reading state.

Display the plan as untrusted text. Never fetch embedded links
automatically. Profile updates **MUST NOT** mutate articles, advance
article cursors, mark articles read or create alerts. Refresh on
lookup. Scope cached views to the authenticated account, server,
group and local author. Drop affected views on access
loss. If unavailable, retain article attribution alone.

## Group charters, owners and pins {#charters}

The optional `charter-2` extension gives each group one or more
owners, who describe the group
and highlight discussions on either server mode. Advertise this
extension independently of `profiles-1`. It adds six commands
without changing GROUPS, articles or SYNC.

* `CHARTER g` reads the local group record.
* `CHARTER g object` updates selected fields and can reorder pins.
* `PIN g id` appends a thread to the local ordered list.
* `UNPIN g id` removes a thread from that list.
* `OWNER g u` appends an account to the group's owners.
* `DISOWN g u` removes an account from the group's owners.

Check authorization on every operation. Return 404 for an unknown
group. Any account can read. On a public server an anonymous reader
can read too and gets the whole record, including owners. The last
five commands always need a session. For them
require an owner of that group or return 403 before looking up any
article or account. Ownership of one group conveys nothing in another.
Serialize writes with access checks and other changes to this
record. On success return 200 and the entire resulting record.

A new group's record contains the group `id`, dotted `name`,
integer `revision` zero, an `owners` array holding only the account
that created the group, and an empty `pinnedThreads` array. Always
return these five fields. Omit unset optional fields. For example:

~~~ json
{"id":"g7","name":"local.garden","revision":1,
 "title":"Seed exchange",
 "owners":[{"id":"u1","name":"Nathan"}],"pinnedThreads":[]}
~~~

A CHARTER write **MUST** supply the last observed `revision` and
one or more fields below. Preserve omitted fields. Clear a text
field or icon with JSON null. Replace the whole array to reorder
pins or supply an empty array to clear them. A CHARTER write cannot
set `owners`. Reject that field like any other unknown field.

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
pin preserves its position, including at capacity. UNPIN of an
existing unpinned root succeeds without a change.

The `owners` field is an ordered array of 1 to 16 distinct account
objects, oldest grant first. OWNER and DISOWN operate atomically on
the current list without a revision argument. OWNER appends account
`u`. Return 404 if `u` is not an enabled account on this server and
409 `owner_limit` for a seventeenth owner. DISOWN removes account
`u`. An owner can remove any owner, including themselves, while
another remains. Removing the last owner gets 409 `conflict`.
Repeating either command without an intervening change succeeds and
preserves order and revision. DISOWN of an account that is not an
owner likewise succeeds without a change.

Disabling an account leaves it in owner lists. The operator **MUST**
be able to add or remove a group owner locally.

In the following example the record has reached revision 3. An owner
adds a second owner and then removes that account. Lines are wrapped
for display.

~~~
C: OWNER g7 u2
S: 200 {"id":"g7","name":"local.garden","revision":4,
        "title":"Seed exchange",
        "owners":[{"id":"u1","name":"Nathan"},
                  {"id":"u2","name":"Ada"}],
        "pinnedThreads":[]}
C: DISOWN g7 u2
S: 200 {"id":"g7","name":"local.garden","revision":5,
        "title":"Seed exchange",
        "owners":[{"id":"u1","name":"Nathan"}],
        "pinnedThreads":[]}
~~~

Require each specified root to exist in this group or return
404. Reject replies, duplicate array entries, invalid images and
other malformed fields with 400 `invalid_request`. Return 409
`pin_limit` for more than five pins. Failed operations leave the
record unchanged. Advance the revision by one per actual change,
including an owner change, a rename or removal of a pin whose root becomes
unavailable. The maximum is 9007199254740991. Reject writes that
would overflow with 409 `conflict`. Never list unavailable
roots.

Treat fields as untrusted content. Display text literally. Keep
the dotted name visible. Never load remote images automatically.
Image metadata can identify the uploader. Refresh when opening
the group. Scope cached records to server, account and
group. Discard affected records on access loss or reset.

A group inbox SHOULD show pinned roots once, in order above
ordinary threads, even when read. Readers can collapse the section
locally and skip unavailable roots pending synchronization.
Changes to charters, pins or owners **MUST NOT** alter articles, read
flags, saved items, synchronization positions or alerts. An owner
change produces no synchronization event. These
records, including owner lists, **MUST NOT** be exchanged with peers.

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
of [@!RFC6750]. An intercepted invitation permits account creation
and, with it, posting in every group on the server. On a private
server it also opens every group to reading. Convey it only
through a private channel.

A private server is the access boundary. Every enabled account can read
and post in every group. Admit only people who may see all of it. A
discussion for a different audience needs a separate server. An
account with `canInvite` can admit others to the whole server, so the
operator should grant that permission sparingly. Group ownership
covers only that group's charter record.

A public server has no reading boundary. Public means two things.
Published articles and files may be redistributed, and anyone who can
reach the server can read them without an account, as (#anonymous)
specifies. An account, and so an invitation, is needed only to post,
mark read, upload and use the other commands that need a session.
Disabling an account on a public server ends its sessions, its
posting and its personal read state. That person can still read
anonymously, like anyone else. The same is true of an expired or
revoked session. On a private server disabling an account still ends
all of its access.

A server never falls back to anonymous access for a token it rejects.
A client that sent a token needs to learn that the session is gone. An
operator of a public server should rate-limit anonymous requests,
including waiting SYNC, and may restrict who can reach the listener
with network controls. Those controls are outside this protocol.

Deny access by default. Check permissions for every operation and
every page, including after a retry. An authenticated account, or an
anonymous reader on a public server, might
probe guessed IDs, expired cursors, or known digests. The order of
checks and uniform error bodies reduce these disclosures. A caller
without a session on a private server learns nothing, because the 401
comes before any lookup. Timing and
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
Every account can read every group on the server, including history
published before the account was created. Group names, owner lists
and the profiles of enabled accounts are visible to every account.
An account that can invite sees who issued each pending invitation.
Any reader can retain or forward a copy. Disabling an account limits subsequent
server access. A disconnected device can continue to show its last
local copy until it learns that access has ended.

On a private server the server is the privacy boundary. A public
server has no reading boundary. Anyone who can reach it can read
without an account. That includes group names, articles, attached
files, each group's charter with its owners' names, author names and
IDs on articles, and profiles whose owner allowed redistribution.
Profiles without that consent, pending invitations and every read
flag stay closed to anonymous readers. Disabling an account on a
public server ends its sessions, its posting and its personal read
state. It does not stop that person from reading anonymously.

The server keeps no reading state for an anonymous reader. A client
that reads anonymously keeps that cache separate from any account's
cache on the same server. Its local read marks never reach the
server. A person who later joins starts with the server's read state.
Never upload local anonymous read marks automatically.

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
remain private to the account even when another account or an
anonymous reader is waiting.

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
inviter and the invited person. Run the core cases with all extensions
disabled, then repeat with each supported extension. The following
outcomes are observable without access to the server's database.

1. Join a server with a single-use invitation. Race two redemptions.
   Exactly one succeeds. The new account lists every group and reads
   history published before it joined. A JOIN that carries a session
   gets 409 and leaves the invitation pending. Race two authorized creations of a new name.
   Expect one 201 and one 409. On another server that name is available.
2. Drop the response to a committed publication. Retry the identical
   request, then change just the body and retry again. Expect 200,
   then 409, with one creation in the reader's index.
3. Page a snapshot one entry at a time. Change a flag on a second
   device and publish between pages. Interrupt and replay a page.
   The final index agrees with a fresh snapshot. The other account
   sees no event or cursor movement for the private flag transition.
4. Disable the invited account, then reuse a saved cursor and a known article
   ID with its session. Both requests yield 401.
   Re-enable the account and issue a new
   session. The old token still yields 401. With the new session the
   saved cursor continues and an unsent reply
   stays private until the author decides.
5. Where supported, disable the account while a wait is outstanding. A wait
   still pending at that moment yields 401. A known attachment digest
   on the same article cannot restore download access for that
   session, or on a private server for a caller without one.
6. Where hybrid policy is available, verify full and resumed handshakes
   with independent TLS stacks. A classical-only peer cannot complete
   the connection under the strict policy.
7. Where group charters are supported, pin a read thread and
   verify that it stays read without cursor movement. Have two
   owners reorder the pins at the same revision. One update
   succeeds and the other receives 409 `charter_changed`. An account
   that is not an owner gets 403 for any change. Removing the last
   owner gets 409 `conflict`.
8. On a public server, send no AUTH. List the groups, page a
   snapshot, fetch an article and, where supported, a file, a charter
   and a redistributable profile. Every `reader.read` is false. Have
   an account mark an article read and publish a reply. The anonymous
   stream shows only the reply. READ, POST and ME yield 401. An
   account's cursor without a session and the anonymous cursor with a
   session both yield 409 `reset`. An invalid token yields 401, never
   an anonymous result. Disable an account. Its token yields 401 and
   a connection without AUTH still reads. Repeat the anonymous
   requests on a private server. Each yields 401, for known and
   unknown groups alike.

Record peer versions, permissions, enabled extensions, results, and any
assumptions needed to implement missing rules. Identify skipped cases
separately. Investigate any release of new data to a disabled account's
session, any read without a session on a private server, lost
change, or duplicate publication before wider deployment. Review
the deployment layout, snapshot costs, and recovery behavior with the
implementers before proposing another version.

# Implementation Status

This section follows [@RFC7942] and should be removed before RFC
publication. The HEAT development server and reader in Go
(<https://github.com/hungryfoolishwork/heat>) and the Python
conformance client (<https://github.com/hungryfoolishwork/nntp3>)
target wire version 0.4. Independent server tests remain outstanding.

{backmatter}

# Example of a disabled account during synchronization

In this example Ada's reader has already authenticated to the private
server s1.
The symbols C and S label directions and are not part of the line.

~~~
C: SYNC g7 {"since":"C1","wait":15}
S: 401 {"error":"unauthorized"}
~~~

The operator disabled the account during the wait. The server closes
the connection. The reader stops authenticated work, keeps its cursor
and isolates pending work. The operator later re-enables the account
and supplies a new session through a trusted channel. The old token
still gets 401. On a new connection, after discovery, the saved
cursor continues.

~~~
C: AUTH ADA2
S: 200 {"account":{"id":"u2","name":"Ada"},
        "canCreateGroups":false,"canInvite":false}
C: SYNC g7 {"since":"C1"}
S: 200 {"changes":[],"cursor":"C1","more":false}
C: QUIT
S: 205 Goodbye
~~~

The AUTH response is wrapped for display. Nothing was published
while the account was disabled, so the page is empty and the cursor
is unchanged. A public server gives the same answers to these tokens.
While disabled, Ada could still read there without AUTH, but not with
cursor C1, which belongs to her account.

# Example of reading without an account

Server s9 is public. The reader below has no account. After the
greeting it sends no AUTH. Responses are wrapped for display.

~~~
C: HELLO 0.4
S: 200 {"serverID":"s9","mode":"public",
        "versions":{"0.4":{"extensions":[]}}}
C: GROUPS
S: 200 {"groups":[{"id":"g3","name":"local.garden"}]}
C: SYNC g3
S: 200 {"changes":[{"article":{
            "id":"c96d920a-9a48-4280-a046-532be1328177",
            "threadID":"c96d920a-9a48-4280-a046-532be1328177",
            "parentID":null,
            "subject":"When should we meet?",
            "author":{"id":"u1","name":"Nathan"},
            "publishedAt":"2026-12-14T10:00:00Z",
            "originServerID":"s9"},
          "reader":{"read":false}}],
        "cursor":"P1","more":false}
C: READ g3 c96d920a-9a48-4280-a046-532be1328177 true
S: 401 {"error":"unauthorized"}
~~~

The summary has its usual shape. It carries `originServerID` because
the server is public, and a `reader` object that is always unread.
Cursor P1 is bound to the server and group and to no account. READ
needs a session, so the server answers 401 and closes the connection.
The reader can reconnect and continue from P1 without a session. On a
private server the GROUPS command would already get 401.
