"""Optional TLS interoperability probe using a Go client and Python's OpenSSL."""

import socket
import ssl
import subprocess
import tempfile
from contextlib import ExitStack
from pathlib import Path

CLIENT = Path(__file__).resolve().parent / "testdata" / "tls_client.go"
HYBRID = "X25519MLKEM768"
CLASSICAL = "X25519"


def probe(directory, client_group, server_group):
    print(f"Client {client_group}, server {server_group}", flush=True)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = tls.maximum_version = ssl.TLSVersion.TLSv1_3
    tls.set_groups(server_group)
    tls.load_cert_chain(directory / "cert.pem", directory / "key.pem")
    compatible = client_group == server_group
    with ExitStack() as stack:
        # Share local socket pairs with the child. No listener or external network.
        pairs = [socket.socketpair() for _ in range(2 if compatible else 1)]
        for client, server in pairs:
            stack.enter_context(client)
            stack.enter_context(server)
        fds = [client.fileno() for client, _ in pairs]
        process = stack.enter_context(subprocess.Popen(
            ["./probe", client_group, *map(str, fds)], cwd=directory,
            pass_fds=fds, stderr=subprocess.PIPE, text=True,
        ))
        for index, (client, server) in enumerate(pairs):
            client.close()
            server.settimeout(8)
            try:
                with tls.wrap_socket(server, server_side=True) as channel:
                    if not compatible or channel.session_reused != (index == 1):
                        raise RuntimeError("unexpected negotiation or resumption")
                    channel.sendall(b"ok")
            except ssl.SSLError as error:
                if compatible or error.reason != "NO_SUITABLE_KEY_SHARE":
                    raise
        _, diagnostic = process.communicate(timeout=8)
        if process.returncode != (0 if compatible else 2):
            raise RuntimeError(f"unexpected client exit {process.returncode}: {diagnostic}")
        if not compatible:
            print("Handshake refused as expected")


def main():
    if not hasattr(ssl.SSLContext, "set_groups"):
        raise SystemExit("This optional probe requires Python ssl.SSLContext.set_groups")
    print(ssl.OPENSSL_VERSION, flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        subprocess.run(["go", "build", "-o", "probe", str(CLIENT)], cwd=directory, check=True)
        subprocess.run([
            "openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
            "-noenc", "-days", "1", "-subj", "/CN=board.example", "-addext",
            "subjectAltName=DNS:board.example", "-keyout", "key.pem", "-out", "cert.pem",
        ], cwd=directory, check=True)
        probe(directory, HYBRID, HYBRID)
        probe(directory, CLASSICAL, CLASSICAL)
        probe(directory, CLASSICAL, HYBRID)
        probe(directory, HYBRID, CLASSICAL)


if __name__ == "__main__":
    main()
