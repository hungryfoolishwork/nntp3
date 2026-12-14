# From a terminal post to an HTTPS retry

Ada enrolled both endpoints of one board. Her terminal and phone have separate sessions for account `u1` and the same current membership `m1` in group `g7`. Each checked the server certificate. Here `>` marks the client and `<` the server. Omit the markers on the wire. Tokens and IDs are illustrative.

## Terminal

```text
< 200 NNTP3 ready
> HELLO 0.1
< 200 {"server":"s1","versions":["0.1"],"extensions":["wait-1"]}
> AUTH TOKEN
< 200 {"account":{"id":"u1","name":"Ada"},"canCreateGroups":true}
> GROUPS
< 200 {"groups":[{"id":"g7","name":"local.garden","membership":"m1","role":"owner"}]}
> SYNC g7
< 200 {"changes":[],"state":"C1","more":false}
> POST g7 257a28cc-d803-4d9a-bf13-8b25a65e4f83 {"subject":"Seed swap","body":"Bring seeds."}
```

The server commits the article. The connection drops before Ada receives the `201` reply. Her reader saved the ID and exact submission before writing.

## Retry over HTTPS

Ada explicitly chooses her separately enrolled HTTPS endpoint. The reader verifies server `s1`, account `u1`, group `g7` and membership `m1`. Here and below, routine HTTP framing is omitted.

```http
PUT /nntp3/0.1/groups/g7/articles/257a28cc-d803-4d9a-bf13-8b25a65e4f83 HTTP/1.1
Host: board.example
Authorization: Bearer PHONE
Content-Type: application/json

{"subject":"Seed swap","body":"Bring seeds."}

HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"id":"257a28cc-d803-4d9a-bf13-8b25a65e4f83"}
```

The `200` confirms an identical retry. The server preserves the original author, time and reading state.

## Reconnect

The terminal repeats discovery and authentication. It can continue from `C1`. An attempt to reuse the ID with different content fails. No duplicate appears.

```text
< 200 NNTP3 ready
> HELLO 0.1
< 200 {"server":"s1","versions":["0.1"],"extensions":["wait-1"]}
> AUTH TOKEN
< 200 {"account":{"id":"u1","name":"Ada"},"canCreateGroups":true}
> SYNC g7 {"since":"C1"}
< 200 {"changes":[{"id":"257a28cc-d803-4d9a-bf13-8b25a65e4f83","thread":"257a28cc-d803-4d9a-bf13-8b25a65e4f83","parent":null,"subject":"Seed swap","author":{"id":"u1","name":"Ada"},"published":"2026-12-14T08:00:00Z","read":true}],"state":"C2","more":false}
> POST g7 257a28cc-d803-4d9a-bf13-8b25a65e4f83 {"subject":"Seed swap","body":"Changed."}
< 409 {"error":"conflict"}
> SYNC g7 {"since":"C2"}
< 200 {"changes":[],"state":"C2","more":false}
> QUIT
< 205 Goodbye
```

QUIT leaves Ada's token usable. LOGOUT would revoke the token presented on this connection. Her phone's separate session stays active.

[Command reference](../specification/0010-native.md) · [Run the independent client](../conformance/README.md#try-native-tls)
