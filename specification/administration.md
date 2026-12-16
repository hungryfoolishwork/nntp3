# Administration

An account belongs to the server, not to a group. The operator decides who can create groups and who can invite. Every account can already read and post in every group, so no group keeps its own list of people.

## Operator duties

The operator provisions the first account with `canCreateGroups`, `canInvite` and an initial session locally. The operator must be able to issue a fresh session for an existing account, invalidate any session, disable and re-enable any account, and grant or withdraw either permission. When [charter-2](extensions/charters.md) is offered, the operator must also be able to add or remove a group owner. The local interface is implementation-defined. No public signup, email service or global account is required.

A new account has neither permission. Check the caller's current permission on every request. [ME](reader/access.md#sessions) reports both.

## Groups

`CREATE object` takes `{"name":"local.garden"}`. Require `canCreateGroups`, otherwise return `403`. A name is 1–128 ASCII bytes matching `^[a-z][a-z0-9-]*(\.[a-z][a-z0-9-]*)*$`. Names must be unique across that logical server. Authorize creation before checking the name. Atomically reject a duplicate with `409 conflict` and no group metadata. Other servers have independent namespaces. Identify groups by stable IDs even after a rename.

Create the group with the server’s immutable mode. Return `201` and the new group view.

```json
{"id":"g7","name":"local.garden"}
```

The group joins every account's [group list](reader/access.md#list-groups) at once, and every account can read and post in it. On a public server anonymous readers see it too. No notice is sent. This draft has no group deletion.

## Invite

`INVITE` takes no argument. Require `canInvite`, otherwise return `403 forbidden`. Return `201` with a new invitation ID, a single-use secret and a future expiration time.

```json
{"id":"i1","invite":"INVITE","expires":"2026-12-14T18:00:00Z"}
```

Return the secret only in this response. An invitation admits one new account to the server. It names no group and conveys no permission. The inviter shares the trusted endpoint and secret through a trusted channel so the recipient can [join](reader/access.md#join). Possession is enough to join. The name supplied later is a label chosen by the recipient. Every invitation must expire. A server must limit invitation lifetimes and attempts to redeem them.

## List and withdraw invitations

`INVITES` requires `canInvite`. Return `200` with every pending invitation from any inviter, in any order. An invitation is pending until it is redeemed, expires or is withdrawn. Never return the secret here.

```json
{"invitations":[{"id":"i2","invitedBy":{"id":"u1","name":"Nathan"},"expires":"2026-12-14T18:00:00Z"}]}
```

`UNINVITE i` requires `canInvite`. Any account that can invite may withdraw any pending invitation. Check the permission before looking up the ID. Return `204` on success and `404 not_found` for an unknown, redeemed, expired or withdrawn ID. A pending invitation also stops working when its issuer is disabled or loses `canInvite`. Restoring the issuer does not restore it.

## Disable an account

There is no per-group removal. The operator disables an account, which ends all of its access at once. Invalidate its sessions. Every request that presents one of them then gets `401 unauthorized` on every transport, including a waiting SYNC.

On a private server disabling ends all access for that person. On a public server it ends the account's sessions and posting and its use of personal read state. The person can still [read without an account](reader/access.md#read-without-an-account), like anyone else. The same is true of an expired or revoked session. An operator who needs to stop someone reading a public server can only restrict who reaches the listener with network controls. That is outside the protocol.

**Disabling takes effect across all sessions before it is acknowledged.** Order competing writes and the change atomically. A write cannot commit for a disabled account. Recheck the account when preparing each response, including paginated sync and retried publications. Responses already sent and copies already downloaded cannot be withdrawn.

The account keeps its ID, articles, read flags and cursors. Other accounts still see its articles. Re-enabling does not revive old tokens. The operator issues a new session, and a saved cursor continues under it. `LOGOUT` or an operator revoking one session ends that device only. Session expiration does not disable the account. See [synchronization](reader/synchronization.md#recovery) for cache handling.

## Group owners

When [charter-2](extensions/charters.md) is advertised, any account can read the group's title, description, charter, icon, owners and up to five ordered pins with `CHARTER g`. On a public server anyone can read them [without an account](reader/access.md#read-without-an-account). Only an owner of that group can change them or name another owner. The account that creates a group is its first owner. Ownership of one group conveys nothing elsewhere. The dotted name and server mode stay the same.
