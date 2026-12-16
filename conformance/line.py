"""Exercise a disposable NNTP 3.0 server using only its core TCP/TLS listener."""

import argparse
import json
import socket
import ssl
import sys
from contextlib import ExitStack
from urllib.parse import urlsplit

if __package__:
    from .live import VERSION, capabilities, decode, exercise
else:
    from live import VERSION, capabilities, decode, exercise


def endpoint(url):
    try:
        target = urlsplit(url)
        if (target.hostname and target.port and target.username is None
                and url == "nntp://" + target.netloc):
            return target
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("Supply a trusted nntp://HOST:PORT")


def line(stream):
    data = stream.readline((16 << 20) + 3)
    assert data.endswith(b"\n")
    data = data[:-1].removesuffix(b"\r")
    assert len(data) <= 16 << 20 and b"\r" not in data and b"\0" not in data
    return data.decode()


def command(stream, text, status=200, binary=b""):
    assert "\n" not in text and "\r" not in text and "\0" not in text
    stream.write(text.encode() + b"\r\n" + binary)
    stream.flush()
    reply = line(stream)
    number, _, body = reply.partition(" ")
    assert number == str(status), (text.split(" ", 1)[0], number, status)
    if status == 204:
        assert reply == "204"
        return None
    if status == 200 and text.startswith("DOWNLOAD "):
        count = int(body.removeprefix("BYTES "))
        assert 0 <= count <= 16777216 and body == f"BYTES {count}"
        data = stream.read(count)
        assert len(data) == count
        return data
    result = decode(body)
    assert isinstance(result, dict)
    return result


def operation(method, path, data):
    """Map the shared test suite's cases to commands. Only trusted test inputs."""
    obj = "" if data is None or isinstance(data, bytes) else json.dumps(
        data, separators=(",", ":"), ensure_ascii=False)
    parts = path.strip("/").split("/")
    if path == "/me":
        return "ME"
    if path == "/me/profile":
        return "FINGER" if method == "GET" else "PLAN " + obj
    if path == "/session":
        return "LOGOUT"
    if path == "/join":
        return "JOIN " + obj
    if path == "/invitations":
        if method == "GET":
            return "INVITES"
        assert data == {}
        return "INVITE"
    if parts[0] == "invitations":
        assert method == "DELETE"
        return "UNINVITE " + parts[1]
    if path == "/groups":
        return "GROUPS" if method == "GET" else "CREATE " + obj
    assert parts[0] == "groups"
    group, kind = parts[1:3]
    if kind == "charter":
        return f"CHARTER {group}" + (" " + obj if method == "POST" else "")
    if kind == "pins":
        verb = "PIN" if method == "PUT" else "UNPIN"
        return f"{verb} {group} {parts[3]}"
    if kind == "owners":
        assert data in ({}, None)
        verb = "OWNER" if method == "PUT" else "DISOWN"
        return f"{verb} {group} {parts[3]}"
    if kind == "profiles":
        return f"FINGER {group} {parts[3]}"
    if kind == "uploads":
        assert isinstance(data, bytes)
        return f"UPLOAD {group} {parts[3]} {len(data)}"
    if kind == "sync":
        return f"SYNC {group} {obj}"
    assert kind == "articles"
    article = parts[3]
    if len(parts) == 4:
        return f"ARTICLE {group} {article}" if method == "GET" else f"POST {group} {article} {obj}"
    if parts[4] == "read":
        assert set(data) == {"read"}
        return f"READ {group} {article} {json.dumps(data['read'])}"
    assert parts[4] == "attachments"
    return f"DOWNLOAD {group} {article} {parts[5]}"


class LineReader:
    base = ""
    bodies = False
    token = None
    server = None

    def __init__(self, peer, context, stack):
        self.peer, self.context = peer, context
        self.resources = stack.enter_context(ExitStack())
        self.connect()

    def connect(self):
        self.resources.close()
        target = (self.peer.hostname, self.peer.port)
        sock = self.resources.enter_context(socket.create_connection(target, timeout=30))
        conn = self.resources.enter_context(self.context.wrap_socket(sock, server_hostname=target[0]))
        self.stream = self.resources.enter_context(conn.makefile("rwb"))
        assert line(self.stream) == "200 NNTP3 ready"
        doc = command(self.stream, "HELLO " + VERSION)
        self.extensions = set(capabilities(doc, line=True)["extensions"])
        assert self.server in (None, doc["serverID"])
        assert getattr(self, "mode", doc["mode"]) == doc["mode"]
        self.mode = doc["mode"]
        self.server = doc["serverID"]
        self.bound = None

    def call(self, method, path, data=None, status=200):
        if self.bound and self.token != self.bound:
            self.connect()
        if self.token and self.bound is None:
            result = command(self.stream, "AUTH " + self.token, 401 if status == 401 else 200)
            if status == 401:
                assert self.stream.read(1) == b""
                self.connect()
                return result
            self.bound = self.token
            assert command(self.stream, "ME") == result
        text = operation(method, path, data)
        result = command(self.stream, text, status, data if isinstance(data, bytes) else b"")
        if status == 401:
            assert self.stream.read(1) == b""
            self.connect()
        elif text == "LOGOUT":
            self.bound = None
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("server", type=endpoint)
    parser.add_argument("--ca")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Enable Python assertions")
    token = sys.stdin.readline().strip()
    if not token or any(ch.isspace() for ch in token):
        parser.error("Pipe a disposable token that can create groups and invite on stdin")
    context = ssl.create_default_context(cafile=args.ca)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    with ExitStack() as stack:
        owner = LineReader(args.server, context, stack)
        guest = LineReader(args.server, context, stack)
        late = LineReader(args.server, context, stack)
        owner.token = token
        exercise(owner, guest, late)


if __name__ == "__main__":
    main()
