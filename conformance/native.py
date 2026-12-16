"""Check both reader transports on one disposable NNTP 3.0 board."""

import argparse
import hashlib
import json
import socket
import ssl
import sys
import uuid
from contextlib import ExitStack
from functools import partial

from line import command as send, endpoint, line
from live import Reader, VERSION, capabilities, decode, discovery_url


def visit(web, guest, quiet, public, seen):
    """Read with no session. A public server allows it and a private one reveals nothing."""
    g, article, view, summary = seen["group"], seen["article"], seen["view"], seen["summary"]
    path = "/groups/" + g
    target = path + "/articles/" + article
    ask = partial(send, quiet)
    denied = {"error": "unauthorized"}
    hidden = {"error": "not_found"}
    assert line(quiet) == "200 NNTP3 ready"
    assert ask("HELLO " + VERSION) == seen["hello"]
    if not public:
        for method, where, data in [("GET", "/groups", None), ("GET", target, None),
                                    ("POST", "/groups/" + uuid.uuid4().hex + "/sync", {})]:
            assert guest.call(method, where, data, 401) == denied
        assert ask("GROUPS", 401) == denied
        assert quiet.read(1) == b""
        return
    assert guest.call("GET", "/groups") == web.call("GET", "/groups") == ask("GROUPS")
    page = guest.call("POST", path + "/sync", {})
    assert page["changes"] == [{"article": summary, "reader": {"read": False}}] and page["more"] is False
    quiet_page = {"changes": [], "cursor": page["cursor"], "more": False}
    assert ask(f"SYNC {g} " + json.dumps({"since": page["cursor"]})) == quiet_page
    plain = dict(view, reader={"read": False})
    assert guest.call("GET", target) == plain == ask(f"ARTICLE {g} {article}")
    assert guest.call("GET", path + "/articles/" + str(uuid.uuid4()), status=404) == hidden
    assert guest.call("POST", "/groups/" + uuid.uuid4().hex + "/sync", {}, 404) == hidden
    if "digest" in seen:
        suffix = "/attachments/" + seen["digest"]
        assert guest.call("GET", target + suffix) == seen["data"] == ask(f"DOWNLOAD {g} {article} {seen['digest']}")
    if "charter-2" in web.extensions:
        assert guest.call("GET", path + "/charter") == web.call("GET", path + "/charter") == ask(f"CHARTER {g}")
    if "profiles-1" in web.extensions:
        me = web.call("GET", "/me")["account"]["id"]
        author = path + "/profiles/" + me
        web.call("PUT", "/me/profile", {"plan": "For accounts only"})
        assert guest.call("GET", author, status=404) == hidden
        released = web.call("PUT", "/me/profile", {"plan": "For anyone", "redistribute": True})
        assert guest.call("GET", author) == released == ask(f"FINGER {g} {me}")
        web.call("PUT", "/me/profile", {})
        assert guest.call("GET", author, status=404) == hidden
    # A cursor belongs to an account or to no account. Private flags stay out of the open stream.
    own = web.call("POST", path + "/sync", {})["cursor"]
    assert guest.call("POST", path + "/sync", {"since": own}, 409) == {"error": "reset"}
    assert web.call("POST", path + "/sync", {"since": page["cursor"]}, 409) == {"error": "reset"}
    web.call("PUT", target + "/read", {"read": False}, 204)
    web.call("PUT", target + "/read", {"read": True}, 204)
    assert guest.call("POST", path + "/sync", {"since": page["cursor"]}) == quiet_page
    # Everything else needs an account, and a bad token is never treated as none.
    for method, where, data in [("GET", "/me", None), ("POST", "/groups", {"name": "test.open"}), ("POST", "/invitations", {}),
                                ("PUT", target + "/read", {"read": True}), ("POST", path + "/charter", {"revision": 0, "title": "No"}),
                                ("PUT", path + "/articles/" + str(uuid.uuid4()), seen["post"])]:
        assert guest.call(method, where, data, 401) == denied
    guest.token = "invalid"
    assert guest.call("GET", "/groups", status=401) == denied
    guest.token = None
    assert ask(f"READ {g} {article} true", 401) == denied
    assert quiet.read(1) == b""


def exercise(web, stream, token, public=False, guest=None, dial=None):
    command = partial(send, stream)
    assert line(stream) == "200 NNTP3 ready"
    hello = command("HELLO " + VERSION)
    extensions = capabilities(hello, line=True)["extensions"]
    assert hello["mode"] == web.mode == ("public" if public else "private")
    assert hello["serverID"] == web.server
    web.token = token
    me = web.call("GET", "/me")
    assert command("AUTH " + token) == me == command("ME")
    assert me["canCreateGroups"] is True and me["canInvite"] is True, "pipe a token that can create groups and invite"
    if "profiles-1" in set(extensions) & web.extensions:
        before = command("FINGER")
        assert before == web.call("GET", "/me/profile")
        fields = {"plan": "Testing profile updates"}
        if public:
            fields["redistribute"] = True
        saved = command("PLAN " + json.dumps(fields))
        assert saved == web.call("GET", "/me/profile")
        assert saved["redistribute"] is public and saved["plan"] == fields["plan"]
        removed = web.call("PUT", "/me/profile", {})
        assert command("FINGER") == removed and removed["revision"] > saved["revision"]
        assert "plan" not in removed and "avatar" not in removed
    group = command('CREATE {"name":"test.native"}', 201)
    g = group["id"]
    assert set(group) == {"id", "name"}
    assert group in web.call("GET", "/groups")["groups"]
    assert command("GROUPS") == web.call("GET", "/groups")
    path = "/groups/" + g
    start = web.call("POST", path + "/sync", {})
    assert command("SYNC " + g + " " + json.dumps({"since": start["cursor"]})) == start
    invite = command("INVITE", 201)
    assert set(invite) == {"id", "invite", "expires"}
    listed = command("INVITES")
    assert listed == web.call("GET", "/invitations")
    assert {"id": invite["id"], "expires": invite["expires"], "invitedBy": me["account"]} in listed["invitations"]
    used = json.dumps({"name": "Ada", "invite": invite["invite"]})
    assert command("JOIN " + used, 409) == {"error": "conflict"}
    assert web.call("POST", "/join", json.loads(used), 409) == {"error": "conflict"}
    command("UNINVITE " + invite["id"], 204)
    assert invite["id"] not in [x["id"] for x in web.call("GET", "/invitations")["invitations"]]
    assert command("UNINVITE " + invite["id"], 404) == {"error": "not_found"}
    article = str(uuid.uuid4())
    target = path + "/articles/" + article
    post = {"subject": "Native test", "body": "Seed swap 🌱\nSecond line."}
    invalid = {"error": "invalid_request"}
    if public:
        assert command(f"POST {g} {article} " + json.dumps(post), 400) == invalid
        assert web.call("PUT", target, dict(post, redistribute=False), 400) == invalid
        post["redistribute"] = True
    else:
        assert web.call("PUT", target, dict(post, redistribute=True), 400) == invalid
    if "attachments-3" in set(extensions) & web.extensions:
        data = b"\0\r\nQUIT\r\n\xff"
        digest = hashlib.sha256(data).hexdigest()
        command(f"UPLOAD {g} {digest} {len(data)}", 204, data)
        post["attachments"] = [{"name": "test.bin", "description": "Test bytes",
                                "size": len(data), "sha256": digest}]
    assert command(f"POST {g} {article} " + json.dumps(post, ensure_ascii=False), 201) == {"id": article}
    assert web.call("PUT", target, post) == {"id": article}
    assert command(f"POST {g} {article} " + json.dumps(dict(post, body="other")), 409) == {"error": "conflict"}
    if "charter-2" in set(extensions) & web.extensions:
        charter = path + "/charter"
        assert command(f"CHARTER {g}") == web.call("GET", charter)
        edit = {"revision": 0, "charter": "Bring seeds."}
        saved = command(f"CHARTER {g} " + json.dumps(edit))
        assert saved == web.call("GET", charter) and saved["charter"] == edit["charter"]
        pin = path + "/pins/" + article
        pinned = web.call("PUT", pin, {})
        assert pinned["pinnedThreads"] == [article] and command(f"PIN {g} {article}") == pinned
        assert command(f"UNPIN {g} {article}") == web.call("DELETE", pin)
        current = web.call("GET", charter)
        assert current["pinnedThreads"] == [] and current["owners"] == [me["account"]]
        seat = path + "/owners/" + me["account"]["id"]
        assert command(f"OWNER {g} {me['account']['id']}") == current == web.call("PUT", seat, {})
        assert command(f"DISOWN {g} {me['account']['id']}", 409) == {"error": "conflict"}
        assert web.call("DELETE", seat, status=409) == {"error": "conflict"}
        assert command(f"OWNER {g} {uuid.uuid4().hex}", 404) == {"error": "not_found"}

    changes = web.call("POST", path + "/sync", {"since": start["cursor"]})
    if "sync-wait-1" in extensions:
        query = json.dumps({"since": start["cursor"], "wait": 15})
        assert command(f"SYNC {g} {query}") == changes
    assert [x["article"]["id"] for x in changes["changes"]] == [article]
    view = command(f"ARTICLE {g} {article}")
    assert view == web.call("GET", target)
    for item in [view["article"], changes["changes"][0]["article"]]:
        if public:
            assert item["originServerID"] == web.server
        else:
            assert "originServerID" not in item
    if "attachments" in post:
        assert command(f"DOWNLOAD {g} {article} {digest}") == data
        assert web.call("GET", target + "/attachments/" + digest) == data
    command(f"READ {g} {article} false", 204)
    assert web.call("GET", target)["reader"]["read"] is False
    web.call("PUT", target + "/read", {"read": True}, 204)
    assert command(f"ARTICLE {g} {article}")["reader"]["read"] is True
    assert command("SYNC " + g + ' {"since":"absent"}', 409) == {"error": "reset"}
    assert command("SYNC " + g + ' {"limit":1,"limit":2}', 400) == {"error": "invalid_request"}
    if guest:
        seen = {"hello": hello, "group": g, "article": article, "post": post,
                "view": command(f"ARTICLE {g} {article}"), "summary": changes["changes"][0]["article"]}
        if "attachments" in post:
            seen.update(digest=digest, data=data)
        visit(web, guest, dial(), public, seen)
    stream.write(b"QUIT\r\n")
    stream.flush()
    assert line(stream) == "205 Goodbye"
    assert web.call("GET", "/me") == me
    print("Line protocol and HTTPS discovery, invitations, publication, retry, sync, read state and",
          "anonymous reading passed" if public else "refusal of anonymous reading passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("https", type=discovery_url)
    parser.add_argument("native", type=endpoint)
    parser.add_argument("--ca")
    parser.add_argument("--public", action="store_true",
                        help="require a public server and permit redistribution of the test post and file")
    args = parser.parse_args()
    web, peer = args.https, args.native
    if not __debug__:
        parser.error("Enable Python assertions")
    token = sys.stdin.readline().strip()
    if not token or any(ch.isspace() for ch in token):
        parser.error("Pipe a disposable token that can create groups and invite on stdin")
    context = ssl.create_default_context(cafile=args.ca)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    with ExitStack() as stack:
        def dial():
            sock = stack.enter_context(socket.create_connection((peer.hostname, peer.port), timeout=30))
            conn = stack.enter_context(context.wrap_socket(sock, server_hostname=peer.hostname))
            return stack.enter_context(conn.makefile("rwb"))

        reader, guest = Reader(web, context), Reader(web, context)
        stack.callback(reader.connection.close)
        stack.callback(guest.connection.close)
        exercise(reader, dial(), token, args.public, guest, dial)


if __name__ == "__main__":
    main()
