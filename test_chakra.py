import unittest
from dataclasses import replace
from time import monotonic

import wasmtime as wasm

from chakra import Denied, Status, bind_status, load_policy, sample
from prepare import Suggestion, fixture as status_guest, prepare


def fixture(body, declarations=""):
    return f"""(module {declarations}
        (func (export "suggest") (param i32) (result i32) {body}))"""


class BoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.plugin, cls.identity = sample()

    def setUp(self):
        self.orders = self.rows.copy()

    def tool(self, key=42, *, guest=None, identity=None, clock=monotonic):
        return bind_status(self.orders, guest or self.plugin,
                           identity or self.identity, key, clock=clock)

    def test_exhaustive_equivalence(self):
        guest = status_guest()
        self.assertEqual(load_policy(prepare(guest)), self.plugin)
        for status in Status:
            self.assertEqual(guest.run(status), self.plugin.run(status))

    def test_invalid_table(self):
        for raw in (b"", b"x" * 257, b"null", b'{"version":1,"choices":[0]}',
                    b'{"version":2,"version":1,"choices":[0,1,0]}',
                    b'{"version":2,"choices":[0,1,0]}',
                    b'{"version":1,"choices":[0,true,0]}',
                    b'{"version":1,"choices":[1,1,0]}',
                    b'{"version":1,"choices":[0,1,99]}'):
            with self.subTest(raw=raw):
                self.assertRaises(Denied, load_policy, raw)

    def test_invalid_suggestion_blocks_build(self):
        self.assertRaises(Denied, prepare, Suggestion(fixture("i32.const 1")))

    def test_status_only(self):
        self.assertEqual(self.tool()(), "SHIPPED. Tracking is available.")

    def test_reject_ambiguous_identifiers_and_unknown_status(self):
        self.assertRaises(Denied, self.tool(42.0))
        self.assertRaises(Denied, self.tool(identity=replace(self.identity, subject="")))
        self.orders["north", 42] = replace(self.rows["north", 42], status=4)
        self.assertRaises(Denied, self.tool())

    def test_same_id_different_tenants(self):
        south = replace(self.identity, tenant="south")
        self.assertEqual(self.tool(identity=south)(), "DELIVERED")
        self.assertRaises(Denied, self.tool(identity=replace(south, tenant="west")))

    def test_unknown_and_wrong_owner(self):
        for key in (43, 404):
            with self.subTest(key=key):
                self.assertRaises(Denied, self.tool(key))

    def test_bound_tool_cannot_take_an_id(self):
        self.assertRaises(TypeError, self.tool(), 43)

    def test_revoked_ownership(self):
        check = self.tool()
        check()
        self.orders["north", 42] = replace(self.rows["north", 42], owner="jay")
        self.assertRaises(Denied, check)

    def test_expired_before_or_during_run(self):
        expiry = self.identity.expires
        self.assertRaises(Denied, self.tool(clock=lambda: expiry))
        self.assertRaises(Denied, self.tool(clock=iter([expiry - 1, expiry]).__next__))

    def test_no_host_imports(self):
        for name in ("socket", "read_file", "query_database", "write_order"):
            with self.subTest(name=name):
                wat = fixture("i32.const 0", f'(import "host" "{name}" (func))')
                self.assertRaises(Denied, Suggestion, wat)

    def test_wrong_interface(self):
        self.assertRaises(Denied, Suggestion, '(module (func (export "suggest")))')

    def test_unknown_result(self):
        self.assertRaises(Denied, self.tool(guest=Suggestion(fixture("i32.const 99"))))

    def test_tracking_for_unshipped_order(self):
        jay = replace(self.identity, subject="jay")
        guest = Suggestion(fixture("i32.const 1"))
        self.assertRaises(Denied, self.tool(43, guest=guest, identity=jay))

    def test_no_guest_state_carries_over(self):
        guest = Suggestion(fixture("global.get 0 i32.const 1 global.set 0",
                                   "(global (mut i32) (i32.const 0))"))
        check = self.tool(guest=guest)
        self.assertEqual([check(), check()], ["SHIPPED", "SHIPPED"])

    def test_memory_limit(self):
        guest = Suggestion(fixture("i32.const 0", "(memory 2)"))
        self.assertRaises(wasm.WasmtimeError, guest._evaluate, Status.SHIPPED)
        self.assertRaises(Denied, self.tool(guest=guest))

    def test_runaway_computation(self):
        guest = Suggestion(fixture("(loop br 0) i32.const 0"))
        with self.assertRaises(wasm.Trap) as trap:
            guest._evaluate(Status.SHIPPED)
        self.assertEqual(trap.exception.trap_code, wasm.TrapCode.OUT_OF_FUEL)
        self.assertRaises(Denied, self.tool(guest=guest))


if __name__ == "__main__":
    unittest.main()
