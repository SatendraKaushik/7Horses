"""Optional local HTTPS experiment. Trusted fixtures only, no public listener."""
from contextlib import contextmanager
from http.client import HTTPSConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import shutil
import ssl
import subprocess
import tempfile
from threading import Thread

from chakra import Denied
from pilot import start
from pilot_store import setup


def tls_contexts(directory):
    openssl = shutil.which("openssl")
    if not openssl:
        bundled = Path(r"C:\Program Files\Git\usr\bin\openssl.exe")
        if not bundled.is_file():
            raise RuntimeError("Install OpenSSL 3 for the optional HTTPS lab")
        openssl = str(bundled)
    key, cert = directory / "local.key", directory / "local.pem"
    subprocess.run(
        [openssl, "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
         "-noenc", "-days", "1", "-subj", "/CN=127.0.0.1",
         "-addext", "subjectAltName=IP:127.0.0.1",
         "-keyout", str(key), "-out", str(cert)],
        check=True, capture_output=True, timeout=10,
    )
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.load_cert_chain(cert, key)
    client = ssl.create_default_context(cafile=str(cert))
    server.minimum_version = client.minimum_version = ssl.TLSVersion.TLSv1_3
    return server, client


class LabServer(HTTPServer):
    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(2)
        try:
            return self.tls.wrap_socket(connection, server_side=True), address
        except OSError:
            connection.close()
            raise


@contextmanager
def status_lab(begin, finish):
    # The client cannot supply a fault flag or set the actor or worker by header.
    class StatusHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def reply(self, code, body=b""):
            self.send_response_only(code)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Type", "text/plain")
            self.send_header("Connection", "close")
            self.send_header("Content-Length", str(len(body)))
            if code == 401:
                self.send_header("WWW-Authenticate", "Bearer")
            self.end_headers()
            self.wfile.write(body)
            self.close_connection = True

        def do_GET(self):
            headers = self.headers.get_all("Authorization", [])
            if len(headers) != 1 or not headers[0].startswith("Bearer "):
                return self.reply(401)
            if self.path != "/v1/orders/42/status":
                return self.reply(404)
            if ("Transfer-Encoding" in self.headers or "Content-Length" in self.headers
                    or "Expect" in self.headers):
                return self.reply(400)
            try:
                pending = begin(headers[0][7:])
                # Only the local test harness can trigger this after the read.
                self.server.before_release()
                status = finish(pending)
            except Denied:
                return self.reply(403)
            except (TimeoutError, OSError, EOFError):
                return self.reply(503)
            self.reply(200, status.encode("ascii"))

    with tempfile.TemporaryDirectory() as tmp:
        server_tls, client_tls = tls_contexts(Path(tmp))
    with LabServer(("127.0.0.1", 0), StatusHandler) as server:
        server.tls = server_tls
        server.before_release = lambda: None
        thread = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()

        def request(assertion=None):
            client = HTTPSConnection("127.0.0.1", server.server_port, context=client_tls, timeout=4)
            try:
                headers = {"Authorization": "Bearer " + assertion} if assertion else {}
                client.request("GET", "/v1/orders/42/status", headers=headers)
                response = client.getresponse()
                return response.status, response.read()
            finally:
                client.close()

        try:
            yield server, request
        finally:
            server.shutdown()
            thread.join()


def verify():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "orders.sqlite"
        setup(path)
        with start(path) as (api, admin, _):
            def begin(assertion):
                session = api("exchange", assertion)
                try:
                    return session, api("begin", session, "STATUS", 42)
                except Denied:
                    api("end_read", session)
                    raise

            def finish(pending):
                session, ticket = pending
                try:
                    return api("finish", session, ticket)
                finally:
                    api("end_read", session)

            def restrict():
                epoch = admin("state", "worker-a")[1]
                admin("observe", "worker-a", epoch, "BAD_RESULT")

            with status_lab(begin, finish) as (server, request):
                first, second, third = [admin.issuer.assertion("maya", "worker-a") for _ in range(3)]
                observed = [request(), request(first), request(first)]
                server.before_release = restrict
                observed.append(request(second))
                server.before_release = lambda: None
                observed.append(request(third))
                if observed != [(401, b""), (200, b"SHIPPED")] + [(403, b"")] * 3:
                    raise RuntimeError("Unexpected response from multiprocess TLS test")
                for label, (code, data) in zip(("Unauthenticated", "Approved", "Replay",
                                                "Revoked after read", "Unused stale grant"), observed):
                    print(label, code, len(data), "body bytes")


if __name__ == "__main__":
    verify()
