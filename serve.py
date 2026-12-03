#!/usr/bin/env python3
"""Start per testcertificaat een HTTPS-server op een eigen poort (8401, 8402, ...)
en een HTTP-overzichtspagina op http://localhost:8400/.

Gebruik: python3 serve.py
"""
import http.server
import pathlib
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
                f"<p><a href='http://localhost:{INDEX_PORT}/'>terug naar overzicht</a></p>"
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

print(f"\nOverzicht: http://localhost:{INDEX_PORT}/   (Ctrl+C om te stoppen)")
try:
    http.server.ThreadingHTTPServer(("127.0.0.1", INDEX_PORT), Index).serve_forever()
except KeyboardInterrupt:
    pass
