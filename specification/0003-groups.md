# 0003 · Accounts and groups

The operator provisions the first account, permission to create groups and an initial session locally. The operator must be able to issue a fresh session for an existing account and invalidate any session or disable any account. The local interface is implementation-defined. No public signup, email service or global account is required.

## Sessions

A session represents one account on one server. Tokens expire at a server-chosen time and can be revoked earlier. Authenticate each request independently, including requests on an open connection. Reject a disabled account's requests and invalidate its sessions. Re-enabling the account does not revive old tokens.

| Request | Result |
| --- | --- |
| `GET /me` | `200` with `{"account":{"id":"u1","name":"Nathan"},"canCreateGroups":true}` |
| `DELETE /session` | Invalidate the calling session and return `204`. Other devices keep their sessions. |

Compare the account ID with the expected account before reusing saved data. When a session expires, obtain another through the operator. Device pairing and automated renewal are open questions.

## Groups

`POST /groups` takes `{"name":"local.garden"}`. Require `canCreateGroups`, otherwise return `403`. A name is 1–128 ASCII bytes matching `^[a-z][a-z0-9-]*(\.[a-z][a-z0-9-]*)*$`. Names are labels and may repeat. This avoids disclosing private names through creation conflicts. Identify a group by its ID.

Create a private group and the creator's owner membership together. Return `201` and the new group as seen by this account.

```json
{"id":"g7","name":"local.garden","membership":"m1","role":"owner"}
```

`GET /groups` returns `200` with a `groups` array containing exactly one such entry for each active membership of this account, in any order. A signed-in account with no memberships gets `{"groups":[]}`. No names, counts or hierarchy hints from other groups appear. This draft returns the complete list in one response.

| Role | Read history and set personal read flags | Publish and reply | Invite, list and remove members |
| --- | --- | --- | --- |
| `reader` | Yes | No | No |
| `writer` | Yes | Yes | No |
| `owner` | Yes | Yes | Yes |

Membership grants access to all retained history of that group. Creating groups conveys no membership elsewhere. A role in `local` conveys no rights in `local.garden`. No core operation distributes articles outside the server.

## Invite

`POST /groups/{g}/memberships` takes `{"role":"writer"}` or `{"role":"reader"}`. Only the owner may issue an invitation. Return `201` with a new pending membership ID, role, single-use secret and a future expiration time.

```json
{"id":"m2","role":"writer","invite":"INVITE","expires":"2026-12-14T18:00:00Z"}
```

Return the secret only in this response. The owner shares the origin and secret through a trusted channel. Possession is enough to join. The name supplied later is a label chosen by the recipient. A server must limit invitation lifetimes and attempts to redeem them.

## Join

Submit the secret to `POST /join` on the issuing origin after discovery.

| Recipient | Request | Success |
| --- | --- | --- |
| New account | No Authorization header. Send `{"invite":"INVITE","name":"Ada"}`. | `201` with `{"account":{"id":"u2","name":"Ada"},"token":"ADA","expires":"2027-01-12T18:00:00Z"}` |
| Existing account | Authenticate normally. Send `{"invite":"INVITE"}`. | `200` with `{"account":{"id":"u2","name":"Ada"}}`. Keep the current session. |

Names contain 1–128 UTF-8 bytes, at least one non-space character and no ASCII control characters. New accounts lack group creation rights. An invalid supplied session always gets `401`. Never silently create a second account.

Check the secret, expiration and pending status, create the account and session if needed, activate the membership and consume the invitation in one atomic operation. A used, expired, revoked or unknown secret gets `400 invalid_invite`. An existing member attempting to join again with a fresh invitation gets `409 conflict` and leaves it pending. The first successful redemption wins concurrent attempts. After an uncertain redemption, ask the operator to recover access instead of automatically creating another account.

## Inspect and revoke

Only an owner can call `GET /groups/{g}/memberships`. Return `200` with a `memberships` array. Include the owner, active members and unexpired pending invitations. Here is the response while Ada's invitation is pending.

```json
{
  "memberships": [
    {"id":"m1","role":"owner","account":{"id":"u1","name":"Nathan"},"expires":null},
    {"id":"m2","role":"writer","account":null,"expires":"2026-12-14T18:00:00Z"}
  ]
}
```

On redemption the same membership ID acquires an account and `expires` becomes null. Session expiration does not end membership.

`DELETE /groups/{g}/memberships/{m}` removes a pending invitation or active membership in that group. Only the owner can remove it. Return `204` on success, `409 conflict` for the owner membership and `404` for a missing, expired or unrelated ID. This draft has one owner and no ownership transfer.

**The removal takes effect across all sessions before success is acknowledged.** Order competing writes and revocations atomically. A write cannot commit against a removed grant. Recheck authorization when preparing each response, including paginated sync and duplicate PUTs. Responses already sent and copies already downloaded cannot be withdrawn.

After removal, omit the group from lists and return `404 not_found` for all its operations, even with a previously valid article ID or cursor. Keep the account, other memberships and published articles intact. A new invitation creates a new membership with fresh reading state. See [synchronization](0005-synchronization.md) for cache handling.
