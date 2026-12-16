# Accounts and groups

Start with [discovery](../transports/line.md#open-a-connection) and an operator-issued session or an [invitation](../administration.md#invite). A session identifies the account. An account belongs to the server, not to a group. On a public server anyone can also [read without an account](#read-without-an-account).

## Accounts

Every account on a server can list every group, read all retained history and post in any group. On a private server the server is the privacy boundary. A discussion for a different audience needs a separate server. A public server has no reading boundary. No core operation sends articles to another server.

The operator hands out two permissions per account. `canCreateGroups` allows [CREATE](../administration.md#groups). `canInvite` allows [INVITE, INVITES and UNINVITE](../administration.md#invite). The first account has both. A new account has neither. Neither permission changes what an account can read or post.

## Sessions

A session represents one account on one server. Tokens expire at a server-chosen time and can be revoked earlier. Send `AUTH token` once after HELLO or a successful anonymous JOIN. Recheck authorization for each command, including on an open connection. Reject a disabled account's requests and invalidate its sessions. Re-enabling the account does not revive old tokens.

| Request | Result |
| --- | --- |
| `ME` | `200` with `{"account":{"id":"u1","name":"Nathan"},"canCreateGroups":true,"canInvite":true}` |
| `LOGOUT` | Invalidate the calling session and return `204`. Other devices keep their sessions. |

AUTH returns the same identity as ME. Both booleans are required. Compare the account ID with the expected account before reusing saved data. When a session expires, obtain another through the operator. Device pairing and automated renewal are open questions.

## Join

Submit the secret to `JOIN object` on the issuing server after discovery. Omit AUTH and send `{"invite":"INVITE","name":"Ada"}`. Only a client with no session can redeem an invitation, and doing so creates the account. Return `201` with the new account and its first session.

```json
{
  "account": {"id":"u2","name":"Ada"},
  "token": "ADA",
  "expires": "2027-01-12T18:00:00Z"
}
```

The result names no group. Authenticate with the token, then list the groups. Names contain 1–128 UTF-8 bytes, at least one non-whitespace character and no ASCII controls or DEL. A new account has both permissions false.

Check the secret, expiration and pending status, create the account and its first session and consume the invitation in one atomic operation. A used, expired, withdrawn or unknown secret gets `400 invalid_invite`. The first successful redemption wins concurrent attempts. A JOIN that carries a valid session gets `409 conflict` and leaves the invitation pending. Never create a second account for that person or merge two accounts silently. An invalid supplied session always gets `401`. After an uncertain redemption, ask the operator to recover access instead of automatically creating another account.

## List groups

`GROUPS` returns `200` with a `groups` array containing one group view for every group on the server, in any order. A group view is exactly `id` and `name`. A server with no groups returns `{"groups":[]}`. This draft returns the complete list in one response.

```json
{"groups":[{"id":"g7","name":"local.garden"}]}
```

Every group operation is open to every authenticated, enabled account. On a public server the reading operations are also open [without an account](#read-without-an-account). `404 not_found` means only that the group, article, parent or file does not exist. A new group appears to everyone without notice. Refresh the list on reconnect and periodically. When a group vanishes from a complete list, [drop its view, cache and cursor](synchronization.md#recovery).

## Read without an account

On a public server, anyone who can reach the server can read without an account. On a private server nothing changes. Everything except discovery and JOIN needs a session. A discovered `mode` of `public` is what tells a client that anonymous reading is available. No discovery field or extension name announces it.

Anonymous means no AUTH on the line protocol and no Authorization header over HTTPS. A supplied token that is invalid, expired, revoked or belongs to a disabled account still gets `401 unauthorized`. Never fall back to anonymous access for a bad token.

An anonymous reader on a public server can send these commands.

| Command | HTTPS | Note |
| --- | --- | --- |
| `GROUPS` | `GET /groups` | The complete list, same shape |
| `SYNC g` / `SYNC g object` | `POST /groups/{g}/sync` | Same options: `since`, `limit`, and `wait` with [sync-wait-1](../extensions/long-polling.md) |
| `ARTICLE g id` | `GET /groups/{g}/articles/{id}` | |
| `DOWNLOAD g id hash` | `GET /groups/{g}/articles/{id}/attachments/{sha256}` | With [attachments-3](../extensions/attachments.md) |
| `CHARTER g` | `GET /groups/{g}/charter` | With [charter-2](../extensions/charters.md). The whole record, including owners |
| `FINGER g u` | `GET /groups/{g}/profiles/{u}` | With [profiles-1](../extensions/profiles.md). Only a profile whose `redistribute` is true. Any other profile returns `404 not_found`, the same as an unknown one |

Everything else sent without a session gets `401 unauthorized`, on public and private servers alike. That means ME, LOGOUT, CREATE, INVITE, INVITES, UNINVITE, POST, READ, UPLOAD, CHARTER with an object, PIN, UNPIN, OWNER, DISOWN, FINGER with no arguments and PLAN. [JOIN](#join) is still sent without a session on both kinds of server, and discovery stays anonymous.

Decide first whether the caller is authenticated or, on a public server, whether the operation is open to anonymous readers. An anonymous caller on a private server gets `401` before any lookup, so nothing reveals whether a group or article exists. After that the ordinary rules apply. An unknown group, article or file gets `404`, malformed input gets `400` and a bad cursor gets `409 reset`.

The server keeps no state for anonymous readers. Shapes do not change. Every article and every sync summary still carries a `reader` object, and for an anonymous reader it is always `{"read":false}`. The anonymous [sync](synchronization.md) stream contains publications only. Each article appears once, in publication order, and a read-flag change never appears. Snapshot and paging rules are the same.

An anonymous cursor is bound to the server and the group and to no account. An account's cursor presented without a session, or an anonymous cursor presented with a session, gets `409 reset`.

Check that the discovered mode is `public` before reading anonymously. A client may keep its own read marks for anonymous reading locally. They never reach the server. Keep an anonymous cache separate from any account's cache on the same server. A person who later joins starts their account with the server's read state, which is everything unread except their own posts. Do not upload local anonymous read marks automatically.

Posting still needs an account, and an account still needs an invitation. Consent to redistribution, both permissions, group owners and invitations are unchanged.

In this exchange a reader lists and reads on a public server without AUTH. AUTH may still follow later on the same connection, exactly as it may follow JOIN. The final `401` closes the connection.

```text
< 200 NNTP3 ready
> HELLO 0.4
< 200 {"serverID":"s9","mode":"public","versions":{"0.4":{"extensions":[]}}}
> GROUPS
< 200 {"groups":[{"id":"g3","name":"local.garden"}]}
> SYNC g3
< 200 {"changes":[{"article":{"id":"c96d920a-9a48-4280-a046-532be1328177","threadID":"c96d920a-9a48-4280-a046-532be1328177","parentID":null,"subject":"When should we meet?","author":{"id":"u1","name":"Nathan"},"publishedAt":"2026-12-14T10:00:00Z","originServerID":"s9"},"reader":{"read":false}}],"cursor":"P1","more":false}
> READ g3 c96d920a-9a48-4280-a046-532be1328177 true
< 401 {"error":"unauthorized"}
```

## Lose access

The operator can [disable an account](../administration.md#disable-an-account). Every request that presents one of its sessions then gets `401 unauthorized` on every transport. On a private server that ends all access. On a public server the person can still [read without an account](#read-without-an-account), like anyone else. The same is true after a session expires or is revoked. On `401`, stop authenticated work until enrolled again. Never replay queued writes automatically. `LOGOUT` or an operator revoking one session ends that device only. A disabled account keeps its ID, articles, read flags and cursors, so a new session after re-enabling continues where the old one stopped.
