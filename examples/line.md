# A private conversation

Nathan runs a server at `board.example`. Ada brings her own reader. They organize a garden workday. Follow the IDs across requests to see what each device needs to remember.

[Discovery](#1-find-the-server) · [Invitation](#2-open-a-private-group) · [Joining](#3-join-from-a-different-reader) · [Reading](#4-publish-and-read) · [Replies](#5-retry-a-reply) · [Reconnection](#6-pick-up-on-another-device) · [Revocation](#7-remove-access) · [Readmission](#8-rejoin-with-a-new-membership)

Each device opens its own TLS connection to `board.example` on the operator-provided port. `>` and `<` label the client and server. Send CRLF after each line. OWNER, ADA and PHONE identify independent sessions. All three devices repeat the opening exchange below on each connection. Repeated handshakes, identity checks and membership listings are abbreviated. All secrets are illustrative. Compare the [HTTPS exchange](private-group.md).

## 1. Find the server

Nathan installs a server, sets up a trusted certificate and creates his first account locally. The installation gives him a session. Ada needs only the trusted host, port and certificate configuration and an invitation. Each reader starts with the same public request, after satisfying its TLS policy.

```text
< 200 NNTP3 ready
> HELLO 0.2
< 200 {"serverID":"s1","versions":{"0.2":{"extensions":[]}}}
```

No directory of users or groups is public. Nathan verifies the account behind his session.

Owner

```text
> AUTH OWNER
< 200 {"account":{"id":"u1","name":"Nathan"},"canCreateGroups":true}
```

## 2. Open a private group

Nathan creates `local.garden`. His membership is `m1`. All group operations use `g7` even if another group has the same name.

Owner

```text
> CREATE {"name":"local.garden"}
< 201 {"id":"g7","name":"local.garden","membershipID":"m1","role":"owner"}
```

Nathan gives Ada permission to reply. He keeps `m2` so he can revoke the invitation before or after she joins.

Owner

```text
> INVITE g7 {"role":"writer"}
< 201 {"id":"m2","role":"writer","invite":"INVITE","expires":"2026-12-14T18:00:00Z"}
```

## 3. Join from a different reader

Nathan hands Ada the endpoint and secret privately. Her client repeats discovery, checks the endpoint and version, then redeems the secret. It stores its new session separately from the invitation.

Anonymous

```text
> JOIN {"invite":"INVITE","name":"Ada"}
< 201 {"account":{"id":"u2","name":"Ada"},"token":"ADA","expires":"2027-01-12T18:00:00Z","group":{"id":"g7","name":"local.garden","membershipID":"m2","role":"writer"}}
```

The same code cannot issue another session.

Anonymous

```text
> JOIN {"invite":"INVITE","name":"Ada"}
< 400 {"error":"invalid_invite"}
```

Ada sees exactly one group. Her laptop stores the membership ID with its local index.

Ada

```text
> AUTH ADA
< 200 {"account":{"id":"u2","name":"Ada"},"canCreateGroups":false}
> GROUPS
< 200 {"groups":[{"id":"g7","name":"local.garden","membershipID":"m2","role":"writer"}]}
```

## 4. Publish and read

Nathan's client generates an ID, saves the draft and publishes it.

Owner

```text
> POST g7 c96d920a-9a48-4280-a046-532be1328177 {"membershipID":"m1","subject":"When should we meet?","body":"I can bring the seedlings."}
< 201 {"id":"c96d920a-9a48-4280-a046-532be1328177"}
```

Ada's first sync starts with an empty object. Her reader can show the conversation list immediately. It commits the summary and `C1` together.

Ada

```text
> SYNC g7 {}
< 200 {"changes":[{"article":{"id":"c96d920a-9a48-4280-a046-532be1328177","threadID":"c96d920a-9a48-4280-a046-532be1328177","parentID":null,"subject":"When should we meet?","author":{"id":"u1","name":"Nathan"},"publishedAt":"2026-12-13T18:01:00Z"},"reader":{"read":false}}],"cursor":"C1","more":false}
```

Ada previews the body. Her reader leaves it unread so she can revisit it on her phone.

Ada

```text
> ARTICLE g7 c96d920a-9a48-4280-a046-532be1328177
< 200 {"article":{"id":"c96d920a-9a48-4280-a046-532be1328177","threadID":"c96d920a-9a48-4280-a046-532be1328177","parentID":null,"subject":"When should we meet?","author":{"id":"u1","name":"Nathan"},"publishedAt":"2026-12-13T18:01:00Z","body":"I can bring the seedlings."},"reader":{"read":false}}
```

## 5. Retry a reply

Ada's laptop sends a reply. The server commits it, but the connection drops before Ada receives the response shown here.

Ada

```text
> POST g7 ae86e3fc-1645-4470-b7da-8fec295b0ef1 {"membershipID":"m2","parentID":"c96d920a-9a48-4280-a046-532be1328177","body":"Saturday at nine?"}
< 201 {"id":"ae86e3fc-1645-4470-b7da-8fec295b0ef1"}
```

After verifying her server, account and membership, she retries the identical request. The server returns the existing ID. There is one reply in the thread.

Ada

```text
> POST g7 ae86e3fc-1645-4470-b7da-8fec295b0ef1 {"membershipID":"m2","parentID":"c96d920a-9a48-4280-a046-532be1328177","body":"Saturday at nine?"}
< 200 {"id":"ae86e3fc-1645-4470-b7da-8fec295b0ef1"}
```

Her laptop catches up and goes to sleep at `C2`. Her own reply starts read.

Ada

```text
> SYNC g7 {"since":"C1"}
< 200 {"changes":[{"article":{"id":"ae86e3fc-1645-4470-b7da-8fec295b0ef1","threadID":"c96d920a-9a48-4280-a046-532be1328177","parentID":"c96d920a-9a48-4280-a046-532be1328177","subject":"When should we meet?","author":{"id":"u2","name":"Ada"},"publishedAt":"2026-12-13T18:02:00Z"},"reader":{"read":true}}],"cursor":"C2","more":false}
```

## 6. Pick up on another device

The operator issues a separate session for Ada's phone. It repeats discovery, verifies account `u2` and lists the same membership `m2`. Ada opens the original article using its saved link.

Phone

```text
> AUTH PHONE
< 200 {"account":{"id":"u2","name":"Ada"},"canCreateGroups":false}
```

Phone

```text
> ARTICLE g7 c96d920a-9a48-4280-a046-532be1328177
< 200 {"article":{"id":"c96d920a-9a48-4280-a046-532be1328177","threadID":"c96d920a-9a48-4280-a046-532be1328177","parentID":null,"subject":"When should we meet?","author":{"id":"u1","name":"Nathan"},"publishedAt":"2026-12-13T18:01:00Z","body":"I can bring the seedlings."},"reader":{"read":false}}
```

Her phone marks it read. This updates Ada's private history only.

Phone

```text
> READ g7 m2 c96d920a-9a48-4280-a046-532be1328177 true
< 204
```

Nathan reads Ada's suggestion and replies directly to it. The conversation keeps the original root ID.

Owner

```text
> ARTICLE g7 ae86e3fc-1645-4470-b7da-8fec295b0ef1
< 200 {"article":{"id":"ae86e3fc-1645-4470-b7da-8fec295b0ef1","threadID":"c96d920a-9a48-4280-a046-532be1328177","parentID":"c96d920a-9a48-4280-a046-532be1328177","subject":"When should we meet?","author":{"id":"u2","name":"Ada"},"publishedAt":"2026-12-13T18:02:00Z","body":"Saturday at nine?"},"reader":{"read":false}}
```

Owner

```text
> POST g7 e35bced0-1c76-41dd-b768-049e644ffea8 {"membershipID":"m1","parentID":"ae86e3fc-1645-4470-b7da-8fec295b0ef1","body":"Nine is perfect. Meet at the gate."}
< 201 {"id":"e35bced0-1c76-41dd-b768-049e644ffea8"}
```

On reconnect, Ada's laptop discovers the same server and verifies her login and group list. It resumes from `C2` with a one-entry page to show how pagination works. The first change replaces its cached read flag.

Ada

```text
> SYNC g7 {"since":"C2","limit":1}
< 200 {"changes":[{"article":{"id":"c96d920a-9a48-4280-a046-532be1328177","threadID":"c96d920a-9a48-4280-a046-532be1328177","parentID":null,"subject":"When should we meet?","author":{"id":"u1","name":"Nathan"},"publishedAt":"2026-12-13T18:01:00Z"},"reader":{"read":true}}],"cursor":"C3","more":true}
```

The laptop commits `C3` with the flag, then asks for the next page. It has one unread article.

Ada

```text
> SYNC g7 {"since":"C3","limit":1}
< 200 {"changes":[{"article":{"id":"e35bced0-1c76-41dd-b768-049e644ffea8","threadID":"c96d920a-9a48-4280-a046-532be1328177","parentID":"ae86e3fc-1645-4470-b7da-8fec295b0ef1","subject":"When should we meet?","author":{"id":"u1","name":"Nathan"},"publishedAt":"2026-12-13T18:04:00Z"},"reader":{"read":false}}],"cursor":"C4","more":false}
```

## 7. Remove access

Nathan checks the active membership and removes it.

Owner

```text
> MEMBERS g7
< 200 {"memberships":[{"id":"m1","role":"owner","account":{"id":"u1","name":"Nathan"},"expires":null},{"id":"m2","role":"writer","account":{"id":"u2","name":"Ada"},"expires":null}]}
```

Owner

```text
> REMOVE g7 m2
< 204
```

Ada's laptop polls with its last good cursor. Her phone still has a saved link. Neither request reveals whether the group exists.

Ada

```text
> SYNC g7 {"since":"C4"}
< 404 {"error":"not_found"}
```

Phone

```text
> ARTICLE g7 c96d920a-9a48-4280-a046-532be1328177
< 404 {"error":"not_found"}
```

The account still works. A complete list confirms that Ada no longer has the group. Both readers discard the former membership's cached view. No server can erase a copy Ada exported earlier.

Ada

```text
> GROUPS
< 200 {"groups":[]}
```

## 8. Rejoin with a new membership

Nathan invites Ada back. Her phone redeems the new invitation using the same account. The result identifies the new grant immediately.

Owner

```text
> INVITE g7 {"role":"writer"}
< 201 {"id":"m3","role":"writer","invite":"SECOND","expires":"2026-12-15T18:00:00Z"}
```

Phone

```text
> JOIN {"invite":"SECOND"}
< 200 {"account":{"id":"u2","name":"Ada"},"group":{"id":"g7","name":"local.garden","membershipID":"m3","role":"writer"}}
```

Now a laptop request sent under `m2` finally reaches the server. Ada is again a writer in `g7`. The saved `membershipID` lets the server reject the delayed publication. The reader keeps the draft private until Ada decides what to do with it.

Ada

```text
> POST g7 4ba57ce9-1021-4ee3-831a-a4ea4af86845 {"membershipID":"m2","parentID":"e35bced0-1c76-41dd-b768-049e644ffea8","body":"I will bring extra pots."}
< 409 {"error":"membership_changed"}
```

A probe with the old cursor now yields a reset. A reader starts a fresh snapshot under `m3`.

Ada

```text
> SYNC g7 {"since":"C4"}
< 409 {"error":"reset"}
```

[Check the exchange offline](../conformance/README.md) · [Return to Draft 0.2](../README.md)
