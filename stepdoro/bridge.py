"""Informa à extensão do navegador se há um bloco em andamento.

Só escuta em 127.0.0.1 e responde apenas {"focus", "seconds"}. Sem cabeçalho
CORS, um site comum não consegue ler a resposta.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 47615


class Bridge:
    def __init__(self, status, port=PORT):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                host = self.headers.get("Host", "")
                if self.path != "/status" or host != f"127.0.0.1:{self.server.server_port}":
                    self.send_error(404)
                    return
                body = json.dumps(status()).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                pass
        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
