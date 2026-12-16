"""Exercise an isolated Draft 0.4 installation using only its HTTPS interface."""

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
VERSION = "0.4"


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
    # These requests carry JSON bodies where the line protocol has fixed arguments.
    bodies = True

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


def exercise(owner, guest, late):
    assert owner.mode == guest.mode == "private", "run this exercise on a disposable private server"
    assert (guest.server, guest.base) == (owner.server, owner.base)
    denied = {"error": "unauthorized"}
    forbidden = {"error": "forbidden"}
    hidden = {"error": "not_found"}
    invalid = {"error": "invalid_request"}
    assert guest.call("GET", "/groups", status=401) == denied
    me = owner.call("GET", "/me")
    assert set(me) == {"account", "canCreateGroups", "canInvite"}
    assert me["canCreateGroups"] is True and me["canInvite"] is True, "pipe a token that can create groups and invite"
    author = me["account"]
    first = owner.call("POST", "/groups", {"name": "test.garden"}, 201)
    assert set(first) == {"id", "name"}
    path = "/groups/" + first["id"]
    assert owner.call("POST", "/groups", {"name": "test.garden"}, 409) == {"error": "conflict"}
    second = owner.call("POST", "/groups", {"name": "test.other"}, 201)
    other = "/groups/" + second["id"]
    missing = "/groups/" + uuid.uuid4().hex
    assert path != other

    # An invitation admits one person to the server. It names no group.
    grant = owner.call("POST", "/invitations", {}, 201)
    assert set(grant) == {"id", "invite", "expires"}
    if owner.bodies:
        assert owner.call("POST", "/invitations", {"role": "writer"}, 400) == invalid
    pending = owner.call("GET", "/invitations")["invitations"]
    assert {"id": grant["id"], "expires": grant["expires"], "invitedBy": author} in pending
    spare = owner.call("POST", "/invitations", {}, 201)
    owner.call("DELETE", "/invitations/" + spare["id"], status=204)
    assert owner.call("DELETE", "/invitations/" + spare["id"], status=404) == hidden
    join = {"name": "Ada", "invite": grant["invite"]}
    assert guest.call("POST", "/join", dict(join, invite=spare["invite"]), 400) == {"error": "invalid_invite"}
    assert owner.call("POST", "/join", join, 409) == {"error": "conflict"}
    joined = guest.call("POST", "/join", join, 201)
    assert set(joined) == {"account", "token", "expires"}
    assert guest.call("POST", "/join", join, 400) == {"error": "invalid_invite"}
    guest.token = joined["token"]
    visitor = joined["account"]
    assert guest.call("GET", "/me") == {"account": visitor, "canCreateGroups": False, "canInvite": False}
    assert grant["id"] not in [x["id"] for x in owner.call("GET", "/invitations")["invitations"]]
    assert guest.call("POST", "/groups", {"name": "test.denied"}, 403) == forbidden
    assert guest.call("POST", "/invitations", {}, 403) == forbidden
    assert guest.call("GET", "/invitations", status=403) == forbidden
    assert guest.call("DELETE", "/invitations/" + spare["id"], status=403) == forbidden

    # Every account lists every group.
    groups = guest.call("GET", "/groups")
    assert groups == owner.call("GET", "/groups")
    assert first in groups["groups"] and second in groups["groups"]
    profiles = "profiles-1" in guest.extensions & owner.extensions
    if profiles:
        participant = "/profiles/" + visitor["id"]
        original = guest.call("GET", "/me/profile")
        assert original["revision"] == 0 and original["redistribute"] is False
        update = {"plan": "Collecting seeds 🌻"}
        profile = guest.call("PUT", "/me/profile", update)
        assert profile == dict(original, revision=1, **update)
        assert owner.call("GET", path + participant) == profile
        assert owner.call("GET", other + participant) == profile
        assert owner.call("GET", missing + participant, status=404) == hidden
        assert owner.call("GET", path + "/profiles/" + uuid.uuid4().hex, status=404) == hidden
        assert guest.call("PUT", "/me/profile", update) == profile
        guest.call("PUT", "/me/profile", dict(update, redistribute=True), 400)
        guest.call("PUT", "/me/profile", {"id": author["id"]}, 400)
    assert guest.call("POST", missing + "/sync", {}, 404) == hidden

    sync = path + "/sync"
    articles = path + "/articles/"
    empty = guest.call("POST", sync, {})
    assert empty["changes"] == [] and empty["more"] is False
    root, reply, nested = [str(uuid.uuid4()) for _ in range(3)]
    post = {"subject": "Garden", "body": "Meet at the gate 🌻"}
    assert owner.call("PUT", articles + root, post, 201) == {"id": root}
    assert owner.call("PUT", articles + root, post) == {"id": root}
    assert owner.call("PUT", articles + root, dict(post, body="changed"), 409) == {"error": "conflict"}
    assert owner.call("PUT", articles + str(uuid.uuid4()), dict(post, membershipID="m1"), 400) == invalid
    page = guest.call("POST", sync, {"since": empty["cursor"]})
    [view] = page["changes"]
    article = view["article"]
    assert article["id"] == root and article["author"] == author and view["reader"] == {"read": False}
    assert not {"body", "read", "membershipID"} & article.keys()
    assert guest.call("GET", articles + root) == dict(view, article=dict(article, body=post["body"]))
    elsewhere = other + "/articles/" + str(uuid.uuid4())
    guest.call("PUT", elsewhere, post, 201)
    assert owner.call("GET", elsewhere)["article"]["author"] == visitor
    charters = "charter-2" in guest.extensions & owner.extensions
    if charters:
        charter = path + "/charter"
        pin = path + "/pins/" + root
        seat = path + "/owners/" + visitor["id"]
        founder = path + "/owners/" + author["id"]
        initial = guest.call("GET", charter)
        assert initial["revision"] == 0 and initial["pinnedThreads"] == [] and initial["owners"] == [author]
        assert initial["id"] == first["id"] and initial["name"] == first["name"]
        edit = {"revision": 0, "title": "Seed exchange"}
        assert guest.call("POST", charter, edit, 403) == forbidden
        assert guest.call("PUT", pin, {}, 403) == forbidden
        assert guest.call("PUT", seat, {}, 403) == forbidden
        assert guest.call("DELETE", founder, status=403) == forbidden
        assert guest.call("GET", missing + "/charter", status=404) == hidden
        owner.call("POST", charter, edit)
        pinned = owner.call("PUT", pin, {})
        assert pinned["pinnedThreads"] == [root] and pinned["revision"] == 2
        assert owner.call("PUT", pin, {}) == pinned
        assert guest.call("GET", charter) == pinned
        assert owner.call("POST", charter, edit, 409) == {"error": "charter_changed"}
        assert owner.call("POST", charter, {"revision": 2, "owners": []}, 400) == invalid
        assert owner.call("DELETE", pin)["pinnedThreads"] == []
        # Owners shape a group. Any owner can add or remove one, down to the last.
        assert owner.call("DELETE", founder, status=409) == {"error": "conflict"}
        assert owner.call("PUT", path + "/owners/" + uuid.uuid4().hex, {}, 404) == hidden
        if owner.bodies:
            assert owner.call("PUT", seat, {"role": "owner"}, 400) == invalid
        shared = owner.call("PUT", seat, {})
        assert shared["owners"] == [author, visitor] and shared["revision"] == 4
        assert owner.call("PUT", seat, {}) == shared
        retitled = guest.call("POST", charter, {"revision": 4, "title": "Seed swap"})
        assert retitled == dict(shared, revision=5, title="Seed swap")
        assert guest.call("POST", other + "/charter", {"revision": 0, "title": "No"}, 403) == forbidden
        alone = owner.call("DELETE", seat)
        assert alone == dict(retitled, revision=6, owners=[author])
        assert owner.call("DELETE", seat) == alone
        assert guest.call("POST", charter, {"revision": 6, "title": "No"}, 403) == forbidden
        unchanged = guest.call("POST", sync, {"since": page["cursor"]})
        assert unchanged["cursor"] == page["cursor"] and unchanged["changes"] == []
        assert guest.call("GET", articles + root)["reader"] == {"read": False}

    body = {"parentID": root, "body": "Saturday?"}
    guest.call("PUT", articles + reply, body, 201)
    if charters:
        owner.call("PUT", path + "/pins/" + reply, {}, 400)
    owner.call("PUT", articles + nested, {"parentID": reply, "body": "Yes"}, 201)
    last = guest.call("GET", articles + nested)["article"]
    assert last["threadID"] == root and last["parentID"] == reply
    snapshot = guest.call("POST", sync, {"limit": 1})
    assert snapshot["more"] and snapshot["changes"] == [view]
    saved = owner.call("POST", sync, {})["cursor"]
    for _ in range(2):
        guest.call("PUT", articles + root + "/read", {"read": True}, 204)
    if guest.bodies:
        assert guest.call("PUT", articles + root + "/read", {"membershipID": "m1", "read": True}, 400) == invalid
    assert owner.call("POST", sync, {"since": saved}) == {"cursor": saved, "changes": [], "more": False}
    assert owner.call("POST", sync, {"since": page["cursor"]}, 409) == {"error": "reset"}
    assert guest.call("POST", other + "/sync", {"since": page["cursor"]}, 409) == {"error": "reset"}
    updates = []
    while snapshot["more"]:
        query = {"since": snapshot["cursor"], "limit": 1}
        snapshot = guest.call("POST", sync, query)
        assert guest.call("POST", sync, query) == snapshot
        [change] = snapshot["changes"]
        updates.append((change["article"]["id"], change["reader"]["read"]))
        assert len(updates) <= 3
    assert updates == [(reply, True), (nested, False), (root, True)]

    if "sync-wait-1" in guest.extensions:
        waiting = {"since": empty["cursor"], "wait": 15, "limit": 1}
        assert guest.call("POST", sync, waiting)["changes"] == [view]
        cursor = snapshot["cursor"]
        quiet = guest.call("POST", sync, {"since": cursor, "wait": 1})
        assert quiet == {"changes": [], "cursor": cursor, "more": False}
        for query in ({"wait": 1}, {"since": cursor, "wait": 16}, {"since": cursor, "wait": 0}):
            assert guest.call("POST", sync, query, 400) == invalid
    else:
        assert guest.call("POST", sync, {"since": empty["cursor"], "wait": 1}, 400) == invalid

    attachment = None
    if "attachments-3" in guest.extensions:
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
        assert guest.call("GET", target)["article"]["attachments"] == [metadata]
        suffix = "/attachments/" + digest
        attachment = target + suffix
        assert guest.call("GET", attachment) == data
        assert guest.call("GET", articles + root + suffix, status=404) == hidden

    # A later account finds the same groups and the whole history, all of it unread.
    ticket = owner.call("POST", "/invitations", {}, 201)
    arrival = late.call("POST", "/join", {"name": "Bea", "invite": ticket["invite"]}, 201)
    late.token = arrival["token"]
    assert late.call("GET", "/groups") == owner.call("GET", "/groups")
    history = late.call("POST", sync, {})
    seen = [(c["article"]["id"], c["reader"]["read"]) for c in history["changes"]]
    assert seen[:3] == [(root, False), (reply, False), (nested, False)] and not history["more"]
    assert late.call("GET", articles + reply)["article"]["author"] == visitor
    assert guest.call("POST", sync, {"since": history["cursor"]}, 409) == {"error": "reset"}
    if profiles:
        assert late.call("GET", path + participant) == profile

    # A session ends without ending the account or what it published.
    guest.call("DELETE", "/session", status=204)
    assert guest.call("GET", "/me", status=401) == denied
    assert guest.call("GET", "/groups", status=401) == denied
    assert guest.call("GET", articles + root, status=401) == denied
    assert guest.call("PUT", articles + str(uuid.uuid4()), body, 401) == denied
    assert guest.call("POST", sync, {"since": snapshot["cursor"]}, 401) == denied
    if attachment:
        assert guest.call("GET", attachment, status=401) == denied
    extra = owner.call("POST", "/invitations", {}, 201)
    assert guest.call("POST", "/join", {"name": "Ada", "invite": extra["invite"]}, 401) == denied
    owner.call("DELETE", "/invitations/" + extra["id"], status=204)
    assert owner.call("GET", articles + reply)["article"]["author"] == visitor
    if profiles:
        assert owner.call("GET", path + participant) == profile
    late.call("DELETE", "/session", status=204)
    print("Server invitations, open groups, threads, retry, paged sync, read privacy and logout passed")
    for name in sorted(guest.extensions & {"sync-wait-1", "attachments-3", "profiles-1", "charter-2"}):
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
    late = Reader(args.discovery, context)
    owner.token = sys.stdin.readline().strip()
    if not owner.token or any(ch.isspace() for ch in owner.token):
        parser.error("Pipe a disposable token that can create groups and invite on stdin")
    exercise(owner, guest, late)


if __name__ == "__main__":
    main()
