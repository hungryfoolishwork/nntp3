# Personal profiles

With `profiles-1`, a person can share a short plain-text note called a *plan* and a picture. Read the [core definition](../../ietf/draft-borror-nntp3-05.md) and [HTTPS mapping](../transports/https.md). An implementation without this extension can still display an article's original author and initials.

## A complete exchange

Use a verified, authenticated connection advertising `profiles-1`. Here Ada sets a plan on a private server. The note belongs to her account. Any other account on the server can look it up using Ada's author ID in `g7`.

```text
> FINGER
< 200 {"id":"u2","name":"Ada","revision":0,"redistribute":false}
> PLAN {"plan":"Collecting seeds."}
< 200 {"id":"u2","name":"Ada","revision":1,"redistribute":false,"plan":"Collecting seeds."}
> FINGER g7 u2
< 200 {"id":"u2","name":"Ada","revision":1,"redistribute":false,"plan":"Collecting seeds."}
> PLAN {}
< 200 {"id":"u2","name":"Ada","revision":2,"redistribute":false}
```

`FINGER` alone always refers to the authenticated account. There is no directory or display-name query. The two arguments are a local group ID and the author ID as shown on articles in that group. For a local account the group must exist and the account must be enabled. Otherwise return `404 not_found`. Nothing else is checked. For an imported author require a visible article in the group and a verified profile for that author. On a public server an [anonymous reader](../reader/access.md#read-without-an-account) can send `FINGER g u` and receives only a profile whose `redistribute` is true. Any other profile gets `404 not_found`, the same as an unknown one.

## Replace a profile

`PLAN` replaces the entire caller-owned profile. Omitted content is removed. A plan must be nonblank and follow the article body rules, up to 8192 UTF-8 bytes. An optional `avatar` has exactly two fields. `data` is padded standard base64 of a JPEG or PNG up to 256 KiB and 512 × 512 pixels, and `sha256` is the lowercase hexadecimal digest of the decoded bytes. Bound size and dimensions before decoding. The picture travels inline so replacement is atomic and works with no attachment extension. Disable automatic URL loading.

Do not send a name, author ID or revision with PLAN. An unchanged replacement succeeds without advancing the revision. A clear or consent change advances it if the profile changed. Never retry an uncertain update blindly. Read your current profile first. No revision changes an article, an unread count or a sync cursor.

## Sharing with other servers

Even on a public server, profiles stay local by default. For this replacement only, a public author can explicitly authorize redistribution.

```text
> PLAN {"plan":"Collecting seeds.","redistribute":true}
< 200 {"id":"u2","name":"Ada","originServerID":"alpha","revision":1,"redistribute":true,"plan":"Collecting seeds."}
```

Explain that the note and image, including metadata, may travel with every public group the author posts to now or later. Anyone who can reach the server can then read them without an account. Reuse can link aliases across groups. Omitting consent on a later replacement or issuing `PLAN {}` withdraws sharing. Private servers reject the consent field. Peers never see a local-only revision or account ID. See [how peers refresh profiles](../federation/README.md#profiles).

Refresh a profile when opening it. Resolve remote profiles from the local server. Bind any cache to the active server and account, group and author ID. Retire cached views on loss of access. Fall back to the article's stored attribution when the profile is unavailable.
