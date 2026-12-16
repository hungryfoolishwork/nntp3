# Moving from wire version 0.3 to 0.4

Wire 0.4 replaces per-group memberships with server-wide access. An account belongs to the server. It can list every group, read all retained history and post in any group. On a public server anyone can also read without an account. Nothing has shipped, so 0.4 replaces 0.3 with no compatibility mode. Find the earlier formats at Git revisions `e31c47a` (0.3), `74e6751` (0.2) and `b0f6dd1` (0.1).

| Wire 0.3 | Wire 0.4 |
| --- | --- |
| A membership per account and group, with the role owner, writer or reader | No memberships or roles. A private server is the privacy boundary. |
| Reading needed an account on both kinds of server | Anyone who can reach a public server can [read without an account](reader/access.md#read-without-an-account). A private server still requires a session. |
| `INVITE g object` admitted a person to one group. An existing account could redeem it. | `INVITE` admits one new account to the server. A JOIN that carries a session gets `409 conflict`. |
| `MEMBERS g` and `REMOVE g m` | `INVITES` and `UNINVITE i` for pending invitations. The operator disables an account. |
| `membershipID` in group views, join results, POST and READ. `m` in READ and UPLOAD. | Gone. Use `READ g id true` and `UPLOAD g hash n`. |
| `404` for a group the caller had not joined and `409 membership_changed` | `404` means the object does not exist. A disabled account gets `401`. |
| Read flags, cursors and upload permission per membership | The same state per account |
| Identity with `canCreateGroups` | Identity with `canCreateGroups` and `canInvite` |
| `attachments-2` and `charter-1` | `attachments-3` and `charter-2`, which adds group owners |

`profiles-1`, `sync-wait-1` and `federation-3` keep their names. Peers open with `PEER 0.4`. The signed format, prefix, hashes and test vectors are unchanged.

## Upgrade privately

1. Before serving 0.4, confirm that every account may see every group. Move a discussion for a narrower audience to a separate server. Never widen an audience silently. On a public server, also confirm that anyone who can reach the server may read every group.
2. Back up storage. Retain server, account, group and article IDs, articles and read flags. Drop membership IDs, roles and pending invitations. Give the first account `canInvite`. With `charter-2`, make each group's former owner its first owner.
3. Start each 0.4 client with fresh caches, cursors, upload state and draft queues. Never retry a previous version’s write on a new server.
4. Use `HELLO 0.4` over TCP/TLS or the configured HTTPS discovery URL. Require a recognized mode and pin it to the identity. Verify the mode before sending a secret.

```json
{
  "serverID": "s1",
  "mode": "private",
  "versions": {
    "0.4": {"basePath":"/garden/api/0.4","extensions":["sync-wait-1"]}
  }
}
```

The native response omits `basePath`. Article shapes and public consent are the same as in 0.3. The two modes keep their names, but a public server now lets anyone read without an account.
