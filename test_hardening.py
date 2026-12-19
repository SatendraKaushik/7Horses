import os
from contextlib import ExitStack
from multiprocessing.connection import wait
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import jwt

from chakra import Denied
from containment import Mode
from identity import Verifier
from pilot import start
from pilot_authority import Authority
from pilot_store import Store, setup


class PilotCase(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "site.sqlite"
        setup(self.path)


class IdentityAndScope(PilotCase):
    def test_issuer_quota_and_released_read_slot(self):
        with start(self.path) as (api, admin, _):
            keys = [admin.issuer.login("maya", "worker-a") for _ in range(16)]
            self.assertRaises(Denied, admin.issuer.login, "maya", "worker-a")
            other = admin.issuer.login("tara", "worker-b")
            self.assertEqual(api("finish", other, api("begin", other, "STATUS", 42)), "DELIVERED")
            api("end_read", keys[0])
            self.assertRaises(Denied, api, "begin", keys[0], "STATUS", 42)
            self.assertIsInstance(admin.issuer.login("maya", "worker-a"), str)

    def test_replay_wrong_issuer_and_resource_limits(self):
        with start(self.path) as (api, admin, _):
            self.assertRaises(Denied, admin, "issue", "maya", "worker-a")
            issuer = admin.issuer
            token = issuer.assertion("maya", "worker-a")
            self.assertRaises(Denied, api, "exchange", "invalid")
            session = api("exchange", token)
            self.assertRaises(Denied, api, "exchange", token)
            self.assertRaises(Denied, api, "begin", session, "NOTIFY", 42)
            self.assertRaises(Denied, api, "begin", session, "STATUS", 43)
            self.assertEqual(api("finish", session, api("begin", session, "STATUS", 42)), "SHIPPED")
            # Out-of-scope attempts above are rejected before any data access.
            other = issuer.login("maya", "worker-a", order=43)
            self.assertRaises(Denied, api, "begin", other, "STATUS", 43)
            signed = issuer.assertion("maya", "worker-a")
            fields = jwt.decode(signed, issuer.private.public_key(), algorithms=["EdDSA"],
                                audience=issuer.audience)
            headers = {"typ": "chakra-grant+jwt"}
            for change in [{"iss": "other"}, {"aud": "other"}, {"actor_epoch": 0},
                           {"worker_epoch": 0}, {"exp": 1}, {"exp": fields["iat"] + 61},
                           {"order": True}, {"actions": ["SYNC"]}, {"tenant": "south"}]:
                with self.subTest(change=change):
                    wrong = jwt.encode(fields | change, issuer.private,
                                       algorithm="EdDSA", headers=headers)
                    self.assertRaises(Denied, api, "exchange", wrong)
            wrong = jwt.encode(fields, Ed25519PrivateKey.generate(), algorithm="EdDSA",
                               headers=headers)
            self.assertRaises(Denied, api, "exchange", wrong)
            self.assertRaises(Denied, api, "exchange", jwt.encode(
                fields, issuer.private, algorithm="EdDSA"))
            self.assertIsInstance(api("exchange", signed), str)

    def test_two_cells_do_not_share_authority_or_incident(self):
        other = self.path.with_name("second.sqlite")
        setup(other)
        with start(self.path) as (a, first, _), start(other) as (b, second, _):
            signed = first.issuer.assertion("maya", "worker-a")
            user = a("exchange", signed)
            self.assertRaises(Denied, b, "exchange", signed)
            self.assertRaises(Denied, b, "begin", user, "STATUS", 42)
            ticket = a("begin", user, "STATUS", 42)
            for order in (101, 101, 102):
                self.assertRaises(Denied, a, "begin", user, "STATUS", order)
            self.assertEqual(first("state", "maya")[0], "NORMAL")
            self.assertRaises(Denied, a, "begin", user, "STATUS", 103)
            self.assertEqual(first("state", "maya")[0], "RESTRICTED")
            self.assertRaises(Denied, a, "finish", user, ticket)
            fresh = second.issuer.login("maya", "worker-a")
            self.assertEqual(b("finish", fresh, b("begin", fresh, "STATUS", 42)), "SHIPPED")


class Recovery(PilotCase):
    def setUp(self):
        super().setUp()
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        store = Store(self.path)
        self.stack.callback(store.close)
        public = Ed25519PrivateKey.generate().public_key().public_bytes_raw()
        self.authority = Authority(store, self.stack, Verifier(public, "recovery-test"))

    @unittest.skipUnless(os.name == "nt", "Windows Job Objects")
    def test_job_membership_and_limits(self):
        for worker in self.authority.workers.values():
            self.assertTrue(worker.limits.verified())

    def test_real_worker_exit_and_failed_canary(self):
        # Terminate only the disposable child created by this test.
        svc = self.authority
        name = "worker-a"
        old = svc.workers[name]
        monitor = svc.watch()
        unaffected = svc.workers["worker-b"]
        old.process.terminate()
        ready = wait(list(monitor), timeout=5)
        self.assertEqual([monitor[key] for key in ready], [name])
        svc.on_exit(name)
        self.assertIs(svc.cell.mode(name), Mode.RECOVERY)
        self.assertIsNot(svc.workers[name], old)
        self.assertIs(unaffected, svc.workers["worker-b"])
        self.assertTrue(unaffected.process.is_alive())
        self.assertRaises(Denied, svc.cell.issue, name)
        self.assertEqual(len(svc.cell._state[name].probes), 2)
        replacement = svc.workers[name]
        replacement.process.terminate()
        replacement.process.join(5)
        svc.on_exit(name)
        self.assertIs(svc.cell.mode(name), Mode.ISOLATED)
        self.assertIs(svc.workers[name], replacement)
        self.assertRaises(Denied, svc.cell.issue, name)
