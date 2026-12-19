"""The only pilot process with order queries, issuance and final release logic."""
from contextlib import ExitStack
import json
from multiprocessing.connection import wait
from secrets import token_urlsafe
from time import monotonic, time

from chakra import Denied, Status, sample
from containment import Mode, Operation, Probe, ROUTES, Signal
from pilot_store import Store, WORKERS
from pilot_worker import Worker
from identity import Verifier


class Authority:
    def __init__(self, store, stack, verifier):
        self.verifier = verifier
        self.store = store
        self.cell = store.cell
        self.policy = sample()[1]
        self.sessions = {}
        self.handles = {}
        self.out_of_scope = {}
        self.workers = {}
        for name in WORKERS:
            self.replace(name)
            stack.callback(self.close_worker, name)

    def close_worker(self, name):
        self.workers[name].close()

    def replace(self, name):
        if name in self.workers:
            self.workers[name].close()
        worker = Worker(name)
        self.workers[name] = worker

    def watch(self):
        return {w.process.sentinel: name for name, w in self.workers.items()
                if self.cell.mode(name) in (Mode.NORMAL, Mode.RECOVERY)}

    def on_exit(self, name):
        # Commit containment before starting a replacement. Never retry a failed canary.
        with self.store.transaction():
            self.cell.observe(self.cell.sensor_ref(name), Signal.BAD_RESULT)
        if self.cell.mode(name) is not Mode.RESTRICTED:
            return
        try:
            self.replace(name)
        except (OSError, EOFError, RuntimeError):
            return
        with self.store.transaction():
            epoch = self.cell.sensor_ref(name).epoch
            self.cell.recover(name, epoch, replaced=True, rotated=True)
            self.probe_worker(name, Probe.INTEGRITY)
            if self.cell.mode(name) is Mode.RECOVERY:
                self.probe_worker(name, Probe.ACCESS)

    def probe_worker(self, name, kind, reported=True, approved=False):
        if self.cell.mode(name) is not Mode.RECOVERY:
            raise Denied()
        if kind is Probe.INTEGRITY:
            healthy = self.workers[name].verify_all(self.policy)
        else:
            healthy = not any(p.worker.name == name for p in self.cell._pending.values())
            try:
                self.cell.issue(name)
            except Denied:
                pass
            else:
                healthy = False
        self.cell.probe(name, self.cell.sensor_ref(name).epoch, kind,
                        healthy=healthy and reported is True, approved=approved)

    def record_scope_miss(self, user, worker, order):
        # A stale session must never be able to restrict a fresh identity.
        self.cell._validate(user, time())
        self.cell._validate(worker, time())
        now = monotonic()
        epoch, attempts = self.out_of_scope.get(user.name, (user.epoch, {}))
        recent = {k: t for k, t in attempts.items() if epoch == user.epoch and now - t < 30}
        recent[order] = now
        if len(recent) >= 3:
            self.out_of_scope.pop(user.name, None)
            self.cell.observe(self.cell.sensor_ref(user.name), Signal.SCOPE_DRIFT)
        else:
            self.out_of_scope[user.name] = (user.epoch, recent)

    def control(self, action, args):
        # Only the separate supervisor pipe can invoke these fixture controls.
        if action == "workers" and not args:
            return {name: w.process.pid for name, w in self.workers.items()}
        if not args or type(args[0]) is not str or args[0] not in self.cell._state:
            raise Denied()
        name, *rest = args
        ref = self.cell.sensor_ref(name)
        if action == "state" and not rest:
            return [self.cell.mode(name).name, ref.epoch]
        if not rest or type(rest[0]) is not int or rest[0] != ref.epoch:
            raise Denied()
        if action == "observe" and len(rest) == 2:
            self.cell.observe(ref, Signal[rest[1]])
        elif action == "review" and len(rest) == 4:
            self.cell.review(name, ref.epoch, Signal[rest[1]],
                             analyst=rest[2], approver=rest[3])
        elif action == "forget" and len(rest) == 2:
            self.cell.forget(name, Signal[rest[1]])
        elif action == "recover" and len(rest) == 3:
            if (self.cell.mode(name) not in (Mode.ISOLATED, Mode.RESTRICTED)
                    or rest[1:] != ["replacement-verified", "credentials-rotated"]):
                raise Denied()
            if name in WORKERS:
                self.replace(name)
            self.cell.recover(name, ref.epoch, replaced=True, rotated=True)
        elif action == "probe" and len(rest) == 4:
            if name in WORKERS:
                self.probe_worker(name, Probe[rest[1]], rest[2], rest[3])
            else:
                self.cell.probe(name, ref.epoch, Probe[rest[1]], healthy=rest[2], approved=rest[3])
        else:
            raise Denied()
        return self.cell.mode(name).name

    def request(self, action, args):
        if action == "exchange" and len(args) == 1:
            now = time()
            self.sessions = {
                k: v for k, v in self.sessions.items()
                if v[0].expires > now and all(
                    self.cell.sensor_ref(lease.name).epoch == lease.epoch for lease in v[:2])
            }
            if len(self.sessions) >= 64:
                raise Denied()
            key = token_urlsafe(32)
            verified = self.verifier.exchange(self.cell, args[0])
            if sum(v[0].name == verified[0].name for v in self.sessions.values()) >= 16:
                raise Denied()
            self.sessions[key] = verified
            return key
        if not args or type(args[0]) is not str or args[0] not in self.sessions:
            raise Denied()
        key, *rest = args
        user, worker, order_id, rights = self.sessions[key]
        if action == "end_read" and not rest and rights == {"STATUS"}:
            del self.sessions[key]
            return None
        if action == "begin" and len(rest) == 2:
            operation, order = rest
            if (type(operation) is not str or operation not in rights
                    or type(order) is not int or not 0 < order < 2**63):
                raise Denied()
            if order != order_id:
                self.record_scope_miss(user, worker, order)
                raise Denied()
            op = Operation[operation]
            handle, status = self.cell.begin(user, worker, op, order)
            self.workers[worker.name].check(self.cell, Status[status], self.policy)
            # Only opaque tickets cross the gateway before the release decision.
            self.handles = {k: v for k, v in self.handles.items() if v[0] in self.cell._pending}
            ticket = token_urlsafe(32)
            self.handles[ticket] = handle, status, op
            return ticket
        if action != "finish" or len(rest) != 1 or type(rest[0]) is not str:
            raise Denied()
        handle, status, op = self.handles.pop(rest[0], (None, None, None))
        if handle is None:
            raise Denied()
        if not self.workers[worker.name].process.is_alive():
            if self.cell.mode(worker.name) is Mode.NORMAL:
                self.cell.observe(self.cell.sensor_ref(worker.name), Signal.BAD_RESULT)
            raise Denied()
        result = self.cell.release(handle, user, worker, ROUTES[op], {"status": status})
        if op is Operation.STATUS:
            return result.status

        db = self.store.db
        db.execute("DELETE FROM jobs WHERE expires<=?", (time(),))
        if db.execute("SELECT count(*) FROM jobs").fetchone()[0] >= 128:
            raise Denied()
        job = token_urlsafe(32)
        db.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?)",
                   (job, user.name, worker.name, user.epoch, worker.epoch, result.order,
                    result.status, min(time() + 30, user.expires, worker.expires)))
        return job

    def deliver(self, job):
        # One internal consumer. No callback URL or client-selected destination.
        db = self.store.db
        row = db.execute("SELECT actor,worker,actor_epoch,worker_epoch,order_id,status,expires "
                         "FROM jobs WHERE id=?", (job,)).fetchone()
        if not row:
            raise Denied()
        db.execute("DELETE FROM jobs WHERE id=?", (job,))
        actor, name, a_epoch, w_epoch, order, status, expiry = row
        user, worker = self.cell.issue(actor), self.cell.issue(name)
        if ((user.epoch, worker.epoch) != (a_epoch, w_epoch) or time() >= expiry
                or not self.workers[name].process.is_alive()):
            raise Denied()
        current = self.cell._read(user, worker, Operation.NOTIFY, order, time())
        if current.name != status:
            raise Denied()
        return {"queue": ROUTES[Operation.NOTIFY], "status": current.name}


def serve(path, api, admin, consumer, public_key, audience):
    """A command is acknowledged only after committing its state, including denials."""
    with ExitStack() as stack:
        for pipe in (api, admin, consumer):
            stack.callback(pipe.close)
        store = Store(path)
        stack.callback(store.close)
        authority = Authority(store, stack, Verifier(public_key, audience))
        admin.send_bytes(b"ready")
        while True:
            workers = authority.watch()
            pipe = wait([*workers, admin, consumer, api])[0]
            if pipe in workers:
                authority.on_exit(workers[pipe])
                continue
            try:
                raw = pipe.recv_bytes(4096)
            except EOFError:
                return
            if pipe is admin and raw == b"stop":
                return
            with store.transaction():
                try:
                    command = json.loads(raw)
                    if type(command) is not list or not command or type(command[0]) is not str:
                        raise Denied()
                    action, *args = command
                    if pipe is api:
                        result = authority.request(action, args)
                    elif pipe is admin:
                        result = authority.control(action, args)
                    elif action == "deliver" and len(args) == 1 and type(args[0]) is str:
                        result = authority.deliver(args[0])
                    else:
                        raise Denied()
                    reply = [True, result]
                except (Denied, KeyError, json.JSONDecodeError, UnicodeError, RecursionError):
                    reply = [False, None]
            pipe.send_bytes(json.dumps(reply).encode("utf8"))
