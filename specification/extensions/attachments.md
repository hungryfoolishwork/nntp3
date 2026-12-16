# Attachments

Every attachment inherits the [server mode](../model.md#one-mode-per-server). On public servers obtain consent to redistribute the post and files before the first upload. Only files referenced by an accepted article become eligible for peer transfer. Temporary uploads stay private.

**Optional extension · `attachments-3`**

An account can share a photograph, document or other file with an article. Reading the discussion downloads only text and file descriptions. A reader chooses when to fetch the original bytes. Private files stay on the server and inherit its access rules. In a [shared group](../federation/README.md) the group's distribution rules apply to attached files as well as text.

Advertise `attachments-3` in [HELLO](../transports/line.md). Apply the core TLS, session, cache and error rules to all operations. Clients without support can read the plain-text body and ignore additional metadata. When the server lacks support, a client must tell the author before sending anything and must not silently omit the file.

## 1. Upload the bytes

Compute the lowercase hexadecimal SHA-256 digest of the exact file. Send `UPLOAD g hash n` followed immediately by exactly `n` bytes. Any account may upload to any group. This request is a binary exception to the core JSON format and limit. Here the three bytes are `abc`, without a trailing newline.

```text
> UPLOAD g7 ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad 3
> abc
< 204
```

The arrows label direction. Only the command and status lines have terminators. Read the bytes from the same buffered stream.

Accept 0 through 16,777,216 bytes per file. Check the digest before accepting the upload. Return `400 invalid_request` on mismatch and `413 too_large` over the limit. A group that does not exist gets `404`.

Return `204` for both new and repeat uploads. Record permission for this account to attach those bytes in that group. An upload alone creates no visible article, download grant or notification. Do not expose a global existence check. A hash identifies bytes and never grants access.

## 2. Publish the article

Add an ordered `attachments` array to either [article submission](../reader/articles.md#publish). This opts the post into the extension. Here is the JSON body of a root article.

```json
{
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

Check the entire list before committing. If any bytes are missing, the size disagrees or this account did not upload them to this group, return `409 upload_required`. The client may re-upload and retry with the original article ID. Never create a partial article. The attachment list and order participate in retry equality. An identical retry of an accepted article needs no new upload.

Include the same metadata array under `article.attachments` in full articles and synchronized summaries. Omit it when empty. Store referenced bytes for as long as downloads are offered for the article. Operators may collect unreferenced uploads. Disabling an account cancels its pending upload permissions. Re-enabling it does not restore them.

## 3. Fetch a file deliberately

Send `DOWNLOAD g id hash` to the original server. Any account may download a file referenced by that exact article. On a public server an [anonymous reader](../reader/access.md#read-without-an-account) may too. Without a matching reference on that article return `404 not_found`, even if the bytes exist elsewhere. Return `200 BYTES n` followed by the line terminator and exactly `n` verified bytes. Return `503 unavailable` if a referenced file fails integrity checks.

Clients must verify both size and digest before making the file available. Treat filenames and bytes as untrusted. Use a user-selected destination and prevent unintended overwrites. Never follow a redirect or send a credential to another host. Downloads have no effect on reading state. Disabling an account cannot recall a file someone already saved.
