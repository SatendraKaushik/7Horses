"""Child processes expose a one-byte interface to the authority."""
from multiprocessing import get_context
import os

from chakra import Denied, Status
from containment import Signal
from worker_limits import WorkerLimits


def _run(pipe):
    try:
        if not pipe.poll(10) or pipe.recv_bytes(5) != b"start":
            return
        from prepare import fixture
        program = fixture()
        pipe.send_bytes(b"ready")
        while True:
            data = pipe.recv_bytes(1)
            if not data:
                return
            choice = program.run(Status(data[0]))
            pipe.send_bytes(bytes([choice]))
    except (EOFError, OSError, ValueError, Denied):
        return
    finally:
        pipe.close()


class Worker:
    def __init__(self, name):
        ctx = get_context("spawn")
        self.name = name
        self.pipe, child = ctx.Pipe()
        self.process = ctx.Process(target=_run, args=(child,), daemon=True)
        self.process.start()
        child.close()
        self.limits = None
        try:
            self.limits = WorkerLimits(self.process)
            self.pipe.send_bytes(b"start")
            if not self.pipe.poll(10) or self.pipe.recv_bytes(5) != b"ready":
                raise RuntimeError("Worker startup failed")
        except BaseException:
            self.close()
            raise

    def matches(self, status, policy):
        try:
            self.pipe.send_bytes(bytes([int(status)]))
            if self.pipe.poll(1) and self.pipe.recv_bytes(1) == bytes([policy.run(status)]):
                return True
        except (OSError, EOFError):
            pass
        return False

    def verify_all(self, policy):
        return (self.process.is_alive() and (os.name != "nt" or self.limits.verified())
                and all(self.matches(status, policy) for status in Status))

    def check(self, cell, status, policy):
        if self.matches(status, policy):
            return
        cell.observe(cell.sensor_ref(self.name), Signal.BAD_RESULT)
        self.close()
        raise Denied()

    def close(self):
        self.pipe.close()
        if self.limits:
            self.limits.close()
        self.process.join(0.5)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(2)
