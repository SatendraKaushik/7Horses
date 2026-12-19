"""Local supervisor. Production must separate the holders of the three pipe endpoints."""
from contextlib import contextmanager
import json
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

from secrets import token_urlsafe

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from identity import LabIssuer
from chakra import Denied
from pilot_authority import serve
from pilot_store import setup


class Channel:
    def __init__(self, pipe):
        self.pipe = pipe
        self.lock = Lock()

    def __call__(self, action, *args):
        request = json.dumps([action, *args], allow_nan=False).encode()
        if len(request) > 4096:
            raise Denied()
        with self.lock:
            self.pipe.send_bytes(request)
            if not self.pipe.poll(6):
                self.pipe.close()
                raise TimeoutError("Authority did not acknowledge")
            ok, value = json.loads(self.pipe.recv_bytes(4096))
            if ok is not True:
                raise Denied()
            return value


@contextmanager
def start(path):
    ctx = get_context("spawn")
    pairs = [ctx.Pipe() for _ in range(3)]
    api, admin, consumer = [Channel(parent) for parent, _ in pairs]
    signer = Ed25519PrivateKey.generate()
    audience = "urn:chakravyuha:cell:" + token_urlsafe(24)
    admin.issuer = LabIssuer(signer, audience, admin, api)
    service = ctx.Process(target=serve, args=(path, *(child for _, child in pairs),
                                             signer.public_key().public_bytes_raw(), audience))
    service.start()
    for _, child in pairs:
        child.close()
    try:
        if not admin.pipe.poll(20) or admin.pipe.recv_bytes(5) != b"ready":
            raise RuntimeError("Authority unavailable")
        yield api, admin, consumer
    finally:
        if service.is_alive() and not admin.pipe.closed:
            try:
                admin.pipe.send_bytes(b"stop")
            except OSError:
                pass
        for parent, _ in pairs:
            parent.close()
        service.join(5)
        if service.is_alive():
            service.terminate()
            service.join(2)


def must_deny(call, *args):
    try:
        call(*args)
    except Denied:
        return
    raise RuntimeError("Expected a denial")


def run():
    with TemporaryDirectory() as tmp:
        db = Path(tmp) / "cell.sqlite"
        setup(db)
        with start(db) as (api, admin, consumer):
            maya = admin.issuer.login("maya", "worker-a", actions=("STATUS", "NOTIFY"))
            tara = admin.issuer.login("tara", "worker-b")
            print("Worker process IDs", admin("workers"))
            pending = api("begin", maya, "STATUS", 42)
            job = api("finish", maya, api("begin", maya, "NOTIFY", 42))
            epoch = admin("state", "worker-a")[1]
            admin("observe", "worker-a", epoch, "BAD_RESULT")
            must_deny(api, "finish", maya, pending)
            print("Revoked before release. No response data returned.")
            print("Second tenant", api("finish", tara, api("begin", tara, "STATUS", 42)))
        with start(db) as (api, admin, consumer):
            print("After restart", admin("state", "worker-a")[0])
            must_deny(consumer, "deliver", job)
            must_deny(api, "begin", tara, "STATUS", 42)
            print("Old queue item and previous credentials rejected.")


if __name__ == "__main__":
    run()
