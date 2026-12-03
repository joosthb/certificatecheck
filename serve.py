#!/usr/bin/env python3
"""Start per testcertificaat een HTTPS-server op een eigen poort (8401, 8402, ...)
en een overzichtspagina op https://localhost:8400/. Alle links zijn https;
een gewoon http-verzoek op poort 8400 wordt doorgestuurd naar https.

Gebruik: python3 serve.py
"""
import http.server
import pathlib
import socket
import ssl
import threading

BASE = pathlib.Path(__file__).resolve().parent / "certs"
FIRST_PORT = 8401
INDEX_PORT = 8400

names = sorted(p.name[: -len(".chain.pem")] for p in BASE.glob("*.chain.pem"))
ports = {name: FIRST_PORT + i for i, name in enumerate(names)}


def handler_for(label):
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = (
                f"<!doctype html><meta charset=utf-8><title>{label}</title>"
                f"<body style='font:20px system-ui;padding:2em'>"
                f"<h1>&#x2705; Verbinding OK</h1><p>Certificaat: <b>{label}</b></p>"
                f"<p><a href='https://localhost:{INDEX_PORT}/'>terug naar overzicht</a></p>"
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            print(f"[{label}] {fmt % args}")

    return H


class Index(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if not isinstance(self.connection, ssl.SSLSocket):
            self.send_response(301)
            self.send_header("Location", f"https://localhost:{INDEX_PORT}{self.path}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        rows = "".join(
            f"<tr><td>{n}</td><td><a href='https://localhost:{p}/'>https://localhost:{p}/</a></td>"
            f"<td><a href='https://127.0.0.1:{p}/'>via IP</a></td></tr>"
            for n, p in ports.items()
        )
        body = (
            "<!doctype html><meta charset=utf-8><title>Cert-experiment</title>"
            "<body style='font:16px system-ui;padding:2em'><h1>Cert-experiment</h1>"
            f"<table cellpadding=6>{rows}</table>"
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def run(server):
    threading.Thread(target=server.serve_forever, daemon=True).start()


for name, port in ports.items():
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.set_ciphers("DEFAULT:@SECLEVEL=0")  # anders weigert Python RSA-1024/SHA-1
    ctx.load_cert_chain(BASE / f"{name}.chain.pem", BASE / f"{name}.key")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler_for(name))
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    run(srv)
    print(f"{name:24s} https://localhost:{port}/")


class DualServer(http.server.ThreadingHTTPServer):
    """Accepteert op dezelfde poort zowel HTTP als HTTPS: een TLS-verbinding
    begint met byte 0x16 (handshake), dan wordt de socket in TLS gewikkeld."""

    index_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    index_ctx.set_ciphers("DEFAULT:@SECLEVEL=0")  # zelfde als de testservers (oude clients)
    index_ctx.load_cert_chain(BASE / "01_d397.chain.pem", BASE / "01_d397.key")

    def finish_request(self, request, client_address):
        try:
            first = request.recv(1, socket.MSG_PEEK)
            if first == b"\x16":
                request = self.index_ctx.wrap_socket(request, server_side=True)
        except (OSError, ssl.SSLError) as e:
            print(f"[overzicht] TLS-fout: {e}")
            return
        super().finish_request(request, client_address)


print(f"\nOverzicht: https://localhost:{INDEX_PORT}/   (Ctrl+C om te stoppen)")
try:
    DualServer(("127.0.0.1", INDEX_PORT), Index).serve_forever()
except KeyboardInterrupt:
    pass
