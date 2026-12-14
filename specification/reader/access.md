# Accounts and memberships

Start with [discovery](../transports/line.md#open-a-connection) and an operator-issued session or an [invitation](../administration.md#invite). A session identifies the account. Each membership specifies what that account can do in one group.

## Sessions

A session represents one account on one server. Tokens expire at a server-chosen time and can be revoked earlier. Send `AUTH token` once after HELLO or a successful anonymous JOIN. Recheck authorization for each command, including on an open connection. Reject a disabled account's requests and invalidate its sessions. Re-enabling the account does not revive old tokens.

| Request | Result |
| --- | --- |
| `ME` | `200` with `{"account":{"id":"u1","name":"Nathan"},"canCreateGroups":true}` |
| `LOGOUT` | Invalidate the calling session and return `204`. Other devices keep their sessions. |

Compare the account ID with the expected account before reusing saved data. When a session expires, obtain another through the operator. Device pairing and automated renewal are open questions.

## Join

Submit the secret to `JOIN object` on the issuing server after discovery.

For a new account, omit AUTH and send `{"invite":"INVITE","name":"Ada"}`. Return `201` with the new account, activated group view and session.

```json
{
  "account": {"id":"u2","name":"Ada"},
  "group": {"id":"g7","name":"local.garden","membershipID":"m2","role":"writer"},
  "token": "ADA",
  "expires": "2027-01-12T18:00:00Z"
}
```

For an existing account, authenticate normally and send `{"invite":"INVITE"}`. Return `200` with the same `account` and `group` fields only. Keep the current session. In both forms `group` is exactly the entry just activated in the appropriate group list. Its `membershipID` is the pending membership's ID. A join result identifies this one grant even if several groups have the same name. Refresh the full list separately.

Names contain 1–128 UTF-8 bytes, at least one non-whitespace character and no ASCII controls or DEL. New accounts lack group creation rights. An invalid supplied session always gets `401`. Never silently create a second account.

Check the secret, expiration and pending status, create the account and session if needed, activate the membership and consume the invitation in one atomic operation. A used, expired, revoked or unknown secret gets `400 invalid_invite`. An existing member attempting to join again with a fresh invitation gets `409 conflict` and leaves it pending. The first successful redemption wins concurrent attempts. After an uncertain redemption, ask the operator to recover access instead of automatically creating another account.

## List memberships

`GROUPS` returns `200` with a `groups` array containing exactly one group view as shown in the join result for each active membership of this account, in any order. A signed-in account with no memberships gets `{"groups":[]}`. No names, counts or hierarchy hints from other groups appear. This draft returns the complete list in one response.

| Role | Read history and set personal read flags | Publish and reply | Invite, list and remove members |
| --- | --- | --- | --- |
| `reader` | Yes | No | No |
| `writer` | Yes | Yes | No |
| `owner` | Yes | Yes | Yes |

Membership grants access to all retained history of that group. Creating groups conveys no membership elsewhere. A role in `local` conveys no rights in `local.garden`. No core operation distributes articles outside the server.

## Bind a write to a membership

For publication, setting a read flag and staging an upload, supply the `membershipID` saved with the intended group. POST includes it in the object. READ and UPLOAD use `m`. The server checks the session and current membership first. Return `404 not_found` if access has ended. For a visible group, a missing or malformed required ID in JSON gives `400 invalid_request`. A well-formed ID different from the caller's current membership gives `409 membership_changed`. Never look up the supplied ID on another account or return a replacement ID.

Check the match and required role before examining protected objects, including duplicate publications. Serialize the check and commit with [revocation](../administration.md#inspect-and-revoke). A request delayed across removal and readmission must fail even when the new role is identical. On `membership_changed` refresh the list, retire the former view and require a fresh decision before resubmitting work. Never silently substitute the new ID. This precondition confers no authority and stays out of the published article.
