"""Offline builder. Run only with the reviewed local fixture in this demo."""

import json
from pathlib import Path

import wasmtime as wasm

from chakra import Denied, Status, load_policy


class Suggestion:
    """Build worker only. Never load modules from requests."""

    def __init__(self, source: str):
        config = wasm.Config()
        config.consume_fuel = True
        config.wasm_threads = False
        config.wasm_gc = False
        self.engine = wasm.Engine(config)
        self.module = wasm.Module(self.engine, source)
        if self.module.imports:
            raise Denied("Host imports are forbidden")
        exports = self.module.exports
        if len(exports) != 1 or exports[0].name != "suggest":
            raise Denied("Expected only suggest")
        kind = exports[0].type
        scalar = [wasm.ValType.i32()]
        if not isinstance(kind, wasm.FuncType) or kind.params != scalar or kind.results != scalar:
            raise Denied("Expected i32 -> i32")

    def run(self, status: Status) -> int:
        try:
            return self._evaluate(status)
        except (wasm.Trap, wasm.WasmtimeError) as error:
            raise Denied() from error

    def _evaluate(self, status: Status) -> int:
        # Never reuse mutable guest memory, globals or fuel across evaluations.
        with wasm.Store(self.engine) as store:
            store.set_limits(memory_size=65536, memories=1, tables=0, instances=1)
            store.set_fuel(10_000)
            instance = wasm.Instance(store, self.module, [])
            return instance.exports(store)["suggest"](store, int(status))


def prepare(plugin: Suggestion) -> bytes:
    # Evaluate the complete domain using synthetic inputs. No live order data.
    choices = [plugin.run(status) for status in Status]
    raw = json.dumps({"version": 1, "choices": choices}).encode("ascii")
    load_policy(raw)
    return raw


def fixture():
    return Suggestion(Path(__file__).with_name("status.wat").read_text("utf-8"))


if __name__ == "__main__":
    raw = prepare(fixture())
    Path(__file__).with_name("policy.json").write_bytes(raw)
    print(raw.decode("ascii"))
