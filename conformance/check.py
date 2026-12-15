"""Check the worked conversations in Markdown. No server or network required."""

import argparse
import hashlib
import json
import re
import unittest
from datetime import datetime
from pathlib import Path
from uuid import UUID

if __package__:
    from .line import operation, endpoint
    from .live import capabilities, decode, discovery_url
else:
    from line import operation, endpoint
    from live import capabilities, decode, discovery_url

ROOT = Path(__file__).resolve().parents[1]


class DraftExamples(unittest.TestCase):
    def test_discovery(self):
        self.assertEqual(discovery_url("https://board.example/garden/discovery").path, "/garden/discovery")
        for url in ("http://board.example/d", "https://user@board.example/d",
                    "https://board.example/d?secret", "https://board.example/d#part"):
            with self.subTest(url=url), self.assertRaises(argparse.ArgumentTypeError):
                discovery_url(url)

        with self.assertRaises(ValueError):
            decode('{"versions":{"0.3":{},"0.3":{}}}')
        chapter = (ROOT / "specification/migration.md").read_text()
        doc = decode(re.search(r"```json\n(.*?)\n```", chapter, re.S)[1])
        doc["versions"]["future"] = {"basePath": "/other", "extensions": ["future-only"]}
        self.assertEqual(capabilities(doc), {"basePath": "/garden/api/0.3", "extensions": ["sync-wait-1"]})
        for path in ("", "//other", "https://other/api", "/a/../b", "/a%2fb", "/api/", "/a?b", "/a#b"):
            doc["versions"]["0.3"]["basePath"] = path
            with self.subTest(path=path), self.assertRaises(AssertionError):
                capabilities(doc)
        del doc["versions"]["0.3"]
        with self.assertRaises(AssertionError):
            capabilities(doc)

    def test_long_poll_timeout(self):
        chapter = (ROOT / "specification/extensions/long-polling.md").read_text()
        query, result = re.search(r"```text\n> SYNC g7 (.*?)\n< 200 (.*?)\n```", chapter).groups()
        self.assertEqual(decode(query), {"since": "C2", "limit": 50, "wait": 15})
        self.assertEqual(decode(result), {"changes": [], "cursor": "C2", "more": False})

    def test_line_conversation(self):
        self.assertEqual(endpoint("nntp://[::1]:7443").port, 7443)
        for bad in ("nntp://board", "nntp://user@board:9", "nntp://board:9/path", "https://board:9"):
            with self.assertRaises(argparse.ArgumentTypeError):
                endpoint(bad)
        native = (ROOT / "examples/line.md").read_text()
        web = (ROOT / "examples/private-group.md").read_text()
        pairs = re.findall(r"^> (.*?)\n< (\d+)(.*?)$", native, re.M)
        blocks = re.findall(r"```http\n(.*?)\n```", web, re.S)
        self.assertEqual(len(pairs), len(blocks) + 1)
        for block in blocks:
            request, response = block.split("\n\nHTTP/1.1 ", 1)
            headers, _, data = request.partition("\n\n")
            method, url, _ = headers.splitlines()[0].split()
            body = response.partition("\n\n")[2]
            result = decode(body) if body else None
            if url == "/nntp3/discovery":
                expected = "HELLO 0.3"
                del result["versions"]["0.3"]["basePath"]
            elif url.endswith("/me"):
                expected = "AUTH " + headers.split("Bearer ")[1]
            else:
                expected = operation(method, url.removeprefix("/nntp3/0.3"), decode(data) if data else None)
            if pairs[0][0] == "AUTH ADA":
                _, status, identity = pairs.pop(0)
                self.assertEqual(status, "200")
                self.assertEqual(decode(identity)["account"]["id"], "u2")
            cmd, code, reply = pairs.pop(0)
            self.assertEqual(cmd, expected)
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
        self.assertEqual(opening[:2], ["< 200 NNTP3 ready", "> HELLO 0.3"])
        hello = decode(opening[2][6:])
        self.assertEqual(capabilities(hello, line=True)["extensions"], ["sync-wait-1"])
        self.assertEqual(recovery[-2:], ["> QUIT", "< 205 Goodbye"])
        for line in opening + recovery:
            if line.startswith("< ") and "{" in line:
                self.assertIsInstance(decode(line[6:]), dict)
        _, verb, group, aid, post = opening[-1].split(" ", 4)
        self.assertEqual(verb, "POST")
        [grant] = decode(opening[6][6:])["groups"]
        self.assertEqual((group, decode(post)["membershipID"]), (grant["id"], grant["membershipID"]))
        self.assertEqual(UUID(aid).version, 4)
        request, reply = re.search(r"```http\n(.*?)\n```", example, re.S)[1].split("\n\nHTTP/1.1 ")
        self.assertEqual(request.splitlines()[0],
                         f"PUT /nntp3/0.3/groups/{group}/articles/{aid} HTTP/1.1")
        self.assertEqual(decode(request.split("\n\n")[1]), decode(post))
        self.assertTrue(reply.startswith("200 OK\n"))
        self.assertEqual(decode(reply.split("\n\n")[1]), {"id": aid})
        resume, page, changed, error, poll, quiet = recovery[5:-2]
        before, after = decode(opening[-2][6:]), decode(page[6:])
        self.assertEqual(resume, f'> SYNC {group} ' + json.dumps(
            {"since": before["cursor"]}, separators=(",", ":")))
        self.assertEqual([item["article"]["id"] for item in after["changes"]], [aid])
        self.assertEqual(after["changes"][0]["article"]["subject"], decode(post)["subject"])
        self.assertEqual(after["changes"][0]["reader"], {"read": True})
        self.assertTrue(changed.startswith(f"> POST {group} {aid} "))
        self.assertNotEqual(decode(changed.split(" ", 4)[4]), decode(post))
        self.assertEqual(error, '< 409 {"error":"conflict"}')
        self.assertEqual(decode(poll.split(" ", 3)[3]), {"since": after["cursor"], "wait": 1})
        self.assertEqual(decode(quiet[6:]), dict(after, changes=[]))

    def test_server_modes(self):
        versions = {"0.3": {"extensions": []}}
        private = {"serverID": "alpha", "mode": "private", "versions": versions}
        capabilities(private, line=True)
        for mode in (None, "", "restricted", "PUBLIC"):
            with self.assertRaises(AssertionError):
                capabilities(dict(private, mode=mode), line=True)
        versions["0.3"]["extensions"] = ["federation-3"]
        with self.assertRaises(AssertionError):
            capabilities(private, line=True)
        capabilities(dict(private, mode="public"), line=True)

    def test_charters(self):
        chapter = (ROOT / "specification/extensions/charters.md").read_text()
        exchanges = re.findall(r"^> (.*?)\n< 200 (.*)$", chapter, re.M)
        charter = "/groups/g7/charter"
        root = "c96d920a-9a48-4280-a046-532be1328177"
        pin = "/groups/g7/pins/" + root
        self.assertEqual([cmd for cmd, _ in exchanges], [
            operation("GET", charter, None),
            operation("POST", charter, {"revision": 0, "title": "Seed exchange"}),
            operation("PUT", pin, {}),
            operation("DELETE", pin, None),
        ])
        initial, edit, pinned, cleared = [decode(body) for _, body in exchanges]
        self.assertEqual(initial, dict(id="g7", name="local.garden", revision=0, pinnedThreads=[]))
        self.assertEqual(edit, dict(initial, revision=1, title="Seed exchange"))
        self.assertEqual(pinned, dict(edit, revision=2, pinnedThreads=[root]))
        self.assertEqual(cleared, dict(edit, revision=3))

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
        draft = (ROOT / "ietf/draft-borror-nntp3-federation-04.md").read_text()
        self.assertIn(record, [decode(b) for b in re.findall(r"~~~json\n(.*?)\n~~~", draft, re.S)])
        raw = json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), fixture["recordHash"])

    def test_federation(self):
        fixture = decode((ROOT / "conformance/testdata/federation.json").read_text())
        draft = (ROOT / "ietf/draft-borror-nntp3-federation-04.md").read_text()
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
        self.assertIn('> PEER 0.3 cedar', example)
        self.assertIn('< 200 {"serverID":"bravo","protocol":"federation-3"}', example)
        self.assertEqual(len(blocks), 3)
        common = {"protocol": record["format"], "sharedGroupID": record["sharedGroupID"]}
        chapter = (ROOT / "specification/federation/README.md").read_text()
        post = decode(re.search(r"```json\n(.*?)\n```", chapter, re.S)[1])
        self.assertIs(post["redistribute"], True)
        self.assertIn("membershipID", post)
        self.assertNotIn("audience", post)
        self.assertNotIn("distribution", post)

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
        line, _, data = response.partition("\n\n")
        self.assertEqual(int(line.split()[0]), status, path)
        if status == 204:
            self.assertEqual(data, "")
            return None
        result = decode(data)
        self.assertIsInstance(result, dict)
        return result

    def test_private_group(self):
        example = (ROOT / "examples/private-group.md").read_text(encoding="utf-8")
        self.blocks = re.findall(r"```http\n(.*?)\n```", example, re.S)
        count = len(self.blocks)
        call = self.exchange
        server = call("GET", "/nntp3/discovery", None, 200)
        self.assertEqual(set(server), {"serverID", "mode", "versions"})
        self.assertIn("0.3", server["versions"])
        version = capabilities(server)
        self.assertEqual(version["extensions"], [])
        api = version["basePath"]
        owner = call("GET", api + "/me", "OWNER", 200)
        self.assertIs(owner["canCreateGroups"], True)
        groups = api + "/groups"
        group = call("POST", groups, "OWNER", 201, {"name": "local.garden"})
        self.assertEqual(group["role"], "owner")
        self.assertEqual(group["name"], "local.garden")
        base = groups + "/" + group["id"]
        members = base + "/memberships"
        invite = call("POST", members, "OWNER", 201, {"role": "writer"})
        self.assertEqual(invite["role"], "writer")
        self.assertNotEqual(invite["id"], group["membershipID"])
        join = {"invite": invite["invite"], "name": "Ada"}
        ada = call("POST", api + "/join", None, 201, join)
        token = ada["token"]
        self.assertNotEqual(ada["account"]["id"], owner["account"]["id"])
        self.assertEqual(ada["account"]["name"], join["name"])
        self.assertEqual(call("POST", api + "/join", None, 400, join), {"error": "invalid_invite"})
        visible = dict(group, membershipID=invite["id"], role=invite["role"])
        self.assertEqual(ada["group"], visible)
        self.assertEqual(call("GET", groups, token, 200), {"groups": [visible]})

        articles = base + "/articles/"
        sync = base + "/sync"
        summaries = {}

        def publish(session, submission, retry=False):
            article = self.blocks[0].splitlines()[0].split()[1].split("/")[-1]
            membership = group if session == "OWNER" else visible
            submission = dict(submission, membershipID=membership["membershipID"])
            uid = UUID(article)
            self.assertEqual((str(uid), uid.version), (article, 4))
            self.assertNotIn(article, summaries)
            for status in ([201, 200] if retry else [201]):
                result = call("PUT", articles + article, session, status, submission)
                self.assertEqual(result, {"id": article})
            return article

        def page(query, article, author, parent, read, more=False):
            result = call("POST", sync, token, 200, query)
            self.assertIs(result["more"], more)
            self.assertNotEqual(result["cursor"], query.get("since"))
            self.assertRegex(result["cursor"], r"^[A-Za-z0-9_-]{1,512}$")
            self.assertEqual(len(result["changes"]), 1)
            change = result["changes"][0]
            timestamp = change["article"]["publishedAt"]
            datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%SZ")
            expected = dict(id=article, threadID=root, parentID=parent, subject=post["subject"],
                            author=author, publishedAt=timestamp)
            self.assertEqual(change, {"article": expected, "reader": {"read": read}})
            if article in summaries:
                self.assertEqual(change["article"], summaries[article]["article"])
            summaries[article] = change
            return result["cursor"]

        post = {"subject": "When should we meet?", "body": "I can bring the seedlings."}
        root = publish("OWNER", post)
        cursor = page({}, root, owner["account"], None, False)
        preview = call("GET", articles + root, token, 200)
        self.assertEqual(preview, dict(summaries[root], article=dict(summaries[root]["article"], body=post["body"])))
        reply = {"parentID": root, "body": "Saturday at nine?"}
        second = publish(token, reply, retry=True)
        cursor = page({"since": cursor}, second, ada["account"], root, True)
        phone = call("GET", api + "/me", "PHONE", 200)
        self.assertEqual(phone, {"account": ada["account"], "canCreateGroups": False})
        self.assertEqual(call("GET", articles + root, "PHONE", 200), preview)
        call("PUT", articles + root + "/read", "PHONE", 204, {"membershipID": invite["id"], "read": True})
        received = call("GET", articles + second, "OWNER", 200)
        self.assertEqual(received, {"article": dict(summaries[second]["article"], body=reply["body"]),
                                    "reader": {"read": False}})
        third = publish("OWNER", {"parentID": second, "body": "Nine is perfect. Meet at the gate."})
        cursor = page({"since": cursor, "limit": 1}, root, owner["account"], None, True, more=True)
        cursor = page({"since": cursor, "limit": 1}, third, owner["account"], second, False)
        self.assertEqual([k for k, v in summaries.items() if not v["reader"]["read"]], [third])

        listing = call("GET", members, "OWNER", 200)
        self.assertCountEqual(listing["memberships"], [
            dict(id=group["membershipID"], role="owner", account=owner["account"], expires=None),
            dict(id=invite["id"], role="writer", account=ada["account"], expires=None),
        ])
        call("DELETE", members + "/" + invite["id"], "OWNER", 204)
        hidden = {"error": "not_found"}
        self.assertEqual(call("POST", sync, token, 404, {"since": cursor}), hidden)
        self.assertEqual(call("GET", articles + root, "PHONE", 404), hidden)
        self.assertEqual(call("GET", groups, token, 200), {"groups": []})
        new = call("POST", members, "OWNER", 201, {"role": "writer"})
        self.assertNotEqual(new["id"], invite["id"])
        joined = call("POST", api + "/join", "PHONE", 200, {"invite": new["invite"]})
        self.assertEqual(joined, {"account": ada["account"], "group": dict(visible, membershipID=new["id"])})
        delayed = self.blocks[0].splitlines()[0].split()[1].split("/")[-1]
        self.assertEqual(UUID(delayed).version, 4)
        self.assertNotIn(delayed, summaries)
        stale = {"membershipID": invite["id"], "parentID": third, "body": "I will bring extra pots."}
        self.assertEqual(call("PUT", articles + delayed, token, 409, stale), {"error": "membership_changed"})
        self.assertEqual(call("POST", sync, token, 409, {"since": cursor}), {"error": "reset"})
        self.assertFalse(self.blocks, "unchecked exchanges at end of example")
        print(f"Checked {count} request/response pairs from {ROOT.name}/examples/private-group.md")


if __name__ == "__main__":
    unittest.main()
