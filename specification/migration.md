# Moving from wire version 0.2 to 0.3

Wire 0.3 replaces per-group distribution with one immutable [server mode](model.md#one-mode-per-server). Find the earlier formats at Git revisions `74e6751` (0.2) and `b0f6dd1` (0.1).

## Upgrade privately

1. Back up storage and retain server, account, group and membership IDs, articles and read flags for private data. Treat a legacy local installation as private. Resolve duplicate local group names by renaming with IDs before serving 0.3. Never merge groups or silently reassign a grant.
2. Keep former mixed installations offline until collections are separated. Keep limited-distribution archives confidential. Do not relay, republish, re-sign or reclassify old history. Start a distinct empty public server with new credentials for new public discussions.
3. Set up separate 0.3 profiles, caches, upload state and draft queues. Never retry a previous version’s write on a new server. Keep `federation-2` records and cursors separate. The signing format, prefix and hashes changed.
4. Use `HELLO 0.3` over TCP/TLS or the configured HTTPS discovery URL. Require a recognized mode and pin it to the identity. Verify the mode before sending a secret. Never downgrade a public server to older reader semantics.

```json
{
  "serverID": "s1",
  "mode": "private",
  "versions": {
    "0.3": {"basePath":"/garden/api/0.3","extensions":["sync-wait-1"]}
  }
}
```

The native response omits `basePath`. The same core commands now cover all groups. Public servers require `"redistribute":true` on POST and include `originServerID` in articles and summaries. [Public federation](federation/README.md) is optional.
