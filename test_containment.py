import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier

from chakra import Denied, Status, sample
from containment import Cell, Mode, Operation, Probe, ROUTES, Signal
from pilot_store import WORKERS, principals


def pilot(**settings):
    return Cell(sample()[0], principals(), WORKERS, **settings)


class ControlTests(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.cell = pilot(clock=lambda: self.now)
        self.user = self.cell.issue("maya")
        self.worker = self.cell.issue("worker-a")

    def begin(self, op=Operation.STATUS):
        return self.cell.begin(self.user, self.worker, op, 42)

    def finish(self, pair, op=Operation.STATUS):
        handle, value = pair
        return self.cell.release(handle, self.user, self.worker, ROUTES[op], {"status": value})

    def signal(self, signal, name="maya"):
        self.cell.observe(self.cell.sensor_ref(name), signal)

    def epoch(self):
        return self.cell.sensor_ref("maya").epoch

    def isolate(self):
        self.signal(Signal.BURST)
        self.signal(Signal.COST)
        self.assertIs(self.cell.mode("maya"), Mode.ISOLATED)

    def reviewed(self):
        self.isolate()
        self.cell.review("maya", self.epoch(), Signal.BURST, analyst="a", approver="b")

    def restore(self):
        self.cell.recover("maya", self.epoch(), replaced=True, rotated=True)
        self.cell.probe("maya", self.epoch(), Probe.INTEGRITY, healthy=True)
        self.cell.probe("maya", self.epoch(), Probe.ACCESS, healthy=True, approved=True)
        self.user = self.cell.issue("maya")
        self.worker = self.cell.issue("worker-a")

    def test_valid_sinks(self):
        for op in Operation:
            with self.subTest(op=op):
                r = self.finish(self.begin(op), op)
                self.assertEqual((r.tenant, r.subject, r.status, r.destination),
                                 ("north", "maya", "SHIPPED", ROUTES[op]))

    def test_pending_actions_cancelled_on_burst(self):
        pending = {op: self.begin(op) for op in Operation}
        self.assertRaises(Denied, self.begin)
        self.assertIs(self.cell.mode("maya"), Mode.RESTRICTED)
        for op in Operation:
            self.assertRaises(Denied, self.finish, pending[op], op)

    def test_slow_requests_dont_accumulate_forever(self):
        for _ in range(20):
            self.finish(self.begin())
            self.now += 1

    def test_different_tenant_unaffected(self):
        self.isolate()
        self.user = self.cell.issue("tara")
        self.assertEqual(self.finish(self.begin()).status, "DELIVERED")
        self.assertRaises(Denied, self.begin, Operation.NOTIFY)

    def test_session_worker_and_cell_cannot_be_substituted(self):
        for replacement in (self.cell.issue("tara"), self.cell.issue("worker-b"),
                            pilot(clock=lambda: self.now).issue("maya")):
            handle, value = self.begin()
            self.assertRaises(Denied, self.cell.release, handle, replacement, self.worker,
                              "response", {"status": value})
            self.assertRaises(Denied, self.finish, (handle, value))

    def test_wrong_destination_consumes_handle(self):
        pair = self.begin()
        self.assertRaises(Denied, self.finish, pair, Operation.SYNC)
        self.assertRaises(Denied, self.finish, pair)

    def test_different_issuance_at_same_instant(self):
        pair = self.begin()
        self.user = self.cell.issue("maya")
        self.assertRaises(Denied, self.finish, pair)

    def test_single_consumer_even_when_concurrent(self):
        pair = self.begin()
        barrier = Barrier(8)

        def attempt(_):
            barrier.wait(timeout=5)
            try:
                self.finish(pair)
                return 1
            except Denied:
                return 0
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(attempt, range(8))), 1)

    def test_worker_failure_is_scoped(self):
        pending = self.begin()
        handle, value = self.begin()
        self.assertRaises(Denied, self.cell.release, handle, self.user, self.worker,
                          "response", {"status": value, "address": "synthetic"})
        self.assertRaises(Denied, self.finish, pending)
        self.assertIs(self.cell.mode("worker-a"), Mode.RESTRICTED)
        self.signal(Signal.EGRESS_VIOLATION, "worker-a")
        self.assertIs(self.cell.mode("worker-a"), Mode.ISOLATED)
        self.worker = self.cell.issue("worker-b")
        self.assertEqual(self.finish(self.begin()).status, "SHIPPED")

    def test_worker_cannot_invent_status(self):
        handle, _ = self.begin()
        self.assertRaises(Denied, self.cell.release, handle, self.user, self.worker,
                          "response", {"status": "DELIVERED"})

    def test_ownership_and_data_rechecked(self):
        key = ("north", 42)
        initial = self.cell.orders[key]
        for changed in (replace(initial, owner="jay"), replace(initial, status=Status.PACKING)):
            pair = self.begin()
            self.cell.orders[key] = changed
            self.assertRaises(Denied, self.finish, pair)
            self.cell.orders[key] = initial

    def test_expiry_and_bounded_outstanding_work(self):
        pair = self.begin()
        self.now += self.cell.REQUEST_TTL
        self.assertRaises(Denied, self.finish, pair)
        self.cell.PER_USER = 1
        self.begin()
        self.assertRaises(Denied, self.begin)
        self.now += self.cell.REQUEST_TTL
        self.finish(self.begin())
        self.now = 159
        pair = self.begin()
        self.now = 160
        self.assertRaises(Denied, self.finish, pair)

    def test_sensor_and_lease_separation(self):
        ref = self.cell.sensor_ref("maya")
        self.assertRaises(Denied, self.cell.begin, ref, self.worker, Operation.STATUS, 42)
        self.assertRaises(Denied, self.cell.observe, self.user, Signal.COST)
        self.assertRaises(Denied, self.cell.observe, ref, Signal.BAD_RESULT)
        self.signal(Signal.COST)
        self.assertRaises(Denied, self.cell.observe, ref, Signal.BURST)

    def test_repeat_evidence_is_not_corroboration(self):
        self.signal(Signal.COST)
        self.signal(Signal.COST)
        self.assertIs(self.cell.mode("maya"), Mode.RESTRICTED)
        self.now += self.cell.SIGNAL_WINDOW
        self.signal(Signal.BURST)
        self.assertIs(self.cell.mode("maya"), Mode.RESTRICTED)

    def test_no_learning_from_one_observer(self):
        self.signal(Signal.COST)
        self.assertRaises(Denied, self.cell.review, "maya", self.epoch(), Signal.COST,
                          analyst="a", approver="b")
        self.signal(Signal.BURST)
        self.assertRaises(Denied, self.cell.review, "maya", self.epoch(), Signal.COST,
                          analyst="a", approver="a")
        self.assertRaises(Denied, self.cell.review, "maya", self.epoch(), Signal.BAD_RESULT,
                          analyst="a", approver="b")
        self.restore()
        self.signal(Signal.COST)
        self.assertIs(self.cell.mode("maya"), Mode.RESTRICTED)

    def test_temporary_memory_is_local(self):
        self.reviewed()
        self.restore()
        self.signal(Signal.BURST, "tara")
        self.assertIs(self.cell.mode("tara"), Mode.RESTRICTED)
        self.signal(Signal.BURST)
        self.assertIs(self.cell.mode("maya"), Mode.ISOLATED)

    def test_memory_expiry(self):
        self.reviewed()
        self.restore()
        self.now += self.cell.MEMORY_TTL
        self.signal(Signal.BURST)
        self.assertIs(self.cell.mode("maya"), Mode.RESTRICTED)

    def test_rule_withdrawal_does_not_restore_access(self):
        self.reviewed()
        self.cell.forget("maya", Signal.BURST)
        self.assertIs(self.cell.mode("maya"), Mode.ISOLATED)
        self.restore()
        self.signal(Signal.BURST)
        self.assertIs(self.cell.mode("maya"), Mode.RESTRICTED)

    def test_failed_recovery_stays_closed(self):
        self.isolate()
        self.assertRaises(Denied, self.cell.recover, "maya", self.epoch(),
                          replaced=True, rotated=False)
        self.cell.recover("maya", self.epoch(), replaced=True, rotated=True)
        epoch = self.epoch()
        self.cell.probe("maya", epoch, Probe.INTEGRITY, healthy=True, approved=True)
        self.assertRaises(Denied, self.cell.issue, "maya")
        self.cell.probe("maya", epoch, Probe.ACCESS, healthy=False)
        self.assertIs(self.cell.mode("maya"), Mode.ISOLATED)
        self.assertRaises(Denied, self.cell.probe, "maya", epoch, Probe.ACCESS, healthy=True, approved=True)

    def test_repeated_integrity_check_cannot_replace_access_check(self):
        self.isolate()
        self.cell.recover("maya", self.epoch(), replaced=True, rotated=True)
        for _ in range(3):
            self.cell.probe("maya", self.epoch(), Probe.INTEGRITY, healthy=True, approved=True)
        self.assertIs(self.cell.mode("maya"), Mode.RECOVERY)
        self.cell.probe("maya", self.epoch(), Probe.ACCESS, healthy=True)
        self.assertIs(self.cell.mode("maya"), Mode.RECOVERY)

    def test_old_permissions_never_revive(self):
        pending = self.begin()
        old = self.user
        self.isolate()
        self.restore()
        self.assertRaises(Denied, self.cell.begin, old, self.worker, Operation.STATUS, 42)
        self.assertRaises(Denied, self.finish, pending)
        self.finish(self.begin())


if __name__ == "__main__":
    unittest.main()
