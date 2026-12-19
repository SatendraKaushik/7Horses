"""Single-process reference model. All control-plane calls are trusted test inputs."""

from collections import deque
from dataclasses import dataclass, field
from enum import Enum, auto
from threading import Lock
from time import monotonic

from chakra import Denied, Session, Status, read_status


class Mode(Enum):
    NORMAL = auto()
    RESTRICTED = auto()
    ISOLATED = auto()
    RECOVERY = auto()


class Signal(Enum):
    BURST = auto()             # Measured locally, per session
    SCOPE_DRIFT = auto()       # Repeated out-of-scope resource requests
    COST = auto()              # Independent resource meter
    BAD_RESULT = auto()        # Release gate, per worker
    EGRESS_VIOLATION = auto()  # Independent network observer


class Operation(Enum):
    STATUS = auto()
    NOTIFY = auto()
    SYNC = auto()


class Probe(Enum):
    INTEGRITY = auto()
    ACCESS = auto()


# These are synthetic destinations. This model never sends jobs or network calls.
ROUTES = {
    Operation.STATUS: "response",
    Operation.NOTIFY: "queue:status-notifications",
    Operation.SYNC: "service:delivery",
}


@dataclass(frozen=True)
class Principal:
    tenant: str
    subject: str
    rights: frozenset[Operation]


@dataclass(frozen=True)
class Lease:
    """Fixture for an already authenticated identity. Never deserialize from a client."""
    name: str
    epoch: int
    expires: float
    _binding: object = field(repr=False)
    _issuance: object = field(default_factory=object, repr=False)


@dataclass(frozen=True)
class SensorRef:
    name: str
    epoch: int
    expires: float


@dataclass
class _State:
    mode: Mode = Mode.NORMAL
    epoch: int = 0
    binding: object = field(default_factory=object)
    observations: dict[Signal, float] = field(default_factory=dict)
    remembered: dict[Signal, float] = field(default_factory=dict)
    arrivals: deque = field(default_factory=lambda: deque(maxlen=4))
    probes: set[Probe] = field(default_factory=set)


@dataclass(frozen=True)
class _Pending:
    user: Lease
    worker: Lease
    order: int
    operation: Operation
    status: Status
    expires: float


@dataclass(frozen=True)
class Released:
    destination: str
    tenant: str
    subject: str
    order: int
    status: str


class Cell:
    """Single authority for one pilot cell. Atomicity ends at the in-memory handoff."""

    SIGNAL_WINDOW = 30
    BURST_WINDOW = 1
    MEMORY_TTL = 300
    REQUEST_TTL = 5
    MAX_PENDING = 128
    PER_USER = 8

    def __init__(self, orders, users, workers, *, clock=monotonic, reader=read_status):
        self.orders = orders
        self._reader = reader
        self.users = dict(users)
        self.workers = frozenset(workers)
        if self.workers.intersection(self.users):
            raise ValueError("Separate user and worker identities required")
        self._state = {key: _State() for key in self.users.keys() | self.workers}
        self._clock = clock
        self._lock = Lock()
        self._pending: dict[object, _Pending] = {}

    def mode(self, name):
        with self._lock:
            return self._state[name].mode

    def issue(self, name):
        """Trusted fixture standing in for an issuer after fresh authentication."""
        with self._lock:
            s = self._state[name]
            if s.mode is not Mode.NORMAL:
                raise Denied()
            return Lease(name, s.epoch, self._clock() + 60, s.binding)

    def _change(self, name, mode):
        s = self._state[name]
        s.mode = mode
        s.epoch += 1
        s.binding = object()
        s.probes.clear()
        s.arrivals.clear()
        # Invalidate every outstanding effect that depends on this identity.
        self._pending = {
            handle: p for handle, p in self._pending.items()
            if name not in (p.user.name, p.worker.name)
        }
        if mode is Mode.NORMAL:
            s.observations.clear()

    def _observe(self, name, signal, now):
        s = self._state[name]
        if s.mode is Mode.ISOLATED:
            return
        s.observations = {
            k: t for k, t in s.observations.items()
            if now - t < self.SIGNAL_WINDOW
        }
        s.observations[signal] = now
        remembered = now < s.remembered.get(signal, float("-inf"))
        if remembered or len(s.observations) >= 2 or s.mode is Mode.RECOVERY:
            self._change(name, Mode.ISOLATED)
        elif s.mode is Mode.NORMAL:
            self._change(name, Mode.RESTRICTED)

    def observe(self, identity, signal):
        """Inject an authenticated observation for a specific identity generation."""
        with self._lock:
            now = self._clock()
            self._validate(identity, now, normal=False)
            is_user = identity.name in self.users
            allowed = ((Signal.BURST, Signal.COST, Signal.SCOPE_DRIFT) if is_user else
                       (Signal.BAD_RESULT, Signal.EGRESS_VIOLATION))
            if signal not in allowed:
                raise Denied()
            self._observe(identity.name, signal, now)

    def sensor_ref(self, name):
        """Trusted sensor's current scoped reference, also while restricted."""
        with self._lock:
            return SensorRef(name, self._state[name].epoch, self._clock() + 30)

    def review(self, name, epoch, signal, *, analyst, approver):
        """Model two independent verified roles. Names alone are not authentication."""
        with self._lock:
            s = self._state[name]
            now = self._clock()
            if (s.mode is not Mode.ISOLATED or epoch != s.epoch
                    or signal not in s.observations
                    or now - s.observations[signal] >= self.SIGNAL_WINDOW
                    or not analyst or not approver or analyst == approver):
                raise Denied()
            s.remembered[signal] = now + self.MEMORY_TTL

    def forget(self, name, signal):
        with self._lock:
            self._state[name].remembered.pop(signal, None)

    def recover(self, name, epoch, *, replaced, rotated):
        """Both prerequisites model independent, verified recovery evidence."""
        with self._lock:
            s = self._state[name]
            if (epoch != s.epoch or s.mode not in (Mode.RESTRICTED, Mode.ISOLATED)
                    or replaced is not True or rotated is not True):
                raise Denied()
            self._change(name, Mode.RECOVERY)

    def probe(self, name, epoch, kind, *, healthy, approved=False):
        with self._lock:
            s = self._state[name]
            if s.mode is not Mode.RECOVERY or epoch != s.epoch or type(kind) is not Probe:
                raise Denied()
            if healthy is not True:
                self._change(name, Mode.ISOLATED)
                return
            s.probes.add(kind)
            if s.probes == set(Probe) and approved is True:
                self._change(name, Mode.NORMAL)

    def _validate(self, identity, now, *, normal=True):
        expected = Lease if normal else SensorRef
        if type(identity) is not expected:
            raise Denied()
        s = self._state.get(identity.name)
        if (s is None or identity.epoch != s.epoch or not now < identity.expires
                or (normal and (s.mode is not Mode.NORMAL or identity._binding is not s.binding))):
            raise Denied()

    def _read(self, user, worker, operation, order, now):
        self._validate(user, now)
        self._validate(worker, now)
        principal = self.users.get(user.name)
        if (principal is None or worker.name not in self.workers
                or operation not in ROUTES or operation not in principal.rights):
            raise Denied()
        session = Session(principal.tenant, principal.subject, user.expires)
        return self._reader(self.orders, session, order, now)

    def begin(self, user, worker, operation, order):
        """Read an authorized status. No business output has been released yet."""
        with self._lock:
            now = self._clock()
            self._validate(user, now)
            if user.name not in self.users:
                raise Denied()
            arrivals = self._state[user.name].arrivals
            arrivals.append(now)
            if len(arrivals) == 4 and now - arrivals[0] < self.BURST_WINDOW:
                self._observe(user.name, Signal.BURST, now)
                raise Denied()
            status = self._read(user, worker, operation, order, now)
            self._pending = {key: p for key, p in self._pending.items() if now < p.expires}
            if (len(self._pending) >= self.MAX_PENDING or
                    sum(p.user.name == user.name for p in self._pending.values()) >= self.PER_USER):
                raise Denied()
            handle = object()
            self._pending[handle] = _Pending(user, worker, order, operation, status,
                                             min(now + self.REQUEST_TTL, user.expires, worker.expires))
            return handle, status.name

    def release(self, handle, user, worker, destination, result):
        """Consume exactly once. A denial consumes the handle too."""
        with self._lock:
            now = self._clock()
            p = self._pending.pop(handle, None)
            if (p is None or p.user != user or p.worker != worker
                    or now >= p.expires or destination != ROUTES[p.operation]):
                raise Denied()
            current = self._read(user, worker, p.operation, p.order, now)
            if current != p.status:
                raise Denied()
            if (type(result) is not dict or len(result) != 1
                    or type(result.get("status")) is not str
                    or result["status"] != current.name):
                self._observe(worker.name, Signal.BAD_RESULT, now)
                raise Denied()
            principal = self.users[user.name]
            return Released(ROUTES[p.operation], principal.tenant, principal.subject,
                            p.order, current.name)
