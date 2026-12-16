# A conversation on a private server over HTTPS

See the [same conversation over TCP/TLS](line.md) for the core exchange.

Nathan runs a private server at `https://board.example`. Ada brings her own reader. They organize a garden workday. Every account on the server can read and post in every group. Follow the IDs across requests to see what each device needs to remember.

[Discovery](#1-find-the-server) · [Invitation](#2-open-a-group) · [Joining](#3-join-from-a-different-reader) · [Reading](#4-publish-and-read) · [Replies](#5-retry-a-reply) · [Reconnection](#6-pick-up-on-another-device) · [Withdrawal](#7-withdraw-an-invitation) · [Disabling](#8-disable-an-account) · [Return](#9-return-with-a-new-session)

Each block pairs one HTTPS request with its response. For readability, the exchange omits `Host: board.example`, framing headers, `Content-Type: application/json` on bodies and `Cache-Control: no-store` on responses. `OWNER`, `INVITE`, `ADA`, `SECOND`, `PHONE` and `ADA2` stand for independent [random secrets](../specification/security.md). All IDs and cursors are illustrative. Every timestamp is UTC.

## 1. Find the server

Nathan installs a server, sets up a trusted certificate and creates his first account locally. The installation gives him a session. Ada needs only the trusted discovery URL (`https://board.example/nntp3/discovery`) and an invitation. Each reader starts with the same public request, after satisfying its TLS policy.

```http
GET /nntp3/discovery HTTP/1.1

HTTP/1.1 200 OK

{"serverID":"s1","mode":"private","versions":{"0.4":{"basePath":"/nntp3/0.4","extensions":[]}}}
```

No directory of users or groups is public. Nathan verifies the account behind his session. The first account can create groups and invite people.

```http
GET /nntp3/0.4/me HTTP/1.1
Authorization: Bearer OWNER

HTTP/1.1 200 OK

{"account":{"id":"u1","name":"Nathan"},"canCreateGroups":true,"canInvite":true}
```

## 2. Open a group

Nathan creates `local.garden`. All group operations use `g7` even after a rename.

```http
POST /nntp3/0.4/groups HTTP/1.1
Authorization: Bearer OWNER

{"name":"local.garden"}

HTTP/1.1 201 Created

{"id":"g7","name":"local.garden"}
```

Nathan invites Ada to the server. An invitation names no group. He keeps `i1` so he can withdraw the invitation before she joins.

```http
POST /nntp3/0.4/invitations HTTP/1.1
Authorization: Bearer OWNER

{}

HTTP/1.1 201 Created

{"id":"i1","invite":"INVITE","expires":"2026-12-14T18:00:00Z"}
```

## 3. Join from a different reader

Nathan hands Ada the discovery URL and secret privately. Her client repeats discovery, checks the origin and version, then redeems the secret without a session. This one step creates her account and first session. The client stores its new session separately from the invitation.

```http
POST /nntp3/0.4/join HTTP/1.1

{"invite":"INVITE","name":"Ada"}

HTTP/1.1 201 Created

{
  "account": {"id":"u2","name":"Ada"},
  "token": "ADA",
  "expires": "2027-01-12T18:00:00Z"
}
```

The same secret cannot create another account.

```http
POST /nntp3/0.4/join HTTP/1.1

{"invite":"INVITE","name":"Ada"}

HTTP/1.1 400 Bad Request

{"error":"invalid_invite"}
```

Ada's list is complete. Every account sees every group on the server.

```http
GET /nntp3/0.4/groups HTTP/1.1
Authorization: Bearer ADA

HTTP/1.1 200 OK

{"groups":[{"id":"g7","name":"local.garden"}]}
```

## 4. Publish and read

Nathan's client generates an ID, saves the draft and publishes it.

```http
PUT /nntp3/0.4/groups/g7/articles/c96d920a-9a48-4280-a046-532be1328177 HTTP/1.1
Authorization: Bearer OWNER

{"subject":"When should we meet?","body":"I can bring the seedlings."}

HTTP/1.1 201 Created

{"id":"c96d920a-9a48-4280-a046-532be1328177"}
```

Ada's first sync starts with an empty object. Her reader can show the conversation list immediately. It commits the summary and `C1` together.

```http
POST /nntp3/0.4/groups/g7/sync HTTP/1.1
Authorization: Bearer ADA

{}

HTTP/1.1 200 OK

{
  "changes": [
    {
      "article": {
        "id": "c96d920a-9a48-4280-a046-532be1328177",
        "threadID": "c96d920a-9a48-4280-a046-532be1328177",
        "parentID": null,
        "subject": "When should we meet?",
        "author": {"id":"u1","name":"Nathan"},
        "publishedAt": "2026-12-13T18:01:00Z"
      },
      "reader": {"read":false}
    }
  ],
  "cursor": "C1",
  "more": false
}
```

Ada previews the body. Her reader leaves it unread so she can revisit it on her phone.

```http
GET /nntp3/0.4/groups/g7/articles/c96d920a-9a48-4280-a046-532be1328177 HTTP/1.1
Authorization: Bearer ADA

HTTP/1.1 200 OK

{
  "article": {
    "id": "c96d920a-9a48-4280-a046-532be1328177",
    "threadID": "c96d920a-9a48-4280-a046-532be1328177",
    "parentID": null,
    "subject": "When should we meet?",
    "author": {"id":"u1","name":"Nathan"},
    "publishedAt": "2026-12-13T18:01:00Z",
    "body": "I can bring the seedlings."
  },
  "reader": {"read":false}
}
```

## 5. Retry a reply

Ada's laptop sends a reply. The server commits it, but the connection drops before Ada receives the response shown here.

```http
PUT /nntp3/0.4/groups/g7/articles/ae86e3fc-1645-4470-b7da-8fec295b0ef1 HTTP/1.1
Authorization: Bearer ADA

{"parentID":"c96d920a-9a48-4280-a046-532be1328177","body":"Saturday at nine?"}

HTTP/1.1 201 Created

{"id":"ae86e3fc-1645-4470-b7da-8fec295b0ef1"}
```

After verifying her server and account, she retries the identical request. The server returns the existing ID. There is one reply in the thread.

```http
PUT /nntp3/0.4/groups/g7/articles/ae86e3fc-1645-4470-b7da-8fec295b0ef1 HTTP/1.1
Authorization: Bearer ADA

{"parentID":"c96d920a-9a48-4280-a046-532be1328177","body":"Saturday at nine?"}

HTTP/1.1 200 OK

{"id":"ae86e3fc-1645-4470-b7da-8fec295b0ef1"}
```

Her laptop catches up and goes to sleep at `C2`. Her own reply starts read.

```http
POST /nntp3/0.4/groups/g7/sync HTTP/1.1
Authorization: Bearer ADA

{"since":"C1"}

HTTP/1.1 200 OK

{
  "changes": [
    {
      "article": {
        "id": "ae86e3fc-1645-4470-b7da-8fec295b0ef1",
        "threadID": "c96d920a-9a48-4280-a046-532be1328177",
        "parentID": "c96d920a-9a48-4280-a046-532be1328177",
        "subject": "When should we meet?",
        "author": {"id":"u2","name":"Ada"},
        "publishedAt": "2026-12-13T18:02:00Z"
      },
      "reader": {"read":true}
    }
  ],
  "cursor": "C2",
  "more": false
}
```

## 6. Pick up on another device

The operator issues a separate session for Ada's phone. It repeats discovery, verifies account `u2` and lists the same group. A new account starts with neither permission. Ada opens the original article using its saved link.

```http
GET /nntp3/0.4/me HTTP/1.1
Authorization: Bearer PHONE

HTTP/1.1 200 OK

{"account":{"id":"u2","name":"Ada"},"canCreateGroups":false,"canInvite":false}
```

```http
GET /nntp3/0.4/groups/g7/articles/c96d920a-9a48-4280-a046-532be1328177 HTTP/1.1
Authorization: Bearer PHONE

HTTP/1.1 200 OK

{
  "article": {
    "id": "c96d920a-9a48-4280-a046-532be1328177",
    "threadID": "c96d920a-9a48-4280-a046-532be1328177",
    "parentID": null,
    "subject": "When should we meet?",
    "author": {"id":"u1","name":"Nathan"},
    "publishedAt": "2026-12-13T18:01:00Z",
    "body": "I can bring the seedlings."
  },
  "reader": {"read":false}
}
```

Her phone marks it read. This updates Ada's private history only.

```http
PUT /nntp3/0.4/groups/g7/articles/c96d920a-9a48-4280-a046-532be1328177/read HTTP/1.1
Authorization: Bearer PHONE

{"read":true}

HTTP/1.1 204 No Content
```

Nathan reads Ada's suggestion and replies directly to it. The conversation keeps the original root ID.

```http
GET /nntp3/0.4/groups/g7/articles/ae86e3fc-1645-4470-b7da-8fec295b0ef1 HTTP/1.1
Authorization: Bearer OWNER

HTTP/1.1 200 OK

{
  "article": {
    "id": "ae86e3fc-1645-4470-b7da-8fec295b0ef1",
    "threadID": "c96d920a-9a48-4280-a046-532be1328177",
    "parentID": "c96d920a-9a48-4280-a046-532be1328177",
    "subject": "When should we meet?",
    "author": {"id":"u2","name":"Ada"},
    "publishedAt": "2026-12-13T18:02:00Z",
    "body": "Saturday at nine?"
  },
  "reader": {"read":false}
}
```

```http
PUT /nntp3/0.4/groups/g7/articles/e35bced0-1c76-41dd-b768-049e644ffea8 HTTP/1.1
Authorization: Bearer OWNER

{"parentID":"ae86e3fc-1645-4470-b7da-8fec295b0ef1","body":"Nine is perfect. Meet at the gate."}

HTTP/1.1 201 Created

{"id":"e35bced0-1c76-41dd-b768-049e644ffea8"}
```

On reconnect, Ada's laptop discovers the same server and verifies her login and group list. It resumes from `C2` with a one-entry page to show how pagination works. The first change replaces its cached read flag.

```http
POST /nntp3/0.4/groups/g7/sync HTTP/1.1
Authorization: Bearer ADA

{"since":"C2","limit":1}

HTTP/1.1 200 OK

{
  "changes": [
    {
      "article": {
        "id": "c96d920a-9a48-4280-a046-532be1328177",
        "threadID": "c96d920a-9a48-4280-a046-532be1328177",
        "parentID": null,
        "subject": "When should we meet?",
        "author": {"id":"u1","name":"Nathan"},
        "publishedAt": "2026-12-13T18:01:00Z"
      },
      "reader": {"read":true}
    }
  ],
  "cursor": "C3",
  "more": true
}
```

The laptop commits `C3` with the flag, then asks for the next page. It has one unread article.

```http
POST /nntp3/0.4/groups/g7/sync HTTP/1.1
Authorization: Bearer ADA

{"since":"C3","limit":1}

HTTP/1.1 200 OK

{
  "changes": [
    {
      "article": {
        "id": "e35bced0-1c76-41dd-b768-049e644ffea8",
        "threadID": "c96d920a-9a48-4280-a046-532be1328177",
        "parentID": "ae86e3fc-1645-4470-b7da-8fec295b0ef1",
        "subject": "When should we meet?",
        "author": {"id":"u1","name":"Nathan"},
        "publishedAt": "2026-12-13T18:04:00Z"
      },
      "reader": {"read":false}
    }
  ],
  "cursor": "C4",
  "more": false
}
```

## 7. Withdraw an invitation

Nathan issues a second invitation for a neighbor.

```http
POST /nntp3/0.4/invitations HTTP/1.1
Authorization: Bearer OWNER

{}

HTTP/1.1 201 Created

{"id":"i2","invite":"SECOND","expires":"2026-12-15T18:00:00Z"}
```

The neighbor cannot come. Nathan lists the pending invitations. Ada redeemed `i1`, so only `i2` appears. The list never shows a secret.

```http
GET /nntp3/0.4/invitations HTTP/1.1
Authorization: Bearer OWNER

HTTP/1.1 200 OK

{
  "invitations":[
    {"id":"i2","invitedBy":{"id":"u1","name":"Nathan"},"expires":"2026-12-15T18:00:00Z"}
  ]
}
```

He withdraws it. `SECOND` can no longer create an account.

```http
DELETE /nntp3/0.4/invitations/i2 HTTP/1.1
Authorization: Bearer OWNER

HTTP/1.1 204 No Content
```

## 8. Disable an account

The operator disables Ada's account. This is a local action outside the protocol, so no exchange appears for it. Every session of the account stops working at once. There is no narrower way to remove a person from one group. This server is private, so Ada cannot read without an account either.

Ada's laptop polls with its last good cursor. Her phone still has a saved link. Each request gets `401` with a Bearer challenge.

```http
POST /nntp3/0.4/groups/g7/sync HTTP/1.1
Authorization: Bearer ADA

{"since":"C4"}

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer

{"error":"unauthorized"}
```

```http
GET /nntp3/0.4/groups/g7/articles/c96d920a-9a48-4280-a046-532be1328177 HTTP/1.1
Authorization: Bearer PHONE

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer

{"error":"unauthorized"}
```

Both readers stop authenticated work until Ada is enrolled again. Neither replays a queued write on its own. Her laptop keeps `C4` with its local index. No server can erase a copy Ada exported earlier.

## 9. Return with a new session

The operator re-enables the account and issues a new session for Ada's laptop. Re-enabling revives no old token. `ADA` and `PHONE` still get `401`. The laptop repeats discovery and verifies that the new session belongs to account `u2`.

```http
GET /nntp3/0.4/me HTTP/1.1
Authorization: Bearer ADA2

HTTP/1.1 200 OK

{"account":{"id":"u2","name":"Ada"},"canCreateGroups":false,"canInvite":false}
```

The account kept its ID, articles, read flags and cursors. A cursor is bound to the server, account and group, so the laptop resumes from `C4`. Nothing changed in `g7` while Ada was away. The page is empty and the cursor stays the same.

```http
POST /nntp3/0.4/groups/g7/sync HTTP/1.1
Authorization: Bearer ADA2

{"since":"C4"}

HTTP/1.1 200 OK

{"changes":[],"cursor":"C4","more":false}
```

[Check the exchange offline](../conformance/README.md) · [Return to Draft 0.4](../README.md)
