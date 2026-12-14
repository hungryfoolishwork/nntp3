"""Check the worked conversations in Markdown. No server or network required."""

import hashlib
import json
import re
import unittest
from datetime import datetime
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def decode(body):
    return json.loads(body, object_pairs_hook=unique_object)


class DraftExamples(unittest.TestCase):
    def test_json_blocks(self):
        for chapter in sorted((ROOT / "specification").glob("*.md")):
            for body in re.findall(r"```json\n(.*?)\n```", chapter.read_text(encoding="utf-8"), re.S):
                with self.subTest(chapter=chapter.name, body=body):
                    self.assertIsInstance(decode(body), dict)

    def test_native_retry(self):
        example = (ROOT / "examples/native.md").read_text()
        first, again = re.findall(r"```text\n(.*?)\n```", example, re.S)
        opening, recovery = first.splitlines(), again.splitlines()
        self.assertEqual(opening[:5], recovery[:5])
        self.assertEqual(opening[:2], ["< 200 NNTP3 ready", "> HELLO 0.1"])
        self.assertIn("0.1", decode(opening[2][6:])["versions"])
        self.assertEqual(recovery[-2:], ["> QUIT", "< 205 Goodbye"])
        for line in opening + recovery:
            if line.startswith("< ") and "{" in line:
                self.assertIsInstance(decode(line[6:]), dict)
        _, verb, group, aid, post = opening[-1].split(" ", 4)
        self.assertEqual(verb, "POST")
        self.assertEqual(UUID(aid).version, 4)
        request, reply = re.search(r"```http\n(.*?)\n```", example, re.S)[1].split("\n\nHTTP/1.1 ")
        self.assertEqual(request.splitlines()[0],
                         f"PUT /nntp3/0.1/groups/{group}/articles/{aid} HTTP/1.1")
        self.assertEqual(decode(request.split("\n\n")[1]), decode(post))
        self.assertTrue(reply.startswith("200 OK\n"))
        self.assertEqual(decode(reply.split("\n\n")[1]), {"id": aid})
        resume, page, changed, error, poll, quiet = recovery[5:-2]
        before, after = decode(opening[-2][6:]), decode(page[6:])
        self.assertEqual(resume, f'> SYNC {group} ' + json.dumps(
            {"since": before["state"]}, separators=(",", ":")))
        self.assertEqual([item["id"] for item in after["changes"]], [aid])
        self.assertEqual(after["changes"][0]["subject"], decode(post)["subject"])
        self.assertTrue(changed.startswith(f"> POST {group} {aid} "))
        self.assertNotEqual(decode(changed.split(" ", 4)[4]), decode(post))
        self.assertEqual(error, '< 409 {"error":"conflict"}')
        self.assertEqual(decode(poll.split(" ", 3)[3]), {"since": after["state"]})
        self.assertEqual(decode(quiet[6:]), dict(after, changes=[]))

    def test_federation(self):
        fixture = decode((ROOT / "conformance/testdata/federation.json").read_text())
        draft = (ROOT / "ietf/draft-borror-nntp3-federation-00.md").read_text()
        example = (ROOT / "examples/federation.md").read_text()
        record = fixture["envelope"]["record"]
        self.assertIn(record, [decode(b) for b in re.findall(r"~~~json\n(.*?)\n~~~", draft, re.S)])
        # For this vector the keys are ASCII and there are no numeric fields.
        canonical = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        self.assertEqual(hashlib.sha256(canonical.encode()).hexdigest(), fixture["recordHash"])
        for key in ("publicKey", "recordHash"):
            self.assertIn(fixture[key], draft)
            self.assertIn(fixture[key], example)
        self.assertIn(fixture["envelope"]["signature"], draft.replace("\n", ""))

        def message(text, first_line):
            head, data = text.split("\n\n", 1)
            self.assertEqual(head.splitlines()[0], first_line)
            self.assertIn("Content-Type: application/json", head.splitlines())
            self.assertIn(f"Content-Length: {len(data.encode())}", head.splitlines())
            if first_line.startswith("HTTP/"):
                self.assertIn("Cache-Control: no-store", head.splitlines())
            return decode(data)

        blocks = re.findall(r"```http\n(.*?)\n```", example, re.S)
        self.assertEqual(len(blocks), 3)
        common = {"protocol": record["format"], "community": record["community"]}
        chapter = (ROOT / "specification/0009-federation.md").read_text()
        private = decode(re.search(r"```json\n(.*?)\n```", chapter, re.S)[1])
        self.assertEqual(private["audience"], ["alpha", "bravo"])
        self.assertEqual(private["distribution"], "federated-private")
        self.assertNotEqual(private["community"], common["community"])
        for n, block in enumerate(blocks):
            request, response = block.split("\n\nHTTP/1.1 ", 1)
            sent = message(request, "POST /pull HTTP/1.1")
            if n == 2:
                self.assertEqual(sent, {**common, "community": private["community"], "since": "B1"})
                self.assertEqual(message("HTTP/1.1 " + response, "HTTP/1.1 404 Not Found"),
                                 {"error": "not_found"})
            else:
                self.assertEqual(sent, {**common, **({"limit": 1} if n == 0 else {"since": "B1"})})
                self.assertEqual(message("HTTP/1.1 " + response, "HTTP/1.1 200 OK"),
                                 {**common, "records": [fixture["envelope"]] if n == 0 else [],
                                  "state": "B1", "more": False})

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
        server = call("GET", "/nntp3", None, 200)
        self.assertEqual(set(server), {"server", "versions", "extensions"})
        self.assertIn("0.1", server["versions"])
        api = "/nntp3/0.1"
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
        self.assertNotEqual(invite["id"], group["membership"])
        join = {"invite": invite["invite"], "name": "Ada"}
        ada = call("POST", api + "/join", None, 201, join)
        token = ada["token"]
        self.assertNotEqual(ada["account"]["id"], owner["account"]["id"])
        self.assertEqual(ada["account"]["name"], join["name"])
        self.assertEqual(call("POST", api + "/join", None, 400, join), {"error": "invalid_invite"})
        visible = dict(group, membership=invite["id"], role=invite["role"])
        self.assertEqual(call("GET", groups, token, 200), {"groups": [visible]})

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
            self.assertIs(result["more"], more)
            self.assertNotEqual(result["state"], query.get("since"))
            self.assertRegex(result["state"], r"^[A-Za-z0-9_-]{1,512}$")
            self.assertEqual(len(result["changes"]), 1)
            change = result["changes"][0]
            datetime.strptime(change["published"], "%Y-%m-%dT%H:%M:%SZ")
            expected = dict(id=article, thread=root, parent=parent, subject=post["subject"],
                            author=author, published=change["published"], read=read)
            self.assertEqual(change, expected)
            if article in summaries:
                self.assertEqual(change, dict(summaries[article], read=read))
            summaries[article] = change
            return result["state"]

        post = {"subject": "When should we meet?", "body": "I can bring the seedlings."}
        root = publish("OWNER", post)
        cursor = page({}, root, owner["account"], None, False)
        preview = call("GET", articles + root, token, 200)
        self.assertEqual(preview, dict(summaries[root], body=post["body"]))
        reply = {"parent": root, "body": "Saturday at nine?"}
        second = publish(token, reply, retry=True)
        cursor = page({"since": cursor}, second, ada["account"], root, True)
        phone = call("GET", api + "/me", "PHONE", 200)
        self.assertEqual(phone, {"account": ada["account"], "canCreateGroups": False})
        self.assertEqual(call("GET", articles + root, "PHONE", 200), preview)
        call("PUT", articles + root + "/read", "PHONE", 204, {"read": True})
        received = call("GET", articles + second, "OWNER", 200)
        self.assertEqual(received, dict(summaries[second], body=reply["body"], read=False))
        third = publish("OWNER", {"parent": second, "body": "Nine is perfect. Meet at the gate."})
        cursor = page({"since": cursor, "limit": 1}, root, owner["account"], None, True, more=True)
        cursor = page({"since": cursor, "limit": 1}, third, owner["account"], second, False)
        self.assertEqual([k for k, v in summaries.items() if not v["read"]], [third])

        listing = call("GET", members, "OWNER", 200)
        self.assertCountEqual(listing["memberships"], [
            dict(id=group["membership"], role="owner", account=owner["account"], expires=None),
            dict(id=invite["id"], role="writer", account=ada["account"], expires=None),
        ])
        call("DELETE", members + "/" + invite["id"], "OWNER", 204)
        hidden = {"error": "not_found"}
        self.assertEqual(call("POST", sync, token, 404, {"since": cursor}), hidden)
        self.assertEqual(call("GET", articles + root, "PHONE", 404), hidden)
        self.assertEqual(call("GET", groups, token, 200), {"groups": []})
        self.assertFalse(self.blocks, "unchecked exchanges at end of example")
        print(f"Checked {count} request/response pairs from {ROOT.name}/examples/private-group.md")


if __name__ == "__main__":
    unittest.main()
