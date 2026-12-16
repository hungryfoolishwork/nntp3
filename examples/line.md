# A conversation on a private server

Nathan runs a private server at `board.example`. Ada brings her own reader. They organize a garden workday. Every account on the server can read and post in every group. Follow the IDs across requests to see what each device needs to remember.

[Discovery](#1-find-the-server) · [Invitation](#2-open-a-group) · [Joining](#3-join-from-a-different-reader) · [Reading](#4-publish-and-read) · [Replies](#5-retry-a-reply) · [Reconnection](#6-pick-up-on-another-device) · [Withdrawal](#7-withdraw-an-invitation) · [Disabling](#8-disable-an-account) · [Return](#9-return-with-a-new-session)

Each device opens its own TLS connection to `board.example` on the operator-provided port. `>` and `<` label the client and server. Send CRLF after each line. OWNER, ADA, PHONE and ADA2 identify independent sessions. All three devices repeat the opening exchange below on each connection. Repeated handshakes, identity checks and group listings are abbreviated. All secrets are illustrative. Compare the [HTTPS exchange](private-group.md).

## 1. Find the server

Nathan installs a server, sets up a trusted certificate and creates his first account locally. The installation gives him a session. Ada needs only the trusted host, port and certificate configuration and an invitation. Each reader starts with the same public request, after satisfying its TLS policy.

```text
< 200 NNTP3 ready
> HELLO 0.4
< 200 {"serverID":"s1","mode":"private","versions":{"0.4":{"extensions":[]}}}
```

No directory of users or groups is public. Nathan verifies the account behind his session. The first account can create groups and invite people.

Owner

```text
> AUTH OWNER
< 200 {"account":{"id":"u1","name":"Nathan"},"canCreateGroups":true,"canInvite":true}
```

## 2. Open a group

Nathan creates `local.garden`. All group operations use `g7` even after a rename.

Owner

```text
> CREATE {"name":"local.garden"}
< 201 {"id":"g7","name":"local.garden"}
```

Nathan invites Ada to the server. An invitation names no group. He keeps `i1` so he can withdraw the invitation before she joins.

Owner

```text
> INVITE
< 201 {"id":"i1","invite":"INVITE","expires":"2026-12-14T18:00:00Z"}
```

## 3. Join from a different reader

Nathan hands Ada the endpoint and secret privately. Her client repeats discovery, checks the endpoint and version, then redeems the secret without a session. This one step creates her account and first session. The client stores its new session separately from the invitation.

Anonymous

```text
> JOIN {"invite":"INVITE","name":"Ada"}
< 201 {"account":{"id":"u2","name":"Ada"},"token":"ADA","expires":"2027-01-12T18:00:00Z"}
```

The same secret cannot create another account.

Anonymous

```text
> JOIN {"invite":"INVITE","name":"Ada"}
< 400 {"error":"invalid_invite"}
```

Ada's list is complete. Every account sees every group on the server.

Ada

```text
> AUTH ADA
< 200 {"account":{"id":"u2","name":"Ada"},"canCreateGroups":false,"canInvite":false}
> GROUPS
< 200 {"groups":[{"id":"g7","name":"local.garden"}]}
```

## 4. Publish and read

Nathan's client generates an ID, saves the draft and publishes it.

Owner

```text
> POST g7 c96d920a-9a48-4280-a046-532be1328177 {"subject":"When should we meet?","body":"I can bring the seedlings."}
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
> POST g7 ae86e3fc-1645-4470-b7da-8fec295b0ef1 {"parentID":"c96d920a-9a48-4280-a046-532be1328177","body":"Saturday at nine?"}
< 201 {"id":"ae86e3fc-1645-4470-b7da-8fec295b0ef1"}
```

After verifying her server and account, she retries the identical request. The server returns the existing ID. There is one reply in the thread.

Ada

```text
> POST g7 ae86e3fc-1645-4470-b7da-8fec295b0ef1 {"parentID":"c96d920a-9a48-4280-a046-532be1328177","body":"Saturday at nine?"}
< 200 {"id":"ae86e3fc-1645-4470-b7da-8fec295b0ef1"}
```

Her laptop catches up and goes to sleep at `C2`. Her own reply starts read.

Ada

```text
> SYNC g7 {"since":"C1"}
< 200 {"changes":[{"article":{"id":"ae86e3fc-1645-4470-b7da-8fec295b0ef1","threadID":"c96d920a-9a48-4280-a046-532be1328177","parentID":"c96d920a-9a48-4280-a046-532be1328177","subject":"When should we meet?","author":{"id":"u2","name":"Ada"},"publishedAt":"2026-12-13T18:02:00Z"},"reader":{"read":true}}],"cursor":"C2","more":false}
```

## 6. Pick up on another device

The operator issues a separate session for Ada's phone. It repeats discovery, verifies account `u2` and lists the same group. A new account starts with neither permission. Ada opens the original article using its saved link.

Phone

```text
> AUTH PHONE
< 200 {"account":{"id":"u2","name":"Ada"},"canCreateGroups":false,"canInvite":false}
```

Phone

```text
> ARTICLE g7 c96d920a-9a48-4280-a046-532be1328177
< 200 {"article":{"id":"c96d920a-9a48-4280-a046-532be1328177","threadID":"c96d920a-9a48-4280-a046-532be1328177","parentID":null,"subject":"When should we meet?","author":{"id":"u1","name":"Nathan"},"publishedAt":"2026-12-13T18:01:00Z","body":"I can bring the seedlings."},"reader":{"read":false}}
```

Her phone marks it read. This updates Ada's private history only.

Phone

```text
> READ g7 c96d920a-9a48-4280-a046-532be1328177 true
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
> POST g7 e35bced0-1c76-41dd-b768-049e644ffea8 {"parentID":"ae86e3fc-1645-4470-b7da-8fec295b0ef1","body":"Nine is perfect. Meet at the gate."}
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

## 7. Withdraw an invitation

Nathan issues a second invitation for a neighbor.

Owner

```text
> INVITE
< 201 {"id":"i2","invite":"SECOND","expires":"2026-12-15T18:00:00Z"}
```

The neighbor cannot come. Nathan lists the pending invitations. Ada redeemed `i1`, so only `i2` appears. The list never shows a secret.

Owner

```text
> INVITES
< 200 {"invitations":[{"id":"i2","invitedBy":{"id":"u1","name":"Nathan"},"expires":"2026-12-15T18:00:00Z"}]}
```

He withdraws it. `SECOND` can no longer create an account.

Owner

```text
> UNINVITE i2
< 204
```

## 8. Disable an account

The operator disables Ada's account. This is a local action outside the protocol, so no exchange appears for it. Every session of the account stops working at once. There is no narrower way to remove a person from one group. This server is private, so Ada cannot read without an account either.

Ada's laptop polls with its last good cursor. Her phone still has a saved link. Each request gets `401` and the server closes the connection.

Ada

```text
> SYNC g7 {"since":"C4"}
< 401 {"error":"unauthorized"}
```

Phone

```text
> ARTICLE g7 c96d920a-9a48-4280-a046-532be1328177
< 401 {"error":"unauthorized"}
```

Both readers stop authenticated work until Ada is enrolled again. Neither replays a queued write on its own. Her laptop keeps `C4` with its local index. No server can erase a copy Ada exported earlier.

## 9. Return with a new session

The operator re-enables the account and issues a new session for Ada's laptop. Re-enabling revives no old token. `ADA` and `PHONE` still get `401`. The laptop repeats discovery and verifies that the new session belongs to account `u2`.

Ada

```text
> AUTH ADA2
< 200 {"account":{"id":"u2","name":"Ada"},"canCreateGroups":false,"canInvite":false}
```

The account kept its ID, articles, read flags and cursors. A cursor is bound to the server, account and group, so the laptop resumes from `C4`. Nothing changed in `g7` while Ada was away. The page is empty and the cursor stays the same.

Ada

```text
> SYNC g7 {"since":"C4"}
< 200 {"changes":[],"cursor":"C4","more":false}
```

[Check the exchange offline](../conformance/README.md) · [Return to Draft 0.4](../README.md)
