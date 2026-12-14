# Attachments

**Optional extension · `attachments-2`**

A member can share a photograph, document or other file with an article. Reading the discussion downloads only text and file descriptions. A reader chooses when to fetch the original bytes. Private files stay on the group's server and inherit its access rules. In a [shared group](../federation/README.md) the group's distribution rules apply to attached files as well as text.

Advertise `attachments-2` in [discovery](../transports/https.md). The examples use paths relative to the discovered base path. Apply the core TLS, session, cache and error rules to all operations. Clients without support can read the plain-text body and ignore additional metadata. When the server lacks support, a client must tell the author before sending anything and must not silently omit the file.

## 1. Upload the bytes

As an owner or writer, compute the lowercase hexadecimal SHA-256 digest of the exact file. Send `PUT /groups/{g}/memberships/{m}/uploads/{sha256}` with `Content-Type: application/octet-stream`. Use the uploader's [intended membership ID](../reader/access.md#bind-a-write-to-a-membership) for `{m}`. This request is a binary exception to the core JSON format and limit. Here the three bytes are `abc`, without a trailing newline.

```http
PUT /groups/g7/memberships/m1/uploads/ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad HTTP/1.1
Authorization: Bearer OWNER
Content-Type: application/octet-stream
Content-Length: 3

abc

HTTP/1.1 204 No Content
```

Accept 0 through 16,777,216 bytes per file. Check the digest before accepting the upload. Return `400 invalid_request` on mismatch, `413 too_large` over the limit and `415 unsupported_media_type` for the wrong content type. A reader gets `403`. A nonmember gets `404`.

Return `204` for both new and repeat uploads. Record permission for this particular membership to attach the bytes. An upload alone creates no visible article, download URL or notification. Do not expose a global existence check. A hash identifies bytes and never grants access.

## 2. Publish the article

Add an ordered `attachments` array to either [article submission](../reader/articles.md#publish). This opts the post into the extension. Here is the JSON body of a root article.

```json
{
  "membershipID": "m1",
  "subject": "A file for the reader test",
  "body": "This tiny fixture contains the first three letters of the alphabet.",
  "attachments": [{
    "name": "sample.txt",
    "description": "Three ASCII letters with no newline",
    "size": 3,
    "sha256": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
  }]
}
```

Use 1–8 entries when present. Each entry has exactly the four fields above. Names are display labels, 1–255 UTF-8 bytes, excluding `.`, `..` and either slash. Descriptions are 1–512 UTF-8 bytes. Both follow the subject's text rules. Size is an integer byte count. The digest must be 64 lowercase hexadecimal characters.

Check the entire list before committing. If any bytes are missing, the size disagrees or this membership did not upload them, return `409 upload_required`. The client may re-upload and retry with the original article ID. Never create a partial article. The attachment list and order participate in retry equality. An identical retry of an accepted article needs no new upload.

Include the same metadata array under `article.attachments` in full articles and synchronized summaries. Omit it when empty. Store referenced bytes for as long as downloads are offered for the article. Operators may collect unreferenced uploads. Membership removal cancels pending upload permissions. A new invitation cannot reactivate them.

## 3. Fetch a file deliberately

Send `GET /groups/{g}/articles/{id}/attachments/{sha256}` to the original server. Require both current group membership and a matching reference on that exact article. Otherwise return `404 not_found` even if the bytes exist elsewhere. Return `200` with the verified bytes, `Content-Type: application/octet-stream`, `Content-Disposition: attachment` and `Cache-Control: no-store`. Return `503 unavailable` if a referenced file fails integrity checks.

Clients must verify both size and digest before making the file available. Treat filenames and bytes as untrusted. Use a user-selected destination and prevent unintended overwrites. Never follow a redirect or send a credential to another host. Downloads have no effect on reading state. Removing access cannot recall a file someone already saved.
