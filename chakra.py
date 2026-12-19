"""Chakravyuha local experiment. One trusted, single-threaded host with fake data."""

import json
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path
from time import monotonic


class Denied(Exception):
    """Use one public failure for missing and unauthorized resources."""


class Status(IntEnum):
    PACKING = 1
    SHIPPED = 2
    DELIVERED = 3


@dataclass(frozen=True)
class Session:
    # In production, only verified server-side identity may populate these.
    tenant: str
    subject: str
    expires: float


@dataclass(frozen=True)
class Order:
    owner: str
    status: Status
    address: str  # Deliberately private. Never passed into WebAssembly.


def read_status(orders, session, order_id, now):
    if not session.tenant or not session.subject or not now < session.expires:
        raise Denied()
    if type(order_id) is not int:
        raise Denied()
    order = orders.get((session.tenant, order_id))
    if order is None or order.owner != session.subject or type(order.status) is not Status:
        raise Denied()
    return order.status


def render(status: Status, suggestion: int) -> str:
    # The plugin can neither invent a status nor provide text, links or commands.
    if suggestion == 0:
        return status.name
    if suggestion == 1 and status == Status.SHIPPED:
        return "SHIPPED. Tracking is available."
    raise Denied()


@dataclass(frozen=True)
class Prepared:
    choices: tuple[int, ...]

    def run(self, status: Status) -> int:
        return self.choices[status.value - 1]


def _unique_keys(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise Denied()
    return record


def load_policy(raw: bytes) -> Prepared:
    # V1 has exactly three slots in numeric status order. Refuse unknown formats.
    if len(raw) > 256:
        raise Denied()
    try:
        record = json.loads(raw.decode("ascii"), object_pairs_hook=_unique_keys)
    except ValueError:
        raise Denied() from None
    if type(record) is not dict or set(record) != {"version", "choices"}:
        raise Denied()
    if type(record["version"]) is not int or record["version"] != 1:
        raise Denied()
    choices = record["choices"]
    if type(choices) is not list or len(choices) != 3 or len(Status) != 3:
        raise Denied()
    for status in Status:
        choice = choices[status.value - 1]
        if type(choice) is not int:
            raise Denied()
        render(status, choice)
    return Prepared(tuple(choices))


def bind_status(orders, policy, session, order_id, *, clock=monotonic):
    """Trusted host binds one order selected by the user. Tool accepts no arguments."""
    def check():
        status = read_status(orders, session, order_id, clock())
        choice = policy.run(status)
        # Recheck authorization before returning the response.
        if read_status(orders, session, order_id, clock()) != status:
            raise Denied()
        return render(status, choice)

    return check


def sample():
    orders = {
        ("north", 42): Order("maya", Status.SHIPPED, "Private A"),
        ("north", 43): Order("jay", Status.PACKING, "Private B"),
        ("south", 42): Order("maya", Status.DELIVERED, "Private C"),
    }
    session = Session("north", "maya", monotonic() + 60)
    with Path(__file__).with_name("policy.json").open("rb") as file:
        policy = load_policy(file.read(257))
    return orders, policy, session


if __name__ == "__main__":
    data, policy, identity = sample()
    my_status = bind_status(data, policy, identity, 42)
    print("Selected order:", my_status())
    try:
        bind_status(data, policy, identity, 43)()
    except Denied:
        print("Another customer's order: DENIED")
    else:
        raise RuntimeError("Unauthorized read")
