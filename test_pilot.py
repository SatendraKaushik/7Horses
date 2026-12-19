import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from chakra import Denied
from containment import Operation
from pilot import start
from pilot_store import Store, setup


class SiteTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.sqlite"
        setup(self.path)

    def update(self, query, params=()):
        db = sqlite3.connect(self.path)
        try:
            with db:
                db.execute(query, params)
        finally:
            db.close()

    def test_missing_and_duplicate_bootstrap(self):
        self.assertRaises(FileExistsError, setup, self.path)
        missing = self.path.with_name("bad.sqlite")
        self.assertRaises(sqlite3.OperationalError, Store, missing)
        self.assertFalse(missing.exists())

    def test_missing_scope_fails_closed(self):
        self.update("UPDATE checkpoint SET body='{}'")
        self.assertRaises(RuntimeError, Store, self.path)

    def test_invalid_signal_in_checkpoint_rejected(self):
        db = sqlite3.connect(self.path)
        try:
            state = json.loads(db.execute("SELECT body FROM checkpoint").fetchone()[0])
        finally:
            db.close()
        state["maya"][2] = {"BAD_RESULT": 5}
        self.update("UPDATE checkpoint SET body=?", (json.dumps(state),))
        self.assertRaises(RuntimeError, Store, self.path)

    def test_read_only_admission_does_not_touch_checkpoint(self):
        store = Store(self.path)
        self.addCleanup(store.close)
        cell = store.cell
        previous = store.db.total_changes
        with store.transaction():
            cell.begin(cell.issue("maya"), cell.issue("worker-a"), Operation.STATUS, 42)
        self.assertEqual(store.db.total_changes, previous)

    def test_second_owner_fences_previous_writer(self):
        first = Store(self.path)
        self.addCleanup(first.close)
        second = Store(self.path)
        self.addCleanup(second.close)
        with self.assertRaises(RuntimeError):
            with first.transaction():
                self.fail("stale writer reached its operation")

    def test_independent_reads_and_channel_roles(self):
        with start(self.path) as (api, admin, consume):
            self.assertEqual(len(set(admin("workers").values())), 2)
            self.assertRaises(Denied, api, "issue", "maya", "worker-a")
            self.assertRaises(Denied, consume, "issue", "maya", "worker-a")
            self.assertRaises(Denied, api, "observe", "maya", 1, "COST")
            maya = admin.issuer.login("maya", "worker-a", actions=("STATUS", "NOTIFY"))
            tara = admin.issuer.login("tara", "worker-b")
            self.assertRaises(Denied, api, "begin", maya, "STATUS", 43)
            self.assertRaises(Denied, api, "begin", maya, "STATUS", 42, "south")
            self.assertRaises(Denied, api, "begin", tara, "NOTIFY", 42)
            t = api("begin", maya, "STATUS", 42)
            self.assertNotIn("SHIPPED", t)
            self.assertEqual(api("finish", maya, t), "SHIPPED")
            self.assertEqual(api("finish", tara, api("begin", tara, "STATUS", 42)), "DELIVERED")
            t = api("begin", maya, "STATUS", 42)
            self.assertRaises(Denied, api, "finish", tara, t)
            self.assertRaises(Denied, api, "finish", maya, t)

    def test_ticket_has_one_winner(self):
        with start(self.path) as (api, admin, _):
            session = admin.issuer.login("maya", "worker-a", actions=("STATUS", "NOTIFY"))
            ticket = api("begin", session, "STATUS", 42)

            def race(_):
                try:
                    return api("finish", session, ticket) == "SHIPPED"
                except Denied:
                    return False

            with ThreadPoolExecutor(8) as pool:
                self.assertEqual(sum(pool.map(race, range(32))), 1)

    def test_recheck_sql_ownership_and_queue(self):
        with start(self.path) as (api, admin, consume):
            user = admin.issuer.login("maya", "worker-a", actions=("STATUS", "NOTIFY"))
            pending = api("begin", user, "STATUS", 42)
            job = api("finish", user, api("begin", user, "NOTIFY", 42))
            self.update("UPDATE orders SET owner='jay' WHERE tenant='north' AND id=42")
            self.assertRaises(Denied, api, "finish", user, pending)
            self.assertRaises(Denied, consume, "deliver", job)
            self.update("UPDATE orders SET owner='maya' WHERE tenant='north' AND id=42")
            self.assertRaises(Denied, consume, "deliver", job)

    def test_internal_consumer_only_once(self):
        with start(self.path) as (api, admin, consume):
            user = admin.issuer.login("maya", "worker-a", actions=("STATUS", "NOTIFY"))
            job = api("finish", user, api("begin", user, "NOTIFY", 42))
            self.assertRaises(Denied, api, "deliver", job)
            self.assertEqual(consume("deliver", job)["status"], "SHIPPED")
            self.assertRaises(Denied, consume, "deliver", job)

    def test_fence_across_restart_even_for_healthy_accounts(self):
        with start(self.path) as (api, admin, _):
            session = admin.issuer.login("maya", "worker-b", actions=("STATUS", "NOTIFY"))
            t = api("begin", session, "STATUS", 42)
            job = api("finish", session, api("begin", session, "NOTIFY", 42))
        with start(self.path) as (api, admin, consume):
            self.assertRaises(Denied, api, "begin", session, "STATUS", 42)
            fresh = admin.issuer.login("maya", "worker-b", actions=("STATUS", "NOTIFY"))
            self.assertRaises(Denied, api, "finish", fresh, t)
            self.assertRaises(Denied, consume, "deliver", job)
            self.assertEqual(api("finish", fresh, api("begin", fresh, "STATUS", 42)), "SHIPPED")

    def test_reviewed_incident_survives_restart_and_replacement(self):
        w = "worker-a"
        with start(self.path) as (api, admin, _):
            maya = admin.issuer.login("maya", w)
            t = api("begin", maya, "STATUS", 42)
            epoch = admin("state", w)[1]
            self.assertEqual(admin("observe", w, epoch, "BAD_RESULT"), "RESTRICTED")
            self.assertRaises(Denied, api, "finish", maya, t)
            self.assertRaises(Denied, admin, "observe", w, epoch, "EGRESS_VIOLATION")
            epoch = admin("state", w)[1]
            self.assertEqual(admin("observe", w, epoch, "EGRESS_VIOLATION"), "ISOLATED")
            epoch = admin("state", w)[1]
            admin("review", w, epoch, "BAD_RESULT", "security", "auditor")
        with start(self.path) as (api, admin, _):
            self.assertRaises(Denied, admin.issuer.login, "maya", w)
            self.assertEqual(admin("state", w)[0], "ISOLATED")
            before = admin("workers")
            admin("recover", w, admin("state", w)[1], "replacement-verified", "credentials-rotated")
            after = admin("workers")
            self.assertNotEqual(before[w], after[w])
            self.assertEqual(before["worker-b"], after["worker-b"])
            epoch = admin("state", w)[1]
            admin("probe", w, epoch, "INTEGRITY", True, False)
            self.assertRaises(Denied, admin.issuer.login, "maya", w)
            self.assertEqual(admin("probe", w, epoch, "ACCESS", True, True), "NORMAL")
            fresh = admin.issuer.login("maya", w)
            self.assertEqual(api("finish", fresh, api("begin", fresh, "STATUS", 42)), "SHIPPED")
            self.assertEqual(admin("observe", w, admin("state", w)[1], "BAD_RESULT"), "ISOLATED")

    def test_denial_commits_restriction(self):
        with start(self.path) as (api, admin, _):
            user = admin.issuer.login("maya", "worker-a", actions=("STATUS", "NOTIFY"))
            for _ in range(3):
                api("begin", user, "STATUS", 42)
            self.assertRaises(Denied, api, "begin", user, "STATUS", 42)
        db = sqlite3.connect(self.path)
        try:
            rows = db.execute("SELECT * FROM transitions WHERE mode='RESTRICTED'").fetchall()
            self.assertEqual(len(rows), 1)
            self.assertNotIn(user, str(rows))
        finally:
            db.close()
        with start(self.path) as (_, admin, _):
            self.assertEqual(admin("state", "maya")[0], "RESTRICTED")
