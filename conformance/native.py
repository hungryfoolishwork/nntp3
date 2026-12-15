"""Check both reader transports on one disposable NNTP 3.0 board."""

import argparse
import hashlib
import json
import socket
import ssl
import sys
import uuid
from functools import partial

from line import command as send, endpoint, line
from live import Reader, VERSION, capabilities, decode, discovery_url


def exercise(web, stream, token, public=False):
    command = partial(send, stream)
    assert line(stream) == "200 NNTP3 ready"
    hello = command("HELLO " + VERSION)
    extensions = capabilities(hello, line=True)["extensions"]
    assert hello["mode"] == web.mode == ("public" if public else "private")
    assert hello["serverID"] == web.server
    web.token = token
    me = web.call("GET", "/me")
    assert command("AUTH " + token) == me == command("ME")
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
    g, m = group["id"], group["membershipID"]
    assert group in web.call("GET", "/groups")["groups"]
    assert group in command("GROUPS")["groups"]
    path = "/groups/" + g
    start = web.call("POST", path + "/sync", {})
    assert command("SYNC " + g + " " + json.dumps({"since": start["cursor"]})) == start
    invite = command(f'INVITE {g} {{"role":"reader"}}', 201)
    assert invite["id"] in [m["id"] for m in command("MEMBERS " + g)["memberships"]]
    command("REMOVE " + g + " " + invite["id"], 204)
    members = web.call("GET", path + "/memberships")["memberships"]
    assert invite["id"] not in [m["id"] for m in members]
    article = str(uuid.uuid4())
    target = path + "/articles/" + article
    post = {"membershipID": m, "subject": "Native test", "body": "Seed swap 🌱\nSecond line."}
    invalid = {"error": "invalid_request"}
    if public:
        assert command(f"POST {g} {article} " + json.dumps(post), 400) == invalid
        assert web.call("PUT", target, dict(post, redistribute=False), 400) == invalid
        post["redistribute"] = True
    else:
        assert web.call("PUT", target, dict(post, redistribute=True), 400) == invalid
    if "attachments-2" in set(extensions) & web.extensions:
        data = b"\0\r\nQUIT\r\n\xff"
        digest = hashlib.sha256(data).hexdigest()
        command(f"UPLOAD {g} {m} {digest} {len(data)}", 204, data)
        post["attachments"] = [{"name": "test.bin", "description": "Test bytes",
                                "size": len(data), "sha256": digest}]
    assert command(f"POST {g} {article} " + json.dumps(post, ensure_ascii=False), 201) == {"id": article}
    assert web.call("PUT", target, post) == {"id": article}
    assert command(f"POST {g} {article} " + json.dumps(dict(post, body="other")), 409) == {"error": "conflict"}
    if "charter-1" in set(extensions) & web.extensions:
        charter = path + "/charter"
        assert command(f"CHARTER {g}") == web.call("GET", charter)
        edit = {"revision": 0, "charter": "Bring seeds."}
        saved = command(f"CHARTER {g} " + json.dumps(edit))
        assert saved == web.call("GET", charter) and saved["charter"] == edit["charter"]
        pin = path + "/pins/" + article
        pinned = web.call("PUT", pin, {})
        assert pinned["pinnedThreads"] == [article] and command(f"PIN {g} {article}") == pinned
        assert command(f"UNPIN {g} {article}") == web.call("DELETE", pin)
        assert web.call("GET", charter)["pinnedThreads"] == []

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
    command(f"READ {g} {m} {article} false", 204)
    assert web.call("GET", target)["reader"]["read"] is False
    web.call("PUT", target + "/read", {"membershipID": m, "read": True}, 204)
    assert command(f"ARTICLE {g} {article}")["reader"]["read"] is True
    assert command("SYNC " + g + ' {"since":"absent"}', 409) == {"error": "reset"}
    assert command("SYNC " + g + ' {"limit":1,"limit":2}', 400) == {"error": "invalid_request"}
    stream.write(b"QUIT\r\n")
    stream.flush()
    assert line(stream) == "205 Goodbye"
    assert web.call("GET", "/me") == me
    print("Line protocol and HTTPS discovery, membership, publication, retry, sync and read state passed")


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
        parser.error("Pipe a disposable owner token on stdin")
    context = ssl.create_default_context(cafile=args.ca)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    with socket.create_connection((peer.hostname, peer.port), timeout=30) as sock:
        with context.wrap_socket(sock, server_hostname=peer.hostname) as conn:
            with conn.makefile("rwb") as stream:
                reader = Reader(web, context)
                try:
                    exercise(reader, stream, token, args.public)
                finally:
                    reader.connection.close()


if __name__ == "__main__":
    main()
