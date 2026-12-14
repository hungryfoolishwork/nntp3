%%%
title = "A Line Protocol over TLS for NNTP 3.0 Readers"
abbrev = "NNTP 3.0 Line Protocol"
ipr = "trust200902"
date = 2026-12-14T00:00:00Z
area = "Applications and Real-Time"
keyword = ["Netnews", "TCP", "TLS"]
tocDepth = 2
sortRefs = true

[seriesInfo]
name = "Internet-Draft"
value = "draft-borror-nntp3-native-00"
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

This document defines an experimental command protocol for reading
and publishing articles on an NNTP 3.0 server over a dedicated TLS
connection. A reader sends one line at a time and receives a numeric
status and, where required, a JSON object or a counted sequence of
octets. An operator can offer this interface alongside HTTPS. The
experiment tests whether independent readers can use either interface
to participate in the same private groups, retry a publication across
transports and observe the same access revocations.

{mainmatter}

# Introduction

A mobile reader publishes an article over HTTPS. A terminal reader
follows the conversation over a persistent TCP connection. Both
devices need the same account, memberships, articles and read flags.
The server must honor a membership withdrawal immediately on both
connections, including one opened before the withdrawal.

This document specifies an optional reader transport for wire version
0.2 of [@!I-D.borror-nntp3#01], called the core. It defines a separate
listener with its own framing and authentication exchange. The core
HTTPS service remains required and unchanged. Core clients ignore
this additional listener. The line protocol is independently
provisioned. No discovery field, port assignment or change to a
core server is needed to continue using HTTPS alone.

The commands recall the interactive style of [@RFC3977]. This
protocol does not use that specification's wire format, VERSION
capability, selected group, article numbers or multiline dot quoting.
It cannot connect to a traditional NNTP service. The commands here
apply only to private reader operations. Server peering and shared
groups require separate specifications.

## Requirements and scope

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT",
"SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and
"OPTIONAL" in this document are to be interpreted as described in
BCP 14 [@!RFC2119] [@!RFC8174] when, and only when, they appear in
all capitals, as shown here.

A server offering this transport **MUST** implement all the mapped
core operations. Readers implement the operations they use. Except
for transport, framing, size limits and presentation of credentials
specified here, each mapping inherits its core operation's inputs,
validation, permissions, result fields, error pairs, atomicity,
retry behavior and effects on reader state. HTTP headers, URIs and
status lines are absent from the line protocol.

# Connection and session {#session}

## Provisioning

The operator provides the hostname or IP address, the TCP port and
the certificate trust configuration. No default port is defined.
The two endpoints for a board can be hosted on different machines.
Provision each endpoint explicitly. A server ID in an anonymous
response cannot authorize sending a secret to a different endpoint.

Use TCP with TLS 1.3 [@!RFC9846] or later from the first octet.
Support TLS 1.3. Verify the chain and the intended server identity
[@!RFC9525] before reading the greeting. Apply the core TLS policy,
including its prohibition of early data. When hybrid key agreement
is required, apply the core X25519MLKEM768 policy [@!RFC10024] before
any application data on every connection. A client **MUST NOT**
probe in cleartext, negotiate a TLS upgrade inside the protocol or
fall back automatically to a different transport after any failure.

## Opening exchange

After the handshake, the server sends the exact greeting below.

~~~
200 NNTP3 ready
~~~

The first client command is `HELLO 0.2`. The success response is
200 with `serverID` and a `versions` map. Require the `0.2` entry
and its `extensions` array. Omit the HTTPS `basePath`. Advertise
only extensions usable on this connection. For example,
a server supporting live updates can reply as follows.

~~~
200 {"serverID":"s","versions":{"0.2":{"extensions":[]}}}
~~~

An empty array advertises a core-only listener. No group, account or
activity information is exposed. A missing or incorrect greeting, unsupported version,
invalid discovery object or unexpected server ID requires the client
to stop before sending a token, invitation, cursor or publication.
Repeat discovery on each new connection.

## Authorization

After discovery the client is anonymous. `AUTH token` supplies one
session token with the core bearer syntax [@!RFC6750]. Omit the
Bearer scheme name. The token contains at most 4096 ASCII octets.
An accepted AUTH returns 200 with the result of `ME`, including
`account` and `canCreateGroups`. Check the account and expected
server before using saved data. An invalid session returns 401
`unauthorized` and closes the connection.

AUTH binds the token to subsequent commands on this connection.
The server **MUST** revalidate the session, current account and
applicable membership for every operation, including each access
check during a wait. An open connection cannot prolong a grant.
A second AUTH while authenticated is a protocol error.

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

Use the core JSON rules [@!RFC8259]. Reject duplicate property names,
invalid Unicode and unknown request fields. A JSON argument can use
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

# Commands {#commands}

The following tables give the complete command set after discovery.
Arguments below are placeholders. Use the core identifiers and
constraints. `g` is a local group ID, `m` a membership ID, `id`
a lowercase canonical article UUIDv4, `cursor` an opaque reader
position, `hash` a lowercase SHA-256 digest and `n` an octet count.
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
| CREATE object | Create a private group | 201 |
| MEMBERS g | List memberships | 200 |
| INVITE g object | Invite a reader or writer | 201 |
| REMOVE g m | Withdraw a grant | 204 |
| QUIT | Close this connection | 205 |

For example, `CREATE {"name":"local.garden"}` creates a private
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

POST maps to the core idempotent article PUT. The client chooses
the article ID before sending any bytes. Include `membershipID`. Supply either `subject`
and `body` for a root, or `parentID` and `body` for a reply. Include
any negotiated file descriptors. Save the ID and complete submission
before sending. A retry after an uncertain outcome, including one
through the other endpoint, produces no second article. A conflicting
reuse of the ID returns 409 `conflict`. ARTICLE leaves the caller's
read flag unchanged. READ supplies a literal lowercase JSON boolean
as its last argument.

For READ and UPLOAD, `m` is the caller's intended membership ID.
Check it under the same rules as `membershipID` on POST. After
readmission, a stale write yields 409 `membership_changed`.

If HELLO advertised `sync-wait-1`, a reader can send
`SYNC g7 {"since":"C1","wait":15}`. Use the ordinary SYNC result
and cursor rules, including on a quiet timeout. If the connection
drops, discover, authenticate and synchronize again from the last
committed position. Reconcile memberships before applying results.

## Attachments {#attachments}

Use the following commands only when HELLO advertises `attachments-2`.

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

# Errors and recovery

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

# Security Considerations

Use dedicated line protocol and HTTPS listeners. Do not infer protocols by
inspecting the first bytes of untrusted traffic. Apply the same
credential attempt limits and authorization to both. Check the
complete command grammar and all variable arguments before building
a resource key. Do not interpolate untrusted text into command lines.
Limit idle time, frame size, simultaneous connections and outstanding
waits. A blocked peer must not hold a storage lock.

Bind each saved credential to the explicitly enrolled transport,
host and port. A matching server ID alone never permits credential
forwarding. Require independent enrollment before switching. Refuse
silent downgrade, including when the requested hybrid TLS policy
cannot be verified. The optional hybrid policy affects key agreement
and leaves certificate authentication and stored data as separate
migration concerns.

# Privacy Considerations

Operators can read the plaintext. Treat account information,
articles, credentials, invitation secrets, cursors and files as
private. Disable command logging and redact error output. Interactive
tools can expose secrets through terminal echo, command histories
and captured transcripts. Use disposable credentials for testing.
Do not send user activity or read receipts to other members.

# IANA Considerations

This document requests no IANA actions. The experiment uses explicitly
configured ports and assigns no URI scheme or NNTP capability.

# Experiment and implementation status

The experiment compares two clients against a single board. Publish
on one transport and retry on the other. Check for a single creation,
identical thread relationships, resumable cursors and private flags.
Test a file containing apparent commands, interrupt an upload, revoke
access during a waiting SYNC and reconnect with an old cursor. Repeat with no
extensions advertised and with a stricter TLS policy. Measure setup
cost, bytes exchanged and recovery after interruptions.

Following [@RFC7942], this paragraph can be removed before publication.
The earlier 0.1 experiment used the HEAT server and command-line
reader. The updated Python test client targets 0.2. Interoperability
with an independent server for this revision remains untested.

{backmatter}

# Example conversation

The prefixes indicate direction and do not appear on the wire.
The token and IDs are illustrative. The example server advertises
no optional operations.

~~~
S: 200 NNTP3 ready
C: HELLO 0.2
S: 200 {"serverID":"s1","versions":{"0.2":{"extensions":[]}}}
C: AUTH TOKEN
S: 200 {"account":{"id":"u1","name":"Ada"},"canCreateGroups":true}
C: SYNC g7
S: 200 {"changes":[],"cursor":"C1","more":false}
C: SYNC g8
S: 404 {"error":"not_found"}
C: QUIT
S: 205 Goodbye
~~~
