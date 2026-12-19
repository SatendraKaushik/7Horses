"""Single-host SQLite authority for synthetic data and containment checkpoints."""
from contextlib import contextmanager
import json
from math import isfinite
from pathlib import Path
import sqlite3
from time import sleep, time

from chakra import Denied, Status, sample
from containment import Cell, Mode, Operation, Principal, Signal


WORKERS = ("worker-a", "worker-b")


def principals():
    return {
        "maya": Principal("north", "maya", frozenset(Operation)),
        "jay": Principal("north", "jay", frozenset([Operation.STATUS])),
        "tara": Principal("south", "maya", frozenset([Operation.STATUS])),
    }


def setup(path):
    """Bootstrap is explicit. Opening a missing database must never reset restrictions."""
    path = Path(path)
    path.touch(mode=0o600, exist_ok=False)
    db = sqlite3.connect(path)
    try:
        orders, _, _ = sample()
        with db:
            db.execute("CREATE TABLE orders(tenant TEXT, id INTEGER, owner TEXT, "
                       "status INTEGER, PRIMARY KEY(tenant,id)) STRICT")
            db.executemany("INSERT INTO orders VALUES(?,?,?,?)", [
                (tenant, key, order.owner, int(order.status))
                for (tenant, key), order in orders.items()
            ])
            db.execute("CREATE TABLE checkpoint(id INTEGER PRIMARY KEY CHECK(id=1), "
                       "revision INTEGER, saved REAL, body TEXT) STRICT")
            db.execute("CREATE TABLE jobs(id TEXT PRIMARY KEY, actor TEXT, worker TEXT, "
                       "actor_epoch INTEGER, worker_epoch INTEGER, order_id INTEGER, "
                       "status TEXT, expires REAL) STRICT")
            db.execute("CREATE TABLE transitions(revision INTEGER, saved REAL, "
                       "scope INTEGER, mode TEXT, epoch INTEGER, "
                       "PRIMARY KEY(revision,scope)) STRICT")
            initial = Cell({}, principals(), WORKERS)
            db.execute("INSERT INTO checkpoint VALUES(1,0,?,?)", (time(), snapshot(initial)))
            db.execute("PRAGMA user_version=2")
    finally:
        db.close()


def read_order(db, session, order, now):
    if type(order) is not int or not 0 < order < 2**63 or now >= session.expires:
        raise Denied()
    row = db.execute("SELECT status FROM orders WHERE tenant=? AND owner=? AND id=?",
                     (session.tenant, session.subject, order)).fetchone()
    if row is None:
        raise Denied()
    return Status(row[0])


def snapshot(cell):
    # Short-lived arrival counts expire during the restart hold below.
    return json.dumps({
        name: [s.mode.name, s.epoch,
               {k.name: v for k, v in s.observations.items()},
               {k.name: v for k, v in s.remembered.items()}]
        for name, s in cell._state.items()
    }, allow_nan=False, sort_keys=True)


def restore(cell, body):
    records = json.loads(body)
    if type(records) is not dict or records.keys() != cell._state.keys():
        raise RuntimeError("Invalid scope inventory")
    for name, record in records.items():
        mode, epoch, observations, remembered = record
        if (type(epoch) is not int or not 0 <= epoch < 2**63 - 1
                or type(observations) is not dict or type(remembered) is not dict):
            raise RuntimeError("Invalid checkpoint")
        times = [*observations.values(), *remembered.values()]
        if any(type(v) not in (float, int) or not isfinite(v) or v < 0 for v in times):
            raise RuntimeError("Invalid checkpoint times")
        allowed = ({"BAD_RESULT", "EGRESS_VIOLATION"} if name in WORKERS
                   else {"BURST", "COST", "SCOPE_DRIFT"})
        if not (observations.keys() | remembered.keys()) <= allowed:
            raise RuntimeError("Invalid signal class")
        s = cell._state[name]
        s.mode = Mode[mode]
        # A restart fences previously queued actions and all earlier control messages.
        s.epoch = epoch + 1
        s.observations = {Signal[k]: float(v) for k, v in observations.items()}
        s.remembered = {Signal[k]: float(v) for k, v in remembered.items()}


class Store:
    """One active writer. A newer startup fences a stale owner at its next transaction."""

    def __init__(self, path):
        uri = Path(path).resolve().as_uri() + "?mode=rw"
        self.db = sqlite3.connect(uri, uri=True, timeout=1, isolation_level=None)
        try:
            self.db.execute("PRAGMA trusted_schema=OFF")
            self.db.execute("PRAGMA synchronous=EXTRA")
            if self.db.execute("PRAGMA user_version").fetchone() != (2,):
                raise RuntimeError("Unsupported store")
            self.cell = Cell(self.db, principals(), WORKERS, clock=time, reader=read_order)
            self.revision = None
            with self.transaction():
                pass
            if self.revision > 1:
                # Fence the former owner first. Let its entire rate window expire
                # before accepting traffic without its transient arrival counters.
                sleep(self.cell.BURST_WINDOW)
        except BaseException:
            self.db.close()
            raise

    @contextmanager
    def transaction(self):
        # Infrastructure errors are fatal to this process. A domain denial is
        # caught INSIDE the transaction by the caller so restrictions still commit.
        self.db.execute("BEGIN IMMEDIATE")
        try:
            rev, saved, body = self.db.execute(
                "SELECT revision,saved,body FROM checkpoint WHERE id=1").fetchone()
            if time() < saved:
                raise RuntimeError("Clock moved backwards")
            if self.revision is None:
                restore(self.cell, body)
            elif rev != self.revision:
                raise RuntimeError("Another authority has taken ownership")
            yield
            updated = snapshot(self.cell)
            if updated != body:
                rev += 1
                now = time()
                before = json.loads(body)
                # Only ordinal scope, mode and epoch. No credentials, order values or bodies.
                for slot, (name, state) in enumerate(sorted(self.cell._state.items())):
                    if before[name][1] != state.epoch:
                        self.db.execute("INSERT INTO transitions VALUES(?,?,?,?,?)",
                                        (rev, now, slot, state.mode.name, state.epoch))
                self.db.execute("UPDATE checkpoint SET revision=?,saved=?,body=? WHERE id=1",
                                (rev, now, updated))
            self.db.execute("COMMIT")
            self.revision = rev
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise

    def close(self):
        self.db.close()
