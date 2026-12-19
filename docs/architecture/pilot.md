# Which programs run on my computer?

[Architecture](../../ARCHITECTURE.md) | [Run locally](../../README.md) | [Measurements](performance.md)

The local demo starts an authority and two workers. The authority checks the rules. Each worker helps with one small calculation. If one worker stops, the other can still help a different customer.

```mermaid
sequenceDiagram
    participant App
    participant Authority
    participant Orders
    participant Worker
    App->>Authority: Can Maya see order 42?
    Authority->>Orders: Check the owner and status
    Orders-->>Authority: Status code
    Authority->>Worker: Check this code
    Worker-->>Authority: Suggested result
    Authority->>Orders: Check again
    Orders-->>Authority: Still Maya's order
    Authority-->>App: Access still allowed. Show SHIPPED.
```

## Code guide

| Module | Owns | Cannot do through its ordinary interface |
| --- | --- | --- |
| [pilot_https.py](../../pilot_https.py) | One TLS order route using signed assertions | Choose a tenant or return a pending status to the client |
| [identity.py](../../identity.py) | Lab signing helper and authority verification | Authorize an order outside the signed scope |
| [worker_limits.py](../../worker_limits.py) | Windows Job Object membership and limits | Alter the network permissions of the host |
| [pilot.py](../../pilot.py) | Process lifecycle and three local pipe clients | Resume an old session after authority restart |
| [pilot_authority.py](../../pilot_authority.py) | Ticket issuance, current access checks, final response, queue admission and consumption | Grant general SQL or a caller-chosen external destination via the API |
| [pilot_store.py](../../pilot_store.py) | Tenant and owner query, generation check, SQLite checkpoint, transition journal and job rows | Bootstrap a missing checkpoint during normal open |
| [pilot_worker.py](../../pilot_worker.py) | Two replaceable worker processes with one-byte messages | Pass arbitrary output back as an approved response |
| [containment.py](../../containment.py) | Scoped restrictions, generation changes, review and recovery transitions | Restore a previous lease by clearing a restriction |

## Decisions and failure ordering

1. The lab supervisor signs a scoped grant for a fixture identity. The authority receives a public key and independently checks the signature, boot audience, generations, expiry and scope before issuing an opaque session. Process startup passes pipe endpoints directly. Runtime exchanges use bounded byte messages and exclude executable object deserialization from the worker protocol.
2. Beginning a read selects only the authorized status with tenant, owner and order in the SQL predicate. A worker receives one status code. It evaluates the included extension with no host imports, bounded fuel and memory. The authority compares the suggestion to a reviewed table. The gateway receives a random ticket, with no order data yet.
3. The authority consumes the ticket once. It rechecks identity, generation, permission, worker availability, ownership and status. Only the canonical approved status can be sent. A later socket failure or revocation cannot retract a committed handoff.
4. A separate notification operation stores a short-lived job with both generations. Only the consumer channel can attempt delivery. Consumption checks both generations, current ownership and status and deletes the job in one transaction. The resulting receipt stays in the harness. There is no external delivery or guaranteed retry after a crash.
5. Restrictions, reviewed recurrence rules, expiry, signal history and generation transitions persist before a reply, even when the operation itself is denied. The transition journal records an ordinal scope, revision, time, mode and epoch. It lacks independent tamper protection.
6. On reopening the same database, the new owner advances every generation. An older owner fails its next transaction. Old tickets, pending jobs, sessions and incomplete recovery probes cannot carry forward. One full burst window passes before traffic resumes. Even legitimate pending jobs require resubmission under fresh authority.
7. The [worker exit monitor](hardening.md) can replace an unexpectedly stopped worker and run two probes. Reopening still requires explicit clearance. Reviewer identities and approval are supplied by the harness. Production requires independent authenticated verifiers.

## Security limits

The trusted supervisor holds all three endpoints. The authority combines data and release controls. The processes run under the same OS account. The WebAssembly guest has no network imports, but the Python host has no OS-enforced egress restriction. A compromised supervisor, host or database owner could bypass the lab. The store has one active authority, a trusted local clock, no external rollback protection and no regional replication.

Only synthetic data is supported. The example deletes its temporary directory after the run. Persistence is tested across authority restarts **within** a run. Separate invocations create fresh fixtures. The design excludes general customer uploads, financial writes and public deployment.

The next release gate must demonstrate separate OS identities and network enforcement, independently verified application and user identities, durable recovery after abrupt host loss and a queue consumer outside the authority's trust domain.

See [SQLite transactions](https://www.sqlite.org/lang_transaction.html), [durability options](https://www.sqlite.org/pragma.html#pragma_synchronous) and [Wasmtime security](https://docs.wasmtime.dev/security.html) for the underlying mechanisms.

## The small Python example

<details>
<summary>How chakra.py chooses a message without running the helper on a real order</summary>

The trusted application binds the tool once for the selected order.

```python
from chakra import bind_status, sample

orders, policy, session = sample()
check_selected_order = bind_status(orders, policy, session, 42)
print(check_selected_order())
```

In a real integration expose only a zero-argument RPC to the assistant. Route the result to the authenticated session. Never give an untrusted caller a Python interpreter, a reference to the host's memory, or access to the binding function. A Python closure provides a convenient interface. The host process itself must be trusted.

The [builder](../../prepare.py) tries the three possible statuses in advance. The [small example](../../chakra.py) reads the resulting table from [policy.json](../../policy.json). The full pilot also runs a helper and compares its result with this table.

**Only presentation choices are precomputed.** An authorization decision depends on current data. The host checks it on every call. A change of owner or an expired session blocks a subsequent call even if the assistant retains the operation.

| Input to the offline extension | Accepted response codes | Meaning |
| --- | --- | --- |
| Packing | 0 | Show status |
| Shipped | 0 or 1 | Show status, optionally mention tracking |
| Delivered | 0 | Show status |

The host supplies all text. No extension output can specify an address, URL, database query or new action. Even a valid but malicious table can suppress the optional tracking message. It cannot change the actual order status through this interface.

The example is deliberately small. For an application with no external extensions, use a built-in rule. A reviewed table is useful when developers need a customizable rule over a small, closed set. Large input spaces, changing permissions, free text and arbitrary AI decisions require separate designs. Never silently fall back to live extension execution.

To rebuild the included table from [status.wat](../../status.wat), run `.\.venv\Scripts\python.exe prepare.py` at the project root, then run the tests. Only build the included example locally. The resource limits apply to execution and do not protect the compilation step. Keep untrusted builds away from secrets and network access.

</details>
