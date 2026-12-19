# How do we know the checks work?

[Architecture](../../ARCHITECTURE.md) | [Previous](performance.md) | [Next](roadmap.md)

We try a question Maya may ask, one she may not ask, and a third where permission changes halfway through. For a blocked request we check both the error code and whether any order details came back.

Run the [test commands](../../README.md) from the project folder. The checklist at the bottom also includes tests still needed for a future service.

## Multiprocess evidence

The [pilot tests](../../test_pilot.py) cover scoped SQL reads, stale-owner rejection, a single winner across 32 attempts, reviewed recurrence after restart, worker replacement and queue consumption. The [v0.4 tests](../../test_hardening.py) add signed scope, two cells, per-actor quotas, Windows job checks and actual worker exits. The [TLS test](../../pilot_https.py) observed 401 with no body, 200 with SHIPPED, then three 403 responses with empty bodies for replay, restriction before release and unused stale authority. See [current limitations](pilot.md#security-limits).

## Read the five HTTPS results

[The connection demo](../../pilot_https.py) runs on this computer at `127.0.0.1`. It creates a temporary certificate for the test client only. It leaves the system’s trust settings alone.

| What happened? | Code | What the client receives |
| --- | --- | --- |
| No signed permission | 401 | Empty body |
| Maya has permission | 200 | SHIPPED |
| Someone reuses the same signed permission | 403 | Empty body |
| The helper loses access after reading | 403 | Empty body |
| An unused permission belongs to the old helper | 403 | Empty body |

An empty body means the client gets the error code without any order details.

## Earlier single-process evidence

Run `python -m unittest test_containment` to exercise [the containment model](../../containment.py). The models for notification and delivery use separate fixture permissions. The status read itself never grants either permission.

| Demonstrated on this workstation | Outside the evidence |
| --- | --- |
| Verified loopback TLS 1.3, a status read, restriction after read before handoff and retry denial | Public edge, distributed trust, external identity provider, production HTTP parser, independent data service |
| A concurrent single-use release, manual sensor events, temporary reviewed escalation, fencing and recovery transitions | A production anomaly detector, persistent incident memory, automatic host replacement, independent reviewer authentication |
| In-memory receipts for an approved notification and a partner operation, blocked pending handles for all three channels | Actual broker or external traffic, egress network enforcement, database writes, disconnection after commit, streaming and region failover |

**Next release gate.** Run two separate worker identities against a separately administered data service and egress boundary. Deliberately pause notification delivery, invalidate one worker while a read and a job are pending, then resume. Require no new protected release for the stale generation, continued service for unaffected users, and rejection after a controller restart. Measure revocation propagation and any already committed effects independently.

## Minimum verification matrix

| Test | Observable acceptance condition |
| --- | --- |
| T01. No valid session, wrong audience or expired evidence | No protected data call or successful action. Minimal error. No raw credential in telemetry. |
| T02. Same resource ID across tenants, including pooled connections and mixed streams | Every response belongs to the authenticated recipient. No cross-tenant cache, stream or connection state reuse. |
| T03. One incorrect allow at gateway | Service or data authority rejects the unauthorized operation using independent evidence. |
| T04. App omits its ownership filter | Storage role and data service still prevent other rows or fields being read or changed. |
| T05. Extra private field, unexpected header or wrong response binding | No protected byte is sent. Synthetic markers are absent from client, logs, traces and caches. |
| T06. Unauthorized outbound call or callback | Enforcement outside the worker blocks the attempt. Destination receives no data. |
| T07. Authorization removed mid-stream | Future protected delivery stops within the agreed bound. Report any already-delivered data separately. |
| T08. Concurrent cancellation and retry after lost acknowledgement | One legal state transition. One logical event. Same authorized result or a consistent conflict. |
| T09. Policy expiry or identity outage | No new authority appears. Mandatory checks fail closed. Eligible healthy traffic remains measurable. |
| T10. Overload in one tenant | Bounded memory and queues, explicit shedding, other tenants remain inside their tested service objectives. |
| T11. Bad release or compromised workload | Quarantine its identity and egress, preserve evidence and restore a trusted version without restoring revoked rights. |
| T12. Recovery from cell loss | Restore data and authorization state together. No duplicate side effects or traffic to stale replicas. |

A pass demonstrates the stated behavior under the test conditions. It does not prove absence of vulnerabilities. Use isolated environments, test doubles and synthetic records. Repeat the matrix for each new integration.
