"""Check both reader transports on one disposable NNTP 3.0 board."""

import argparse
import hashlib
import json
import socket
import ssl
import sys
import uuid
from urllib.parse import urlsplit

from live import Reader


def line(stream):
    data = stream.readline((16 << 20) + 3)
    assert data.endswith(b"\n")
    data = data[:-1].removesuffix(b"\r")
    assert len(data) <= 16 << 20 and b"\r" not in data
    return data.decode()


def exercise(web, stream, token):
    def command(text, status=200, binary=b""):
        assert "\n" not in text and "\r" not in text
        stream.write(text.encode() + b"\r\n" + binary)
        stream.flush()
        reply = line(stream)
        number, _, body = reply.partition(" ")
        assert number == str(status), (text.split(" ", 1)[0], number, status)
        if status == 204:
            assert not body
            return None
        if body.startswith("BYTES "):
            count = int(body[6:])
            assert 0 <= count <= 16777216
            data = stream.read(count)
            assert len(data) == count
            return data
        return json.loads(body)

    assert line(stream) == "200 NNTP3 ready"
    hello = command("HELLO 0.1")
    assert hello["server"] == web.server and "0.1" in hello["versions"]
    assert set(hello) == {"server", "versions", "extensions"}
    web.token = token
    me = web.call("GET", "/me")
    assert command("AUTH " + token) == me == command("ME")
    group = command('CREATE {"name":"test.native"}', 201)
    g = group["id"]
    assert group in web.call("GET", "/groups")["groups"]
    assert group in command("GROUPS")["groups"]
    path = "/groups/" + g
    start = web.call("POST", path + "/sync", {})
    assert command("SYNC " + g + " " + json.dumps({"since": start["state"]})) == start
    invite = command(f'INVITE {g} {{"role":"reader"}}', 201)
    assert invite["id"] in [m["id"] for m in command("MEMBERS " + g)["memberships"]]
    command("REMOVE " + g + " " + invite["id"], 204)
    members = web.call("GET", path + "/memberships")["memberships"]
    assert invite["id"] not in [m["id"] for m in members]
    article = str(uuid.uuid4())
    target = path + "/articles/" + article
    post = {"subject": "Native test", "body": "Seed swap 🌱\nSecond line."}
    if "attachments-1" in set(hello["extensions"]) & web.extensions:
        data = b"\0\r\nQUIT\r\n\xff"
        digest = hashlib.sha256(data).hexdigest()
        command(f"UPLOAD {g} {digest} {len(data)}", 204, data)
        post["attachments"] = [{"name": "test.bin", "description": "Test bytes",
                                "size": len(data), "sha256": digest}]
    assert command(f"POST {g} {article} " + json.dumps(post, ensure_ascii=False), 201) == {"id": article}
    assert web.call("PUT", target, post) == {"id": article}
    assert command(f"POST {g} {article} " + json.dumps(dict(post, body="other")), 409) == {"error": "conflict"}
    if "wait-1" in hello["extensions"]:
        assert command(f"WAIT {g} " + start["state"]) == {"changed": True}
    changes = web.call("POST", path + "/sync", {"since": start["state"]})
    assert [x["id"] for x in changes["changes"]] == [article]
    assert command(f"ARTICLE {g} {article}") == web.call("GET", target)
    if "attachments" in post:
        assert command(f"DOWNLOAD {g} {article} {digest}") == data
        assert web.call("GET", target + "/attachments/" + digest) == data
    command(f"READ {g} {article} false", 204)
    assert web.call("GET", target)["read"] is False
    web.call("PUT", target + "/read", {"read": True}, 204)
    assert command(f"ARTICLE {g} {article}")["read"] is True
    assert command("SYNC " + g + ' {"since":"absent"}', 409) == {"error": "reset"}
    assert command("SYNC " + g + ' {"limit":1,"limit":2}', 400) == {"error": "invalid_request"}
    stream.write(b"QUIT\r\n")
    stream.flush()
    assert line(stream) == "205 Goodbye"
    assert web.call("GET", "/me") == me
    print("Native and HTTPS discovery, membership, publication, retry, sync and read state passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("https")
    parser.add_argument("native")
    parser.add_argument("--ca")
    args = parser.parse_args()
    web, peer = urlsplit(args.https), urlsplit(args.native)
    for endpoint, scheme, raw in [(web, "https", args.https), (peer, "nntp3", args.native)]:
        if (not __debug__ or not endpoint.hostname or endpoint.username is not None
                or raw != scheme + "://" + endpoint.netloc or endpoint.scheme != scheme):
            parser.error("Supply both trusted origins without paths or credentials and enable assertions")
    if not peer.port:
        parser.error("Specify the native port")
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
                    exercise(reader, stream, token)
                finally:
                    reader.connection.close()


if __name__ == "__main__":
    main()
