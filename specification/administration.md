# Group administration

The operator provisions the first account, permission to create groups and an initial session locally. The operator must be able to issue a fresh session for an existing account and invalidate any session or disable any account. The local interface is implementation-defined. No public signup, email service or global account is required.

## Groups

`POST /groups` takes `{"name":"local.garden"}`. Require `canCreateGroups`, otherwise return `403`. A name is 1–128 ASCII bytes matching `^[a-z][a-z0-9-]*(\.[a-z][a-z0-9-]*)*$`. Names are labels and may repeat. This avoids disclosing private names through creation conflicts. Identify a group by its ID.

Create a private group and the creator's owner membership together. Return `201` and the new group as seen by this account.

```json
{"id":"g7","name":"local.garden","membershipID":"m1","role":"owner"}
```

See [reader access](reader/access.md#list-memberships) for the group list, roles and permissions.

## Invite

`POST /groups/{g}/memberships` takes `{"role":"writer"}` or `{"role":"reader"}`. Only the owner may issue an invitation. Return `201` with a new pending membership ID, role, single-use secret and a future expiration time.

```json
{"id":"m2","role":"writer","invite":"INVITE","expires":"2026-12-14T18:00:00Z"}
```

Return the secret only in this response. The owner shares the discovery URL and secret through a trusted channel so the recipient can [join](reader/access.md#join). Possession is enough to join. The name supplied later is a label chosen by the recipient. A server must limit invitation lifetimes and attempts to redeem them.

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

After removal, omit the group from lists and return `404 not_found` for all its operations, even with a previously valid article ID or cursor. Keep the account, other memberships and published articles intact. A new invitation creates a new membership with fresh reading state. See [synchronization](reader/synchronization.md) for cache handling.
