"""Exercise an isolated Draft 0.3 installation using only its HTTPS interface."""

import argparse
import hashlib
import http.client
import json
import re
import ssl
import sys
import uuid
from urllib.parse import urlsplit


PATH = re.compile(r"(?:/[A-Za-z0-9_-][A-Za-z0-9._-]*)+")
VERSION = "0.3"


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def decode(body):
    return json.loads(body, object_pairs_hook=unique_object)


def discovery_url(url):
    endpoint = urlsplit(url)
    if (endpoint.scheme != "https" or not endpoint.hostname or endpoint.username is not None
            or url != "https://" + endpoint.netloc + endpoint.path or not PATH.fullmatch(endpoint.path)):
        raise argparse.ArgumentTypeError("Supply a trusted HTTPS discovery URL including its path")
    return endpoint


def capabilities(doc, *, line=False):
    assert set(doc) == {"serverID", "mode", "versions"}
    assert doc["mode"] in ("private", "public")
    assert re.fullmatch(r"[A-Za-z0-9_-]{1,64}", doc["serverID"])
    assert isinstance(doc["versions"], dict) and VERSION in doc["versions"]
    entry = doc["versions"][VERSION]
    assert isinstance(entry, dict)
    if line:
        assert "basePath" not in entry
    else:
        assert PATH.fullmatch(entry["basePath"])
    extensions = entry["extensions"]
    assert isinstance(extensions, list) and all(isinstance(x, str) for x in extensions)
    assert len(extensions) == len(set(extensions))
    assert doc["mode"] == "public" or "federation-3" not in extensions
    return entry


class Reader:
    def __init__(self, endpoint, context):
        self.connection = http.client.HTTPSConnection(endpoint.netloc, context=context, timeout=30)
        self.token = None
        self.base = ""
        doc = self.call("GET", endpoint.path)
        version = capabilities(doc)
        self.server = doc["serverID"]
        self.mode = doc["mode"]
        self.base = version["basePath"]
        self.extensions = set(version["extensions"])

    def call(self, method, path, data=None, status=200):
        headers = {}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        if isinstance(data, bytes):
            headers["Content-Type"] = "application/octet-stream"
        elif data is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(data).encode()
        path = self.base + path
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
        return decode(body)


def exercise(owner, guest):
    assert owner.mode == guest.mode == "private", "run this exercise on a disposable private server"
    assert (guest.server, guest.base) == (owner.server, owner.base)
    assert guest.call("GET", "/groups", status=401) == {"error": "unauthorized"}
    author = owner.call("GET", "/me")["account"]
    first = owner.call("POST", "/groups", {"name": "test.garden"}, 201)
    path = "/groups/" + first["id"]
    assert owner.call("POST", "/groups", {"name": "test.garden"}, 409) == {"error": "conflict"}
    second = owner.call("POST", "/groups", {"name": "test.other"}, 201)
    other = "/groups/" + second["id"]
    assert path != other
    grant = owner.call("POST", path + "/memberships", {"role": "writer"}, 201)
    join = {"name": "Ada", "invite": grant["invite"]}
    joined = guest.call("POST", "/join", join, 201)
    assert guest.call("POST", "/join", join, 400) == {"error": "invalid_invite"}
    guest.token = joined["token"]
    assert guest.call("GET", "/groups")["groups"] == [
        dict(first, role="writer", membershipID=grant["id"])
    ]
    assert joined["group"] == dict(first, role="writer", membershipID=grant["id"])
    hidden = {"error": "not_found"}
    profiles = "profiles-1" in guest.extensions & owner.extensions
    if profiles:
        participant = "/profiles/" + joined["account"]["id"]
        original = guest.call("GET", "/me/profile")
        assert original["revision"] == 0 and original["redistribute"] is False
        update = {"plan": "Collecting seeds 🌻"}
        profile = guest.call("PUT", "/me/profile", update)
        assert profile == dict(original, revision=1, **update)
        assert owner.call("GET", path + participant) == profile
        assert owner.call("GET", other + participant, status=404) == hidden
        assert guest.call("PUT", "/me/profile", update) == profile
        guest.call("PUT", "/me/profile", dict(update, redistribute=True), 400)
        guest.call("PUT", "/me/profile", {"id": author["id"]}, 400)
    assert guest.call("POST", other + "/sync", {}, 404) == hidden
    assert guest.call("GET", path + "/memberships", status=403) == {"error": "forbidden"}

    sync = path + "/sync"
    articles = path + "/articles/"
    empty = guest.call("POST", sync, {})
    assert empty["changes"] == [] and empty["more"] is False
    root, reply, nested = [str(uuid.uuid4()) for _ in range(3)]
    post = {"membershipID": first["membershipID"], "subject": "Garden", "body": "Meet at the gate 🌻"}
    assert owner.call("PUT", articles + root, post, 201) == {"id": root}
    assert owner.call("PUT", articles + root, post) == {"id": root}
    assert owner.call("PUT", articles + root, dict(post, body="changed"), 409) == {"error": "conflict"}
    page = guest.call("POST", sync, {"since": empty["cursor"]})
    [view] = page["changes"]
    article = view["article"]
    assert article["id"] == root and article["author"] == author and view["reader"] == {"read": False}
    assert not {"body", "read", "membershipID"} & article.keys()
    assert guest.call("GET", articles + root) == dict(view, article=dict(article, body=post["body"]))
    charters = "charter-1" in guest.extensions & owner.extensions
    if charters:
        charter = path + "/charter"
        pin = path + "/pins/" + root
        initial = guest.call("GET", charter)
        assert initial["revision"] == 0 and initial["pinnedThreads"] == []
        assert initial["id"] == first["id"] and initial["name"] == first["name"]
        edit = {"revision": 0, "title": "Seed exchange"}
        assert guest.call("POST", charter, edit, 403) == {"error": "forbidden"}
        assert guest.call("PUT", pin, {}, 403) == {"error": "forbidden"}
        assert guest.call("GET", other + "/charter", status=404) == hidden
        owner.call("POST", charter, edit)
        pinned = owner.call("PUT", pin, {})
        assert pinned["pinnedThreads"] == [root] and pinned["revision"] == 2
        assert owner.call("PUT", pin, {}) == pinned
        assert guest.call("GET", charter) == pinned
        assert owner.call("POST", charter, edit, 409) == {"error": "charter_changed"}
        assert owner.call("DELETE", pin)["pinnedThreads"] == []
        unchanged = guest.call("POST", sync, {"since": page["cursor"]})
        assert unchanged["cursor"] == page["cursor"] and unchanged["changes"] == []
        assert guest.call("GET", articles + root)["reader"] == {"read": False}

    body = {"membershipID": grant["id"], "parentID": root, "body": "Saturday?"}
    guest.call("PUT", articles + reply, body, 201)
    if charters:
        owner.call("PUT", path + "/pins/" + reply, {}, 400)
    owner.call("PUT", articles + nested, {"membershipID": first["membershipID"], "parentID": reply, "body": "Yes"}, 201)
    last = guest.call("GET", articles + nested)["article"]
    assert last["threadID"] == root and last["parentID"] == reply
    snapshot = guest.call("POST", sync, {"limit": 1})
    assert snapshot["more"] and snapshot["changes"] == [view]
    saved = owner.call("POST", sync, {})["cursor"]
    for _ in range(2):
        guest.call("PUT", articles + root + "/read", {"membershipID": grant["id"], "read": True}, 204)
    assert owner.call("POST", sync, {"since": saved}) == {"cursor": saved, "changes": [], "more": False}
    assert owner.call("POST", sync, {"since": page["cursor"]}, 409) == {"error": "reset"}
    updates = []
    while snapshot["more"]:
        query = {"since": snapshot["cursor"], "limit": 1}
        snapshot = guest.call("POST", sync, query)
        assert guest.call("POST", sync, query) == snapshot
        [change] = snapshot["changes"]
        updates.append((change["article"]["id"], change["reader"]["read"]))
        assert len(updates) <= 3
    assert updates == [(reply, True), (nested, False), (root, True)]

    invalid = {"error": "invalid_request"}
    if "sync-wait-1" in guest.extensions:
        pending = {"since": empty["cursor"], "wait": 15, "limit": 1}
        assert guest.call("POST", sync, pending)["changes"] == [view]
        cursor = snapshot["cursor"]
        quiet = guest.call("POST", sync, {"since": cursor, "wait": 1})
        assert quiet == {"changes": [], "cursor": cursor, "more": False}
        for query in ({"wait": 1}, {"since": cursor, "wait": 16}, {"since": cursor, "wait": 0}):
            assert guest.call("POST", sync, query, 400) == invalid
    else:
        assert guest.call("POST", sync, {"since": empty["cursor"], "wait": 1}, 400) == invalid

    attachment = None
    if "attachments-2" in guest.extensions:
        data = b"abc"
        digest = hashlib.sha256(data).hexdigest()
        upload = path + "/memberships/" + first["membershipID"] + "/uploads/" + digest
        owner.call("PUT", upload, b"wrong", 400)
        for _ in range(2):
            owner.call("PUT", upload, data, 204)
        metadata = dict(name="test.txt", description="Three letters", size=len(data), sha256=digest)
        attached = dict(body, attachments=[metadata])
        target = articles + str(uuid.uuid4())
        assert guest.call("PUT", target, attached, 409) == {"error": "upload_required"}
        owner.call("PUT", target, dict(attached, membershipID=first["membershipID"]), 201)
        assert guest.call("GET", target)["article"]["attachments"] == [metadata]
        suffix = "/attachments/" + digest
        attachment = target + suffix
        assert guest.call("GET", attachment) == data
        assert guest.call("GET", articles + root + suffix, status=404) == hidden
    invite = owner.call("POST", other + "/memberships", {"role": "reader"}, 201)
    joined_again = guest.call("POST", "/join", {"invite": invite["invite"]})
    assert joined_again["group"] == dict(second, membershipID=invite["id"], role="reader")
    guest.call("PUT", other + "/articles/" + root, dict(post, membershipID=invite["id"]), 403)
    owner.call("DELETE", path + "/memberships/" + grant["id"], status=204)
    if charters:
        assert guest.call("GET", charter, status=404) == hidden
    if profiles:
        assert owner.call("GET", path + participant, status=404) == hidden
        assert guest.call("PUT", "/me/profile", {}) == dict(original, revision=2)
    assert guest.call("GET", articles + root, status=404) == hidden
    assert guest.call("PUT", articles + reply, body, 404) == hidden
    assert guest.call("POST", sync, {"since": snapshot["cursor"]}, 404) == hidden
    if attachment:
        assert guest.call("GET", attachment, status=404) == hidden
    if "sync-wait-1" in guest.extensions:
        assert guest.call("POST", sync, {"since": empty["cursor"], "wait": 1}, 404) == hidden
    assert [g["id"] for g in guest.call("GET", "/groups")["groups"]] == [second["id"]]
    fresh = owner.call("POST", path + "/memberships", {"role": "writer"}, 201)
    assert fresh["id"] != grant["id"]
    restored = guest.call("POST", "/join", {"invite": fresh["invite"]})
    assert restored == {"account": joined["account"], "group": dict(joined["group"], membershipID=fresh["id"])}
    changed = {"error": "membership_changed"}
    assert guest.call("POST", sync, {"since": snapshot["cursor"]}, 409) == {"error": "reset"}
    delayed = articles + str(uuid.uuid4())
    assert guest.call("PUT", delayed, body, 409) == changed
    assert guest.call("PUT", articles + reply, body, 409) == changed
    assert guest.call("GET", delayed, status=404) == hidden
    assert guest.call("PUT", delayed, {"parentID": root, "body": "missing grant"}, 400) == invalid
    stale_read = {"membershipID": grant["id"], "read": True}
    assert guest.call("PUT", articles + root + "/read", stale_read, 409) == changed
    assert guest.call("GET", articles + root)["reader"] == {"read": False}
    if attachment:
        stale_upload = path + "/memberships/" + grant["id"] + "/uploads/" + digest
        assert guest.call("PUT", stale_upload, data, 409) == changed
    guest.call("DELETE", "/session", status=204)
    guest.call("GET", "/me", status=401)
    print("Private groups, threads, retry, paged sync, read privacy and revocation passed")
    for name in sorted(guest.extensions & {"sync-wait-1", "attachments-2", "profiles-1", "charter-1"}):
        print(name, "passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("discovery", type=discovery_url)
    parser.add_argument("--ca")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Enable Python assertions")
    context = ssl.create_default_context(cafile=args.ca)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    owner = Reader(args.discovery, context)
    guest = Reader(args.discovery, context)
    owner.token = sys.stdin.readline().strip()
    if not owner.token or any(ch.isspace() for ch in owner.token):
        parser.error("Pipe a disposable owner token on stdin")
    exercise(owner, guest)


if __name__ == "__main__":
    main()
