"""Exercise an isolated Draft 0.1 installation using only its HTTPS interface."""

import argparse
import hashlib
import http.client
import json
import ssl
import sys
import uuid
from urllib.parse import urlsplit


class Reader:
    def __init__(self, origin, context):
        self.connection = http.client.HTTPSConnection(origin.netloc, context=context, timeout=10)
        self.token = None
        doc = self.call("GET", "/nntp3")
        assert set(doc) == {"server", "versions", "extensions"}
        assert "0.1" in doc["versions"]
        self.server = doc["server"]
        self.extensions = set(doc["extensions"])

    def call(self, method, path, data=None, status=200):
        headers = {}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        if isinstance(data, bytes):
            headers["Content-Type"] = "application/octet-stream"
        elif data is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(data).encode()
        if path != "/nntp3":
            path = "/nntp3/0.1" + path
        self.connection.request(method, path, data, headers)
        response = self.connection.getresponse()
        body = response.read()
        assert response.status == status, (method, path, response.status, status)
        assert "no-store" in response.getheader("Cache-Control", "")
        if status == 401:
            assert response.getheader("WWW-Authenticate", "").startswith("Bearer")
        if status == 204:
            assert not body
            return None
        if status == 200 and response.headers.get_content_type() == "application/octet-stream":
            assert response.getheader("Content-Disposition") == "attachment"
            return body
        assert response.headers.get_content_type() == "application/json"
        return json.loads(body)


def exercise(owner, guest):
    assert guest.server == owner.server
    assert guest.call("GET", "/groups", status=401) == {"error": "unauthorized"}
    author = owner.call("GET", "/me")["account"]
    first = owner.call("POST", "/groups", {"name": "test.garden"}, 201)
    path = "/groups/" + first["id"]
    second = owner.call("POST", "/groups", {"name": "test.garden"}, 201)
    other = "/groups/" + second["id"]
    assert path != other
    grant = owner.call("POST", path + "/memberships", {"role": "writer"}, 201)
    join = {"name": "Ada", "invite": grant["invite"]}
    joined = guest.call("POST", "/join", join, 201)
    assert guest.call("POST", "/join", join, 400) == {"error": "invalid_invite"}
    guest.token = joined["token"]
    assert guest.call("GET", "/groups")["groups"] == [
        dict(first, role="writer", membership=grant["id"])
    ]
    hidden = {"error": "not_found"}
    assert guest.call("POST", other + "/sync", {}, 404) == hidden
    assert guest.call("GET", path + "/memberships", status=403) == {"error": "forbidden"}

    sync = path + "/sync"
    articles = path + "/articles/"
    empty = guest.call("POST", sync, {})
    assert empty["changes"] == [] and empty["more"] is False
    root, reply, nested = [str(uuid.uuid4()) for _ in range(3)]
    post = {"subject": "Garden", "body": "Meet at the gate 🌻"}
    assert owner.call("PUT", articles + root, post, 201) == {"id": root}
    assert owner.call("PUT", articles + root, post) == {"id": root}
    assert owner.call("PUT", articles + root, dict(post, body="changed"), 409) == {"error": "conflict"}
    page = guest.call("POST", sync, {"since": empty["state"]})
    [article] = page["changes"]
    assert article["id"] == root and article["author"] == author and article["read"] is False
    assert "body" not in article
    assert guest.call("GET", articles + root) == dict(article, body=post["body"])
    body = {"parent": root, "body": "Saturday?"}
    guest.call("PUT", articles + reply, body, 201)
    owner.call("PUT", articles + nested, {"parent": reply, "body": "Yes"}, 201)
    last = guest.call("GET", articles + nested)
    assert last["thread"] == root and last["parent"] == reply
    snapshot = guest.call("POST", sync, {"limit": 1})
    assert snapshot["more"] and snapshot["changes"] == [article]
    saved = owner.call("POST", sync, {})["state"]
    for _ in range(2):
        guest.call("PUT", articles + root + "/read", {"read": True}, 204)
    assert owner.call("POST", sync, {"since": saved}) == {"state": saved, "changes": [], "more": False}
    assert owner.call("POST", sync, {"since": page["state"]}, 409) == {"error": "reset"}
    updates = []
    while snapshot["more"]:
        query = {"since": snapshot["state"], "limit": 1}
        snapshot = guest.call("POST", sync, query)
        assert guest.call("POST", sync, query) == snapshot
        [change] = snapshot["changes"]
        updates.append((change["id"], change["read"]))
        assert len(updates) <= 3
    assert updates == [(reply, True), (nested, False), (root, True)]

    if "wait-1" in guest.extensions:
        # The saved position precedes a publication. Even if nothing else
        # happens, the wait must return without waiting for another post.
        assert guest.call("POST", path + "/wait", {"since": empty["state"]}) == {"changed": True}

    attachment = None
    if "attachments-1" in guest.extensions:
        data = b"abc"
        digest = hashlib.sha256(data).hexdigest()
        upload = path + "/uploads/" + digest
        owner.call("PUT", upload, b"wrong", 400)
        for _ in range(2):
            owner.call("PUT", upload, data, 204)
        metadata = dict(name="test.txt", description="Three letters", size=len(data), sha256=digest)
        attached = dict(body, attachments=[metadata])
        target = articles + str(uuid.uuid4())
        assert guest.call("PUT", target, attached, 409) == {"error": "upload_required"}
        owner.call("PUT", target, attached, 201)
        assert guest.call("GET", target)["attachments"] == [metadata]
        suffix = "/attachments/" + digest
        attachment = target + suffix
        assert guest.call("GET", attachment) == data
        assert guest.call("GET", articles + root + suffix, status=404) == hidden
        invite = owner.call("POST", other + "/memberships", {"role": "reader"}, 201)
    guest.call("POST", "/join", {"invite": invite["invite"]})
    guest.call("PUT", other + "/articles/" + root, post, 403)
    owner.call("DELETE", path + "/memberships/" + grant["id"], status=204)
    assert guest.call("GET", articles + root, status=404) == hidden
    assert guest.call("PUT", articles + reply, body, 404) == hidden
    assert guest.call("POST", sync, {"since": snapshot["state"]}, 404) == hidden
    if attachment:
        assert guest.call("GET", attachment, status=404) == hidden
    if "wait-1" in guest.extensions:
        assert guest.call("POST", path + "/wait", {"since": empty["state"]}, 404) == hidden
    assert [g["id"] for g in guest.call("GET", "/groups")["groups"]] == [second["id"]]
    guest.call("DELETE", "/session", status=204)
    guest.call("GET", "/me", status=401)
    print("Private groups, threads, retry, paged sync, read privacy and revocation passed")
    for name in sorted(guest.extensions & {"wait-1", "attachments-1"}):
        print(name, "passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("--ca")
    args = parser.parse_args()
    origin = urlsplit(args.origin)
    if (not __debug__ or origin.scheme != "https" or not origin.hostname
            or origin.username is not None or args.origin != "https://" + origin.netloc):
        parser.error("Use an HTTPS origin and run with Python assertions enabled")
    context = ssl.create_default_context(cafile=args.ca)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    owner = Reader(origin, context)
    guest = Reader(origin, context)
    owner.token = sys.stdin.readline().strip()
    if not owner.token:
        parser.error("Pipe a disposable owner token on stdin")
    exercise(owner, guest)


if __name__ == "__main__":
    main()
