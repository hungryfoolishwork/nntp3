%%%
title = "NNTP 3.0 over HTTPS"
abbrev = "NNTP 3.0 over HTTPS"
ipr = "trust200902"
date = 2026-12-14T00:00:00Z
area = "Applications and Real-Time"
keyword = ["Netnews", "server modes", "synchronization"]
tocDepth = 2
sortRefs = true

[seriesInfo]
name = "Internet-Draft"
value = "draft-borror-nntp3-https-03"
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

This document defines an optional HTTPS interface for
discussion servers using NNTP 3.0. It maps each reader operation
to an HTTP request and describes how a gateway can serve web
clients using a native upstream connection. Clients can change
interfaces while preserving membership checks, private read state,
and publication retry semantics.

{mainmatter}

# Introduction

The NNTP 3.0 core [@!I-D.borror-nntp3#04] defines a command protocol
over TCP with TLS. A browser or an application on a restricted
network can reach the same service using this mapping. A server
can implement the mapping directly or delegate it to a trusted
gateway. An HTTPS-only client can use this document together with
the core data model and operation definitions.

This mapping targets wire version `0.3`. Every operation has the
same authorization checks, inputs, result fields, size constraints,
effects and retry rules as its core counterpart, except where this
document specifies a difference in encoding. The mapping defines
no peer replication endpoint.

## Requirements and scope

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT",
"SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and
"OPTIONAL" in this document are to be interpreted as described in BCP 14
[@!RFC2119] [@!RFC8174] when, and only when, they appear in all capitals,
as shown here.

# Transport and discovery

## Provisioning and resource locations {#locations}

An operator supplies a trusted HTTPS discovery URL and trust
configuration. An example deployment uses these two locations.

```
Discovery    https://board.example/nntp3/discovery
API base     https://board.example/nntp3/0.3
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
`https://board.example/nntp3/0.3/me`. Replace `{g}`, `{m}`, `{id}`,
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
hybrid key agreement applies the policy in the core before discovery.

## Discovering capabilities

Send a GET to the discovery URL without credentials. A successful
response has status 200 and exactly the following public fields.

```json
{
  "serverID": "s1",
  "mode": "private",
  "versions": {
    "0.3": {
      "basePath": "/nntp3/0.3",
      "extensions": ["attachments-2", "sync-wait-1"]
    }
  }
}
```

The `serverID` identifies the installation. Check the required
top-level `mode` as in the core before sending secrets. Bind the
mode to the server identity across both transports. A gateway
**MUST** verify and preserve the upstream mode, including on reconnect. The `versions` object
maps exact version strings to capabilities. A client **MUST** require
an entry for `0.3` with a valid `basePath` and an `extensions` array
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
in (#files). GET and DELETE carry no request body. A 204
response carries no content. All responses, including errors, **MUST**
include `Cache-Control: no-store` [@!RFC9111]. Readers manage offline
copies explicitly in private application storage.

Bind credentials to the enrolled discovery URL, selected base path
and server ID. Apply the core limit of 4096 ASCII octets to the
token. Use identity content coding. Enforce the core JSON request
limit on the body. Limit JSON responses to 16777212 octets so that
the status and space also fit on a core response line. Reject an
oversized request with 413 `too_large`.

# Mapping

Discovery performs the role of HELLO. Authentication happens on
each request. To check credentials and obtain the AUTH result,
use ME. Closing an HTTP connection has no effect on the session.
There is no HTTP equivalent of QUIT.

~~~
ME                 GET    /me
LOGOUT             DELETE /session
JOIN object        POST   /join
GROUPS             GET    /groups
CREATE object      POST   /groups
MEMBERS g          GET    /groups/{g}/memberships
INVITE g object    POST   /groups/{g}/memberships
REMOVE g m         DELETE /groups/{g}/memberships/{m}
SYNC g object      POST   /groups/{g}/sync
ARTICLE g id       GET    /groups/{g}/articles/{id}
POST g id object   PUT    /groups/{g}/articles/{id}
READ g m id flag   PUT    /groups/{g}/articles/{id}/read
~~~

Send the command's JSON argument as the request body, including
`membershipID` on article publication. Encode the short `SYNC g`
as `{}`. Preserve `since`, `limit` and, when `sync-wait-1` is
advertised, `wait`. Set timeouts to accommodate the requested wait.
READ uses `{"membershipID":"m2","read":true}` for membership m2
and flag true. Both fields are required. Pass through the caller's
membership ID even if the account has since rejoined.

Both modes use the same paths, membership rules and reader commands.
Preserve the core `redistribute` acknowledgement on public article
PUTs, including retries, and `originServerID` on public articles and
summaries. The acknowledgement does not apply to read flags.
Do not expose peer commands through this mapping.

## Optional personal profiles

Only when the gateway and upstream support core `profiles-1`,
advertise it and map the following commands. Replace `{u}` with
the local author ID used by the reader in group `{g}`.

~~~
FINGER             GET    /me/profile
FINGER g u         GET    /groups/{g}/profiles/{u}
PLAN object        PUT    /me/profile
~~~

Use the core JSON object unchanged, including inline avatar data.
All three operations require authentication. Recheck group access
on each scoped lookup. Return 200 with the core profile object on
success. Preserve the core 404 for inaccessible targets. Apply
`Cache-Control: no-store` and never redirect to an external image
or origin server. An empty object clears the caller's profile.
Do not replay an uncertain PUT over a later edit. Never derive
profile consent from a public article or from a previous PUT.

## Optional group charters and pins

Advertise core `charter-1` only when both the HTTP service and
any upstream support it. Map the four operations as follows:

~~~
CHARTER g          GET    /groups/{g}/charter
CHARTER g object   POST   /groups/{g}/charter
PIN g id           PUT    /groups/{g}/pins/{id}
UNPIN g id         DELETE /groups/{g}/pins/{id}
~~~

Use the exact core update object for POST and an empty JSON
object for PUT. GET and DELETE carry no body. Require the same
authentication, membership and owner checks as the native
commands. Preserve the revision precondition, atomic ordering,
error codes and the complete 200 response. Apply
`Cache-Control: no-store`. Never translate a pin operation
into a read and replacement of the list at a gateway.

## Attachments {#files}

When `attachments-2` is advertised, map `UPLOAD g m hash n` to
`PUT /groups/{g}/memberships/{m}/uploads/{sha256}`. The body
contains exactly the n file octets with media type
`application/octet-stream`. Map `DOWNLOAD g id hash` to
`GET /groups/{g}/articles/{id}/attachments/{sha256}`. On success
send status 200, that same media type, the original octets and
`Content-Disposition: attachment` [@!RFC6266]. Use HTTP message
framing for the bytes. Never include a BYTES line in a body.
Enforce the core limit and verify size and digest, including for
an empty file. Error bodies use JSON.

## Responses

Use the core status number as the HTTP status and send the JSON
result or error object unchanged. Include `WWW-Authenticate: Bearer`
on 401. For an unsupported request media type return 415
`unsupported_media_type`. Apply [@!RFC6585] for 429 and honor
Retry-After when present. An HTTP failure without a valid result
cannot establish the outcome of a write. Reconcile uncertain
operations as in the core.

# Gateway behavior

A network gateway **MUST** connect only to an explicitly provisioned native
endpoint, enforce core TLS and identity checks, and verify the
expected server ID in HELLO before forwarding any secret. Use that
same ID in discovery. Advertise only extensions usable end to end.
A gateway can share the server's application logic in process. No
second network connection is required in that arrangement.

For a network bridge, the following algorithm uses a fresh native
connection per request.

1. Validate the route and framing. Establish the upstream connection,
   verify the greeting and complete HELLO. For discovery return
   public capabilities with the configured base path.
2. Authenticate the request's token using AUTH. For new-account JOIN
   only, use an anonymous connection when no token was supplied.
   Never retry a failed AUTH anonymously. ME can use the AUTH result.
3. Send the mapped command. Preserve the chosen article ID, complete
   submission, membership, cursors and optional extension fields.
   Buffer bounded uploads when the count is unknown. Verify the
   complete upstream response before committing a successful result.
4. Close the upstream connection. Send LOGOUT only for an explicit
   session deletion. Interrupt a pending wait on client disconnect.

An optimized gateway **MUST** preserve the same isolation, including
when several accounts share one HTTP connection. Never reuse native
authorization across tokens or run an anonymous operation on a
bound connection. On an upstream failure without a usable response
return 503 `unavailable` if possible. Never infer success or blindly
replay a write. A client may repeat the exact publication under the
same grant through another explicitly enrolled interface.

# Security Considerations

Apply the core credential, revocation and hybrid key agreement
requirements independently on every network hop. A gateway can see
credentials and private content. Operate it inside the server trust
boundary. Reject redirects, ambiguous paths and framing, and
untrusted forwarding information. Keep tokens out of URLs and
logs. Do not enable cross-origin reading for arbitrary origins.

# Privacy Considerations

HTTP logs can reveal group IDs, article IDs, timing and file
digests. Minimize retention and restrict access. Never cache
authenticated results for other clients. Keep private local copies
partitioned by the core identifiers.

# IANA Considerations

This document requests no IANA actions.

# Experiment and evaluation

Exercise the same private group with an HTTPS client and a native
reader. Drop a publication response and retry through the other
interface. Check that the article appears exactly once. Revoke a
membership during a wait, readmit the account, and send the delayed
READ and UPLOAD requests. Expect 404 during removal and 409
`membership_changed` after readmission. Repeat through a gateway
while interleaving two accounts and anonymous discovery.

{backmatter}

# Example

After discovery, the following request maps to
`SYNC g7 {"since":"C1","wait":1}`. TOKEN is illustrative.

~~~
POST /nntp3/0.3/groups/g7/sync HTTP/1.1
Host: board.example
Authorization: Bearer TOKEN
Content-Type: application/json
Content-Length: 23

{"since":"C1","wait":1}
~~~

A quiet timeout returns 200 with
`{"changes":[],"cursor":"C1","more":false}` and the required
content type and cache control fields.
