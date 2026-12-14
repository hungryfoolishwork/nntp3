# A private conversation

Nathan runs a server at `https://board.example`. Ada brings her own reader. They organize a garden workday. Follow the IDs across requests to see what each device needs to remember.

[Discovery](#1-find-the-server) · [Invitation](#2-open-a-private-group) · [Joining](#3-join-from-a-different-reader) · [Reading](#4-publish-and-read) · [Replies](#5-retry-a-reply) · [Reconnection](#6-pick-up-on-another-device) · [Revocation](#7-remove-access)

Each block pairs one HTTPS request with its response. For readability, the exchange omits `Host: board.example`, framing headers, `Content-Type: application/json` on bodies and `Cache-Control: no-store` on responses. `OWNER`, `INVITE`, `ADA` and `PHONE` stand for independent [random secrets](../specification/0006-security.md). All IDs and cursors are illustrative. Every timestamp is UTC.

## 1. Find the server

Nathan installs a server, sets up a trusted certificate and creates his first account locally. The installation gives him a session. Ada needs only the trusted origin and an invitation. Each reader starts with the same public request, after satisfying its TLS policy.

```http
GET /nntp3 HTTP/1.1

HTTP/1.1 200 OK

{"server":"s1","versions":["0.1"],"extensions":[]}
```

No directory of users or groups is public. Nathan verifies the account behind his session.

```http
GET /nntp3/0.1/me HTTP/1.1
Authorization: Bearer OWNER

HTTP/1.1 200 OK

{"account":{"id":"u1","name":"Nathan"},"canCreateGroups":true}
```

## 2. Open a private group

Nathan creates `local.garden`. His membership is `m1`. All group operations use `g7` even if another group has the same name.

```http
POST /nntp3/0.1/groups HTTP/1.1
Authorization: Bearer OWNER

{"name":"local.garden"}

HTTP/1.1 201 Created

{"id":"g7","name":"local.garden","membership":"m1","role":"owner"}
```

Nathan gives Ada permission to reply. He keeps `m2` so he can revoke the invitation before or after she joins.

```http
POST /nntp3/0.1/groups/g7/memberships HTTP/1.1
Authorization: Bearer OWNER

{"role":"writer"}

HTTP/1.1 201 Created

{"id":"m2","role":"writer","invite":"INVITE","expires":"2026-12-14T18:00:00Z"}
```

## 3. Join from a different reader

Nathan hands Ada the origin and secret privately. Her client repeats discovery, checks the origin and version, then redeems the secret. It stores its new session separately from the invitation.

```http
POST /nntp3/0.1/join HTTP/1.1

{"invite":"INVITE","name":"Ada"}

HTTP/1.1 201 Created

{"account":{"id":"u2","name":"Ada"},"token":"ADA","expires":"2027-01-12T18:00:00Z"}
```

The same code cannot issue another session.

```http
POST /nntp3/0.1/join HTTP/1.1

{"invite":"INVITE","name":"Ada"}

HTTP/1.1 400 Bad Request

{"error":"invalid_invite"}
```

Ada sees exactly one group. Her laptop stores the membership ID with its local index.

```http
GET /nntp3/0.1/groups HTTP/1.1
Authorization: Bearer ADA

HTTP/1.1 200 OK

{"groups":[{"id":"g7","name":"local.garden","membership":"m2","role":"writer"}]}
```

## 4. Publish and read

Nathan's client generates an ID, saves the draft and publishes it.

```http
PUT /nntp3/0.1/groups/g7/articles/c96d920a-9a48-4280-a046-532be1328177 HTTP/1.1
Authorization: Bearer OWNER

{"subject":"When should we meet?","body":"I can bring the seedlings."}

HTTP/1.1 201 Created

{"id":"c96d920a-9a48-4280-a046-532be1328177"}
```

Ada's first sync starts with an empty object. Her reader can show the conversation list immediately. It commits the summary and `C1` together.

```http
POST /nntp3/0.1/groups/g7/sync HTTP/1.1
Authorization: Bearer ADA

{}

HTTP/1.1 200 OK

{
  "changes":[
    {
      "id":"c96d920a-9a48-4280-a046-532be1328177",
      "thread":"c96d920a-9a48-4280-a046-532be1328177",
      "parent":null,
      "subject":"When should we meet?",
      "author":{"id":"u1","name":"Nathan"},
      "published":"2026-12-13T18:01:00Z",
      "read":false
    }
  ],
  "state":"C1","more":false
}
```

Ada previews the body. Her reader leaves it unread so she can revisit it on her phone.

```http
GET /nntp3/0.1/groups/g7/articles/c96d920a-9a48-4280-a046-532be1328177 HTTP/1.1
Authorization: Bearer ADA

HTTP/1.1 200 OK

{
  "id":"c96d920a-9a48-4280-a046-532be1328177",
  "thread":"c96d920a-9a48-4280-a046-532be1328177",
  "parent":null,
  "subject":"When should we meet?",
  "author":{"id":"u1","name":"Nathan"},
  "published":"2026-12-13T18:01:00Z",
  "read":false,
  "body":"I can bring the seedlings."
}
```

## 5. Retry a reply

Ada's laptop sends a reply. The server commits it, but the connection drops before Ada receives the response shown here.

```http
PUT /nntp3/0.1/groups/g7/articles/ae86e3fc-1645-4470-b7da-8fec295b0ef1 HTTP/1.1
Authorization: Bearer ADA

{"parent":"c96d920a-9a48-4280-a046-532be1328177","body":"Saturday at nine?"}

HTTP/1.1 201 Created

{"id":"ae86e3fc-1645-4470-b7da-8fec295b0ef1"}
```

After verifying her server, account and membership, she retries the identical request. The server returns the existing ID. There is one reply in the thread.

```http
PUT /nntp3/0.1/groups/g7/articles/ae86e3fc-1645-4470-b7da-8fec295b0ef1 HTTP/1.1
Authorization: Bearer ADA

{"parent":"c96d920a-9a48-4280-a046-532be1328177","body":"Saturday at nine?"}

HTTP/1.1 200 OK

{"id":"ae86e3fc-1645-4470-b7da-8fec295b0ef1"}
```

Her laptop catches up and goes to sleep at `C2`. Her own reply starts read.

```http
POST /nntp3/0.1/groups/g7/sync HTTP/1.1
Authorization: Bearer ADA

{"since":"C1"}

HTTP/1.1 200 OK

{
  "changes":[
    {
      "id":"ae86e3fc-1645-4470-b7da-8fec295b0ef1",
      "thread":"c96d920a-9a48-4280-a046-532be1328177",
      "parent":"c96d920a-9a48-4280-a046-532be1328177",
      "subject":"When should we meet?",
      "author":{"id":"u2","name":"Ada"},
      "published":"2026-12-13T18:02:00Z",
      "read":true
    }
  ],
  "state":"C2","more":false
}
```

## 6. Pick up on another device

The operator issues a separate session for Ada's phone. It repeats discovery, verifies account `u2` and lists the same membership `m2`. Ada opens the original article using its saved link.

```http
GET /nntp3/0.1/me HTTP/1.1
Authorization: Bearer PHONE

HTTP/1.1 200 OK

{"account":{"id":"u2","name":"Ada"},"canCreateGroups":false}
```

```http
GET /nntp3/0.1/groups/g7/articles/c96d920a-9a48-4280-a046-532be1328177 HTTP/1.1
Authorization: Bearer PHONE

HTTP/1.1 200 OK

{
  "id":"c96d920a-9a48-4280-a046-532be1328177",
  "thread":"c96d920a-9a48-4280-a046-532be1328177",
  "parent":null,
  "subject":"When should we meet?",
  "author":{"id":"u1","name":"Nathan"},
  "published":"2026-12-13T18:01:00Z",
  "read":false,
  "body":"I can bring the seedlings."
}
```

Her phone marks it read. This updates Ada's private history only.

```http
PUT /nntp3/0.1/groups/g7/articles/c96d920a-9a48-4280-a046-532be1328177/read HTTP/1.1
Authorization: Bearer PHONE

{"read":true}

HTTP/1.1 204 No Content
```

Nathan reads Ada's suggestion and replies directly to it. The conversation keeps the original root ID.

```http
GET /nntp3/0.1/groups/g7/articles/ae86e3fc-1645-4470-b7da-8fec295b0ef1 HTTP/1.1
Authorization: Bearer OWNER

HTTP/1.1 200 OK

{
  "id":"ae86e3fc-1645-4470-b7da-8fec295b0ef1",
  "thread":"c96d920a-9a48-4280-a046-532be1328177",
  "parent":"c96d920a-9a48-4280-a046-532be1328177",
  "subject":"When should we meet?",
  "author":{"id":"u2","name":"Ada"},
  "published":"2026-12-13T18:02:00Z",
  "read":false,
  "body":"Saturday at nine?"
}
```

```http
PUT /nntp3/0.1/groups/g7/articles/e35bced0-1c76-41dd-b768-049e644ffea8 HTTP/1.1
Authorization: Bearer OWNER

{"parent":"ae86e3fc-1645-4470-b7da-8fec295b0ef1","body":"Nine is perfect. Meet at the gate."}

HTTP/1.1 201 Created

{"id":"e35bced0-1c76-41dd-b768-049e644ffea8"}
```

On reconnect, Ada's laptop discovers the same server and verifies her login and group list. It resumes from `C2` with a one-entry page to show how pagination works. The first change replaces its cached read flag.

```http
POST /nntp3/0.1/groups/g7/sync HTTP/1.1
Authorization: Bearer ADA

{"since":"C2","limit":1}

HTTP/1.1 200 OK

{
  "changes":[
    {
      "id":"c96d920a-9a48-4280-a046-532be1328177",
      "thread":"c96d920a-9a48-4280-a046-532be1328177",
      "parent":null,
      "subject":"When should we meet?",
      "author":{"id":"u1","name":"Nathan"},
      "published":"2026-12-13T18:01:00Z",
      "read":true
    }
  ],
  "state":"C3","more":true
}
```

The laptop commits `C3` with the flag, then asks for the next page. It has one unread article.

```http
POST /nntp3/0.1/groups/g7/sync HTTP/1.1
Authorization: Bearer ADA

{"since":"C3","limit":1}

HTTP/1.1 200 OK

{
  "changes":[
    {
      "id":"e35bced0-1c76-41dd-b768-049e644ffea8",
      "thread":"c96d920a-9a48-4280-a046-532be1328177",
      "parent":"ae86e3fc-1645-4470-b7da-8fec295b0ef1",
      "subject":"When should we meet?",
      "author":{"id":"u1","name":"Nathan"},
      "published":"2026-12-13T18:04:00Z",
      "read":false
    }
  ],
  "state":"C4","more":false
}
```

## 7. Remove access

Nathan checks the active membership and removes it.

```http
GET /nntp3/0.1/groups/g7/memberships HTTP/1.1
Authorization: Bearer OWNER

HTTP/1.1 200 OK

{
  "memberships":[
    {"id":"m1","role":"owner","account":{"id":"u1","name":"Nathan"},"expires":null},
    {"id":"m2","role":"writer","account":{"id":"u2","name":"Ada"},"expires":null}
  ]
}
```

```http
DELETE /nntp3/0.1/groups/g7/memberships/m2 HTTP/1.1
Authorization: Bearer OWNER

HTTP/1.1 204 No Content
```

Ada's laptop polls with its last good cursor. Her phone still has a saved link. Neither request reveals whether the group exists.

```http
POST /nntp3/0.1/groups/g7/sync HTTP/1.1
Authorization: Bearer ADA

{"since":"C4"}

HTTP/1.1 404 Not Found

{"error":"not_found"}
```

```http
GET /nntp3/0.1/groups/g7/articles/c96d920a-9a48-4280-a046-532be1328177 HTTP/1.1
Authorization: Bearer PHONE

HTTP/1.1 404 Not Found

{"error":"not_found"}
```

The account still works. A complete list confirms that Ada no longer has the group. Both readers discard the former membership's cached view. No server can erase a copy Ada exported earlier.

```http
GET /nntp3/0.1/groups HTTP/1.1
Authorization: Bearer ADA

HTTP/1.1 200 OK

{"groups":[]}
```

[Check the exchange offline](../conformance/README.md) · [Return to Draft 0.1](../README.md)
