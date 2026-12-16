"""Check the worked conversations in Markdown. No server or network required."""

import argparse
import hashlib
import json
import re
import unittest
from datetime import datetime
from http import HTTPStatus
from pathlib import Path
from uuid import UUID

if __package__:
    from .line import operation, endpoint
    from .live import capabilities, decode, discovery_url
else:
    from line import operation, endpoint
    from live import capabilities, decode, discovery_url

ROOT = Path(__file__).resolve().parents[1]
FEDERATION_DRAFT = ROOT / "ietf/draft-borror-nntp3-federation-05.md"


class DraftExamples(unittest.TestCase):
    def test_discovery(self):
        self.assertEqual(discovery_url("https://board.example/garden/discovery").path, "/garden/discovery")
        for url in ("http://board.example/d", "https://user@board.example/d",
                    "https://board.example/d?secret", "https://board.example/d#part"):
            with self.subTest(url=url), self.assertRaises(argparse.ArgumentTypeError):
                discovery_url(url)

        with self.assertRaises(ValueError):
            decode('{"versions":{"0.4":{},"0.4":{}}}')
        chapter = (ROOT / "specification/migration.md").read_text()
        doc = decode(re.search(r"```json\n(.*?)\n```", chapter, re.S)[1])
        entry = {"basePath": "/garden/api/0.4", "extensions": ["sync-wait-1"]}
        self.assertEqual(doc, {"serverID": "s1", "mode": "private", "versions": {"0.4": entry}})
        doc["versions"]["future"] = {"basePath": "/other", "extensions": ["future-only"]}
        self.assertEqual(capabilities(doc), entry)
        for path in ("", "//other", "https://other/api", "/a/../b", "/a%2fb", "/api/", "/a?b", "/a#b"):
            doc["versions"]["0.4"]["basePath"] = path
            with self.subTest(path=path), self.assertRaises(AssertionError):
                capabilities(doc)
        doc["versions"]["0.3"] = dict(doc["versions"].pop("0.4"), basePath="/garden/api/0.3")
        with self.assertRaises(AssertionError):
            capabilities(doc)

    def test_long_poll_timeout(self):
        chapter = (ROOT / "specification/extensions/long-polling.md").read_text()
        query, result = re.search(r"```text\n> SYNC g7 (.*?)\n< 200 (.*?)\n```", chapter).groups()
        self.assertEqual(decode(query), {"since": "C2", "limit": 50, "wait": 15})
        self.assertEqual(decode(result), {"changes": [], "cursor": "C2", "more": False})

    def test_retired_terms(self):
        for name in ("line.md", "private-group.md", "native.md", "federation.md"):
            example = (ROOT / "examples" / name).read_text(encoding="utf-8")
            with self.subTest(example=name):
                self.assertNotRegex(example, r"(?i:\bmember|\breadmi)|\brole\b|\bREMOVE\b|\b0\.3\b")

    def identity(self, me, allowed):
        self.assertEqual(set(me), {"account", "canCreateGroups", "canInvite"})
        self.assertEqual(set(me["account"]), {"id", "name"})
        self.assertIs(me["canCreateGroups"], allowed)
        self.assertIs(me["canInvite"], allowed)
        return me["account"]

    def test_line_conversation(self):
        self.assertEqual(endpoint("nntp://[::1]:7443").port, 7443)
        for bad in ("nntp://board", "nntp://user@board:9", "nntp://board:9/path", "https://board:9"):
            with self.assertRaises(argparse.ArgumentTypeError):
                endpoint(bad)
        native = (ROOT / "examples/line.md").read_text()
        web = (ROOT / "examples/private-group.md").read_text()
        pairs = []
        for device, text in re.findall(r"^(?:(\w+)\n\n)?```text\n(.*?)\n```", native, re.M | re.S):
            pairs += [(device, *pair) for pair in re.findall(r"^> (.*?)\n< (\d+)(.*?)$", text, re.M)]
        self.assertEqual(len(pairs), len(re.findall(r"^> ", native, re.M)))
        devices = {"": "Anonymous", "OWNER": "Owner", "ADA": "Ada", "ADA2": "Ada", "PHONE": "Phone"}
        blocks = re.findall(r"```http\n(.*?)\n```", web, re.S)
        self.assertEqual(len(pairs), len(blocks) + 1)
        for block in blocks:
            request, response = block.split("\n\nHTTP/1.1 ", 1)
            headers, _, data = request.partition("\n\n")
            method, url, _ = headers.splitlines()[0].split()
            token = headers.partition("Authorization: Bearer ")[2]
            sender = devices[token]
            body = response.partition("\n\n")[2]
            result = decode(body) if body else None
            if url == "/nntp3/discovery":
                expected, sender = "HELLO 0.4", ""
                del result["versions"]["0.4"]["basePath"]
            elif url.endswith("/me"):
                expected = "AUTH " + token
            else:
                expected = operation(method, url.removeprefix("/nntp3/0.4"), decode(data) if data else None)
            if pairs[0][1] == "AUTH ADA":
                device, _, status, me = pairs.pop(0)
                self.assertEqual((device, status), ("Ada", "200"))
                self.assertEqual(self.identity(decode(me), False), {"id": "u2", "name": "Ada"})
            device, cmd, code, reply = pairs.pop(0)
            self.assertEqual(cmd, expected)
            self.assertEqual(device, sender, cmd)
            self.assertEqual(code, response[:3])
            self.assertEqual(decode(reply) if reply else None, result)
        self.assertFalse(pairs)

    def test_json_blocks(self):
        for chapter in sorted((ROOT / "specification").rglob("*.md")):
            for body in re.findall(r"```json\n(.*?)\n```", chapter.read_text(encoding="utf-8"), re.S):
                with self.subTest(chapter=chapter.name, body=body):
                    self.assertIsInstance(decode(body), dict)

    def test_native_retry(self):
        example = (ROOT / "examples/native.md").read_text()
        first, again = re.findall(r"```text\n(.*?)\n```", example, re.S)
        opening, recovery = first.splitlines(), again.splitlines()
        self.assertEqual(opening[:5], recovery[:5])
        self.assertEqual(opening[:2], ["< 200 NNTP3 ready", "> HELLO 0.4"])
        hello = decode(opening[2][6:])
        self.assertEqual(capabilities(hello, line=True)["extensions"], ["sync-wait-1"])
        self.assertEqual(recovery[-2:], ["> QUIT", "< 205 Goodbye"])
        for line in opening + recovery:
            if line.startswith("< ") and "{" in line:
                self.assertIsInstance(decode(line[6:]), dict)
        author = self.identity(decode(opening[4][6:]), True)
        _, verb, group, aid, post = opening[-1].split(" ", 4)
        self.assertEqual(verb, "POST")
        [listed] = decode(opening[6][6:])["groups"]
        self.assertEqual(set(listed), {"id", "name"})
        self.assertEqual(group, listed["id"])
        self.assertEqual(set(decode(post)), {"subject", "body"})
        self.assertEqual(UUID(aid).version, 4)
        request, reply = re.search(r"```http\n(.*?)\n```", example, re.S)[1].split("\n\nHTTP/1.1 ")
        self.assertEqual(request.splitlines()[0],
                         f"PUT /nntp3/0.4/groups/{group}/articles/{aid} HTTP/1.1")
        self.assertEqual(decode(request.split("\n\n")[1]), decode(post))
        self.assertTrue(reply.startswith("200 OK\n"))
        self.assertEqual(decode(reply.split("\n\n")[1]), {"id": aid})
        resume, page, changed, error, poll, quiet = recovery[5:-2]
        before, after = decode(opening[-2][6:]), decode(page[6:])
        self.assertEqual(resume, f'> SYNC {group} ' + json.dumps(
            {"since": before["cursor"]}, separators=(",", ":")))
        self.assertEqual([item["article"]["id"] for item in after["changes"]], [aid])
        self.assertEqual(after["changes"][0]["article"]["subject"], decode(post)["subject"])
        self.assertEqual(after["changes"][0]["article"]["author"], author)
        self.assertEqual(after["changes"][0]["reader"], {"read": True})
        self.assertTrue(changed.startswith(f"> POST {group} {aid} "))
        self.assertNotEqual(decode(changed.split(" ", 4)[4]), decode(post))
        self.assertEqual(set(decode(changed.split(" ", 4)[4])), set(decode(post)))
        self.assertEqual(error, '< 409 {"error":"conflict"}')
        self.assertEqual(decode(poll.split(" ", 3)[3]), {"since": after["cursor"], "wait": 1})
        self.assertEqual(decode(quiet[6:]), dict(after, changes=[]))

    def test_server_modes(self):
        versions = {"0.4": {"extensions": []}}
        private = {"serverID": "alpha", "mode": "private", "versions": versions}
        capabilities(private, line=True)
        for mode in (None, "", "restricted", "PUBLIC"):
            with self.assertRaises(AssertionError):
                capabilities(dict(private, mode=mode), line=True)
        versions["0.4"]["extensions"] = ["federation-3"]
        with self.assertRaises(AssertionError):
            capabilities(private, line=True)
        capabilities(dict(private, mode="public"), line=True)

    def test_charters(self):
        chapter = (ROOT / "specification/extensions/charters.md").read_text()
        exchanges = re.findall(r"^> (.*?)\n< 200 (.*)$", chapter, re.M)
        self.assertEqual(len(exchanges), len(re.findall(r"^> ", chapter, re.M)))
        charter = "/groups/g7/charter"
        root = "c96d920a-9a48-4280-a046-532be1328177"
        pin = "/groups/g7/pins/" + root
        nathan, ada = {"id": "u1", "name": "Nathan"}, {"id": "u2", "name": "Ada"}
        owner = "/groups/g7/owners/" + ada["id"]
        self.assertEqual([cmd for cmd, _ in exchanges], [
            operation("GET", charter, None),
            operation("POST", charter, {"revision": 0, "title": "Seed exchange"}),
            operation("PUT", pin, {}),
            operation("DELETE", pin, None),
            operation("PUT", owner, {}),
            operation("DELETE", owner, None),
        ])
        records = [decode(body) for _, body in exchanges]
        initial, edit, pinned, cleared, shared, restored = records
        self.assertEqual(initial, dict(id="g7", name="local.garden", revision=0, owners=[nathan],
                                       pinnedThreads=[]))
        self.assertEqual(edit, dict(initial, revision=1, title="Seed exchange"))
        self.assertEqual(pinned, dict(edit, revision=2, pinnedThreads=[root]))
        self.assertEqual(cleared, dict(edit, revision=3))
        self.assertEqual(shared, dict(edit, revision=4, owners=[nathan, ada]))
        self.assertEqual(restored, dict(edit, revision=5))
        order = ["id", "name", "revision", "title", "owners", "pinnedThreads"]
        for record in records:
            self.assertEqual(list(record), [field for field in order if field in record])

    def test_profiles(self):
        chapter = (ROOT / "specification/extensions/profiles.md").read_text()
        exchanges = re.findall(r"^> (.*?)\n< 200 (.*)$", chapter, re.M)
        self.assertEqual([cmd for cmd, _ in exchanges], [
            operation("GET", "/me/profile", None),
            operation("PUT", "/me/profile", {"plan": "Collecting seeds."}),
            operation("GET", "/groups/g7/profiles/u2", None),
            operation("PUT", "/me/profile", {}),
            operation("PUT", "/me/profile", {"plan": "Collecting seeds.", "redistribute": True}),
        ])
        empty, update, lookup, clear, public = [decode(body) for _, body in exchanges]
        self.assertEqual(update, dict(empty, revision=1, plan="Collecting seeds."))
        self.assertEqual(lookup, update)
        self.assertEqual(clear, dict(empty, revision=2))
        self.assertEqual(public, dict(update, originServerID="alpha", redistribute=True))
        fixture = decode((ROOT / "conformance/testdata/profile.json").read_text())
        record = fixture["envelope"]["record"]
        draft = FEDERATION_DRAFT.read_text()
        self.assertIn(record, [decode(b) for b in re.findall(r"~~~json\n(.*?)\n~~~", draft, re.S)])
        raw = json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), fixture["recordHash"])

    def test_federation(self):
        fixture = decode((ROOT / "conformance/testdata/federation.json").read_text())
        draft = FEDERATION_DRAFT.read_text()
        example = (ROOT / "examples/federation.md").read_text()
        record = fixture["envelope"]["record"]
        self.assertEqual(set(record), {"format", "alg", "keyID", "originServerID", "sharedGroupID",
                                       "article", "parentHash"})
        self.assertEqual(set(record["article"]), {"id", "threadID", "parentID", "publishedAt",
                                                  "subject", "author", "body"})
        self.assertIn(record, [decode(b) for b in re.findall(r"~~~json\n(.*?)\n~~~", draft, re.S)])
        # For this vector the keys are ASCII and there are no numeric fields.
        canonical = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        self.assertEqual(hashlib.sha256(canonical.encode()).hexdigest(), fixture["recordHash"])
        for key in ("publicKey", "recordHash"):
            self.assertIn(fixture[key], draft)
            self.assertIn(fixture[key], example)
        self.assertIn(fixture["envelope"]["signature"], draft.replace("\n", ""))

        blocks = re.findall(r"```text\n> PULL (.*?)\n< (\d+) (.*?)\n```", example)
        self.assertIn('> PEER 0.4 cedar', example)
        self.assertIn('< 200 {"serverID":"bravo","protocol":"federation-3"}', example)
        self.assertEqual(len(blocks), 3)
        common = {"protocol": record["format"], "sharedGroupID": record["sharedGroupID"]}
        chapter = (ROOT / "specification/federation/README.md").read_text()
        self.assertEqual(set(re.findall(r"PEER (\S+) bravo", chapter)), {"0.4"})
        post = decode(re.search(r"```json\n(.*?)\n```", chapter, re.S)[1])
        self.assertNotIn("membershipID", post)
        self.assertNotIn("audience", post)
        self.assertNotIn("distribution", post)
        self.assertIs(post["redistribute"], True)
        self.assertEqual(post, {"subject": "School garden", "body": "Who can water on Friday?",
                                "redistribute": True})

        for n, (request, status, response) in enumerate(blocks):
            sent = decode(request)
            self.assertEqual(status, "404" if n == 2 else "200")
            if n == 2:
                self.assertEqual(sent, {**common, "sharedGroupID": "3e5b6eb5-9259-45a4-a9cf-632df21f5031", "since": "B1"})
                self.assertEqual(decode(response),
                                 {"error": "not_found"})
            else:
                self.assertEqual(sent, {**common, **({"limit": 1} if n == 0 else {"since": "B1"})})
                self.assertEqual(decode(response),
                                 {**common, "records": [fixture["envelope"]] if n == 0 else [],
                                  "cursor": "B1", "more": False})

    def exchange(self, method, path, token, status, body=None):
        self.assertTrue(self.blocks, f"missing {method} {path}")
        request, response = self.blocks.pop(0).split("\n\nHTTP/1.1 ")
        headers, _, data = request.partition("\n\n")
        expected = [f"{method} {path} HTTP/1.1"]
        if token:
            expected.append(f"Authorization: Bearer {token}")
        self.assertEqual(headers.splitlines(), expected)
        self.assertEqual(decode(data) if data else None, body)
        head, _, data = response.partition("\n\n")
        expected = [f"{status} {HTTPStatus(status).phrase}"]
        if status == 401:
            expected.append("WWW-Authenticate: Bearer")
        self.assertEqual(head.splitlines(), expected, path)
        if status == 204:
            self.assertEqual(data, "")
            return None
        result = decode(data)
        self.assertIsInstance(result, dict)
        return result

    def test_https_conversation(self):
        example = (ROOT / "examples/private-group.md").read_text(encoding="utf-8")
        self.blocks = re.findall(r"```http\n(.*?)\n```", example, re.S)
        count = len(self.blocks)
        call = self.exchange
        stamp = "%Y-%m-%dT%H:%M:%SZ"
        server = call("GET", "/nntp3/discovery", None, 200)
        self.assertEqual(set(server), {"serverID", "mode", "versions"})
        self.assertEqual(server["mode"], "private")
        self.assertEqual(list(server["versions"]), ["0.4"])
        version = capabilities(server)
        self.assertEqual(version, {"basePath": "/nntp3/0.4", "extensions": []})
        api = version["basePath"]
        nathan = self.identity(call("GET", api + "/me", "OWNER", 200), True)
        groups = api + "/groups"
        group = call("POST", groups, "OWNER", 201, {"name": "local.garden"})
        self.assertEqual(set(group), {"id", "name"})
        self.assertEqual(group["name"], "local.garden")
        base = groups + "/" + group["id"]
        invitations = api + "/invitations"

        def invite():
            issued = call("POST", invitations, "OWNER", 201, {})
            self.assertEqual(set(issued), {"id", "invite", "expires"})
            datetime.strptime(issued["expires"], stamp)
            return issued

        first = invite()
        join = {"invite": first["invite"], "name": "Ada"}
        joined = call("POST", api + "/join", None, 201, join)
        self.assertEqual(set(joined), {"account", "token", "expires"})
        datetime.strptime(joined["expires"], stamp)
        ada, token = joined["account"], joined["token"]
        self.assertEqual(set(ada), {"id", "name"})
        self.assertNotEqual(ada["id"], nathan["id"])
        self.assertEqual(ada["name"], join["name"])
        self.assertNotIn(token, ("OWNER", "PHONE", "ADA2", first["invite"]))
        self.assertEqual(call("POST", api + "/join", None, 400, join), {"error": "invalid_invite"})
        self.assertEqual(call("GET", groups, token, 200), {"groups": [group]})

        articles = base + "/articles/"
        sync = base + "/sync"
        summaries = {}

        def publish(session, submission, retry=False):
            article = self.blocks[0].splitlines()[0].split()[1].split("/")[-1]
            uid = UUID(article)
            self.assertEqual((str(uid), uid.version), (article, 4))
            self.assertNotIn(article, summaries)
            for status in ([201, 200] if retry else [201]):
                result = call("PUT", articles + article, session, status, submission)
                self.assertEqual(result, {"id": article})
            return article

        def page(query, article, author, parent, read, more=False):
            result = call("POST", sync, token, 200, query)
            self.assertEqual(set(result), {"changes", "cursor", "more"})
            self.assertIs(result["more"], more)
            self.assertNotEqual(result["cursor"], query.get("since"))
            self.assertRegex(result["cursor"], r"^[A-Za-z0-9_-]{1,512}$")
            self.assertEqual(len(result["changes"]), 1)
            change = result["changes"][0]
            timestamp = change["article"]["publishedAt"]
            datetime.strptime(timestamp, stamp)
            expected = dict(id=article, threadID=root, parentID=parent, subject=post["subject"],
                            author=author, publishedAt=timestamp)
            self.assertEqual(change, {"article": expected, "reader": {"read": read}})
            if article in summaries:
                self.assertEqual(change["article"], summaries[article]["article"])
            summaries[article] = change
            return result["cursor"]

        post = {"subject": "When should we meet?", "body": "I can bring the seedlings."}
        root = publish("OWNER", post)
        cursor = page({}, root, nathan, None, False)
        preview = call("GET", articles + root, token, 200)
        self.assertEqual(preview, dict(summaries[root], article=dict(summaries[root]["article"], body=post["body"])))
        reply = {"parentID": root, "body": "Saturday at nine?"}
        second = publish(token, reply, retry=True)
        cursor = page({"since": cursor}, second, ada, root, True)
        self.assertEqual(self.identity(call("GET", api + "/me", "PHONE", 200), False), ada)
        self.assertEqual(call("GET", articles + root, "PHONE", 200), preview)
        call("PUT", articles + root + "/read", "PHONE", 204, {"read": True})
        received = call("GET", articles + second, "OWNER", 200)
        self.assertEqual(received, {"article": dict(summaries[second]["article"], body=reply["body"]),
                                    "reader": {"read": False}})
        third = publish("OWNER", {"parentID": second, "body": "Nine is perfect. Meet at the gate."})
        cursor = page({"since": cursor, "limit": 1}, root, nathan, None, True, more=True)
        cursor = page({"since": cursor, "limit": 1}, third, nathan, second, False)
        self.assertEqual([k for k, v in summaries.items() if not v["reader"]["read"]], [third])

        other = invite()
        for field in ("id", "invite"):
            self.assertNotEqual(other[field], first[field])
        pending = dict(id=other["id"], invitedBy=nathan, expires=other["expires"])
        self.assertEqual(call("GET", invitations, "OWNER", 200), {"invitations": [pending]})
        call("DELETE", invitations + "/" + other["id"], "OWNER", 204)
        denied = {"error": "unauthorized"}
        self.assertEqual(call("POST", sync, token, 401, {"since": cursor}), denied)
        self.assertEqual(call("GET", articles + root, "PHONE", 401), denied)
        self.assertEqual(self.identity(call("GET", api + "/me", "ADA2", 200), False), ada)
        self.assertEqual(call("POST", sync, "ADA2", 200, {"since": cursor}),
                         {"changes": [], "cursor": cursor, "more": False})
        self.assertFalse(self.blocks, "unchecked exchanges at end of example")
        print(f"Checked {count} request/response pairs from {ROOT.name}/examples/private-group.md")


if __name__ == "__main__":
    unittest.main()
