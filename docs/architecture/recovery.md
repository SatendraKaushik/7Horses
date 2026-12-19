# How does a stopped helper come back?

[Architecture](../../ARCHITECTURE.md) | [Previous](containment.md) | [Next](operations.md)

If a worker stops unexpectedly, the system can start a replacement. The new helper must earn permission before it can answer a customer.

```mermaid
flowchart TD
    A["A helper stops"] --> B["Block its old permissions"]
    B --> C["Try a replacement"]
    C --> D{"Does it pass both checks?"}
    D -->|No| E["Keep it isolated"]
    D -->|Yes| F["Wait for approval"]
    F -->|Approved| G["Allow new work"]
```

1. **Check the answers.** Can it handle each of the three possible order statuses?
2. **Check access.** Is the old work gone? Is the helper still blocked from customer requests during the test?

Passing one check twice doesn’t count. Even after approval, the old permissions stay invalid. In this demo, a test program supplies the approval.

<details>
<summary>For developers · Isolation, recovery and safe adaptation</summary>

The in-memory model below is the v0.2 baseline. The [current pilot](pilot.md) uses SQLite checkpoints and real worker process replacement. See [worker checks](hardening.md) for updated probe behavior and the limits of lab approval.

## Containment modes

| Mode | Example trigger | Response | Exit rule |
| --- | --- | --- | --- |
| Normal | Valid identity, operation and budget | Minimum authorized action | Continue per-request checks |
| Restricted | Abnormal volume or uncertain session context | Lower budgets, block bulk reads, request stronger authentication | Fresh verification plus stable conditions |
| Isolated | Confirmed workload compromise or destination policy violation requiring isolation | Revoke workload access, deny egress, drain affected tasks and prevent new assignments using independent controls | Replace from a verified release and rotate affected secrets |
| Recovery | Clean replacement available | Reconcile outcomes, compare integrity evidence and restore a small traffic fraction | Health, security and audit criteria met with independent approval |

Apply hard denials immediately. Risk scoring cannot change a denial to an allow. Cap automatic escalation by scope, require corroboration for broad actions and use a minimum recovery interval to prevent rapid switching. Preserving evidence never requires keeping a hostile connection alive.

## Modes and authority

| Current state | Trusted event | State after event | Consequence |
| --- | --- | --- | --- |
| Normal | Single unconfirmed anomaly | Restricted | Stop protected operations for this scope. Permit a separate reauthentication path. |
| Normal or restricted | Reviewed recurrence or corroborated anomaly | Isolated | Fence previous generations and revoke new admissions. Suppress pending effects and alert operators. |
| Restricted or isolated | Replacement verified and credentials rotated | Recovery | Run synthetic checks only. Keep user traffic closed. |
| Recovery | Either check fails or a new anomaly arrives | Isolated | Discard probe results and all older permissions. Require fresh replacement evidence. |
| Recovery | Integrity and access probes pass for this generation with independent clearance | Normal | Issue fresh credentials. Never revive pending work. |

The stricter lab policy blocks protected reads even in restricted mode. Production variants may permit an explicitly reviewed, low-risk subset. A new reader, operation, signal or output type has no implied rights. A threat classifier, including an AI model, cannot authorize release or approve its own recovery.

## Failure handling and adaptation over time

- **Bound the defence itself.** Each pilot cell has fixed identities, four recent admission timestamps per session, a finite set of signal classes, eight pending operations per session and 128 per cell. Handles expire after at most five seconds. The model scans a bounded local table. For scale, partition by cell and index pending work by scope and expiry. Track queue occupancy, cancellations, decision latency and unrelated customer success under load.
- **Resist fabricated alarms.** Never accept a public header claiming compromise, recovery or a new policy. Use sensor identity, event ID, generation, observation time, source class and reason. Deduplicate by source and event ID. Expire old evidence. Use a fixed escalation ceiling, independent approval for wider isolation and a kill switch for a defective detector that cannot disable mandatory authorization.
- **Restart safely.** This lab loses all state on process exit. A deployment must restore the latest restrictions, rule versions and revoked generations before accepting traffic. Protect the journal separately from the worker, check durable high-water marks, reject stale snapshots and test partition and restart scenarios. An expired memory rule removes only the faster response to a repeat. It never clears a current restriction.
- **Change the formation safely.** A controller may drain a suspect worker pool and shift new, authorized work to a verified pool with separate short-lived credentials and spare capacity. Never forward a suspect session to a weaker path. Do not add arbitrary hops, rotate destinations randomly or generate executable policy during an incident. Demonstrate that the old pool lost data and outbound authority before reuse.
- **Evolve without weakening clients.** Version operation schemas, evidence formats and enforcement capabilities separately. A route advertises required checks at deployment. Reject activation if any mandatory enforcement point cannot support them. Compare new rules in shadow mode using redacted events, stage by cell, preserve separate emergency restrictions and test mixed-version rollback.
- **Do not depend on one model or vendor.** Maintain a deterministic minimum policy. A future classifier may suggest a narrower scope or request human review. Measure its incremental benefit against the deterministic baseline under drift and simulated false alarms. Keep cryptographic protocols, identity providers, storage and gateways behind versioned interfaces with inventory and rehearsed migrations.

</details>
