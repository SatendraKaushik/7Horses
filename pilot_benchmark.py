"""Low-rate latency check of the two IPC calls on the actual SQLite/worker path."""
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns, sleep

from chakra import Denied
from pilot import start
from pilot_store import setup


def contention(api, admin):
    """Simulate 32 callers sharing an expired permission and a healthy neighbor."""
    maya = admin.issuer.login("maya", "worker-a")
    tara = admin.issuer.login("tara", "worker-b")
    pending = api("begin", maya, "STATUS", 42)
    epoch = admin("state", "worker-a")[1]
    admin("observe", "worker-a", epoch, "BAD_RESULT")

    def call(i):
        if i in (128, 512, 896):
            ticket = api("begin", tara, "STATUS", 42)
            if api("finish", tara, ticket) != "DELIVERED":
                raise RuntimeError("Unrelated caller failed")
            return 1
        try:
            api("begin", maya, "STATUS", 42)
        except Denied:
            return 0
        raise RuntimeError("Stale session admitted")

    try:
        api("finish", maya, pending)
    except Denied:
        pass
    else:
        raise RuntimeError("Released a restricted result")
    with ThreadPoolExecutor(32) as pool:
        counters = list(pool.map(call, range(1027)))
    print("32 caller threads,", counters.count(0), "denials,", sum(counters), "healthy reads")


def run():
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "run.sqlite"
        setup(path)
        with start(path) as (api, admin, _), ThreadPoolExecutor(3) as pool:
            clients = [
                (admin.issuer.login("maya", "worker-a"), 42, "SHIPPED"),
                (admin.issuer.login("tara", "worker-b"), 42, "DELIVERED"),
                (admin.issuer.login("jay", "worker-a", order=43), 43, "PACKING"),
            ]

            def timed(client):
                token, order, expected = client
                begin = perf_counter_ns()
                ticket = api("begin", token, "STATUS", order)
                status = api("finish", token, ticket)
                elapsed = (perf_counter_ns() - begin) / 1_000_000
                if status != expected:
                    raise RuntimeError("Unexpected response")
                return elapsed

            results = []
            for batch in range(20):
                if batch:
                    sleep(1.05)  # Respect the pilot burst limit, outside timed operations.
                for _ in range(3):
                    results.extend(pool.map(timed, clients))
            sleep(1.05)
            contention(api, admin)
    results.sort()
    print(len(results), "correct reads with three caller threads")
    for p in (50, 95, 99, 100):
        print(f"p{p} {results[ceil(len(results) * p / 100) - 1]:.3f} ms")


if __name__ == "__main__":
    run()
