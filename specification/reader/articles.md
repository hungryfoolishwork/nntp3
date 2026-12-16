# Articles and threads

An article belongs to one group. There is no global lookup by article ID. Every command names the group that holds the article.

## Publish

Generate a fresh random [UUIDv4](https://www.rfc-editor.org/rfc/rfc9562.html#section-5.4) in lowercase canonical form. Save it with the draft before making a request. Send `POST g id object`. Any account may post in any group. Choose exactly one form.

On a public server, explain that anyone receiving the publication can redistribute it. Require explicit consent **before uploading files or sending an article**. Add `"redistribute":true` to each public submission, including replies and retries. A public server rejects a missing or non-true acknowledgement with `400 invalid_request`. Private servers reject this field. Keep the mode and exact acknowledgement with any draft. A change of destination requires a fresh decision.

Public articles and summaries include `originServerID`, the stable ID of the server where the article was first published. Retain and show it with the author, including on imported articles. Private articles omit it.

The next two examples use a private server.

**Start a thread**

```json
{"subject":"When should we meet?","body":"I can bring the seedlings."}
```

**Reply to an article in the same group**

```json
{"parentID":"c96d920a-9a48-4280-a046-532be1328177","body":"Saturday at nine?"}
```

A subject is 1–512 UTF-8 bytes on one line. A body is 1–65,536 UTF-8 bytes of plain text. Both must contain some non-whitespace text. Reject ASCII controls, including DEL, except for LF and tab in the body. Accept no client-supplied author, timestamp, read flag, thread ID or markup type. Render text as untrusted data.

For a root, set `parentID` to null and `threadID` to its ID. For a reply, the parent must already exist in this group. Return `404` if it does not, without checking another group. Inherit the parent's subject and thread ID. This rule also covers replies to replies. The parent links determine structure even if several threads have identical subjects.

The server records the authenticated author and current publication time. Commit the article and its visibility to sync atomically. Initialize it as read for the publishing account and unread for every other account, including accounts created later. Return `201` with `{"id":"c96d920a-9a48-4280-a046-532be1328177"}`, using the submitted ID.

## Retry a lost response

Repeat the same POST with the saved ID and content. After normal access checks, serialize competing submissions for that group and ID.

| Existing record | Result |
| --- | --- |
| None | Create once and return `201` |
| Same author account and identical decoded submission | Return `200` with the original ID. Preserve the time and every read flag. Emit no change. |
| Any other author or content | Return `409 conflict`. Leave the existing article untouched. |

Compare submitted strings exactly, ignoring JSON whitespace and key order. A reply's submitted content includes its parent. Scope conflict checks to the destination group. The same ID in another group never matters. Clients must generate globally unique IDs but still use the full group path.

## Retrieve

`ARTICLE g id` returns `200` with the following object. Every field is required. The article **summary** used in [sync](synchronization.md) contains all the same fields except `article.body`.

```json
{
  "article": {
    "id": "c96d920a-9a48-4280-a046-532be1328177",
    "threadID": "c96d920a-9a48-4280-a046-532be1328177",
    "parentID": null,
    "subject": "When should we meet?",
    "author": {
      "id": "u1",
      "name": "Nathan"
    },
    "publishedAt": "2026-12-13T18:01:00Z",
    "body": "I can bring the seedlings."
  },
  "reader": {
    "read": false
  }
}
```

Only `reader.read` varies by reader. It belongs to the requesting account. For a reader [without an account](access.md#read-without-an-account) on a public server it is always false. ARTICLE neither changes it nor advances sync. Return `404` for an absent article. To populate a cached summary, merge the immutable body without overwriting newer synchronized flags.

## Mark read or unread

Use `READ g id true` or `READ g id false`. The flag belongs to the requesting account, and any account may set its own. READ needs a session on both kinds of server. Without one it gets `401 unauthorized`, and an anonymous reader keeps any read marks locally. Return `204`, or `404` for an absent article. The last committed value wins across devices. Changing the value produces one change for this account alone. Repeating the current value succeeds silently.

Opening a preview, following a link or downloading bodies in the background must never cause an automatic read update. A client should send it only for an intentional read or explicit change. After an uncertain write, sync and reconcile before overwriting a choice made on another device.
