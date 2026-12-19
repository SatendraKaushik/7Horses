# What does it take to run this for real?

[Architecture](../../ARCHITECTURE.md) | [Previous](recovery.md) | [Next](performance.md)

Imagine the store needs to update a rule while people are tracking packages. Who can change the rule? How do we undo a mistake? How can we investigate without copying home addresses into the logs?

These are plans for a future live service. The local demo uses made-up data.

<details>
<summary>For developers · Deployment and operations</summary>

## Three paths with different permissions

| Path | Responsibilities | Critical safeguards |
| --- | --- | --- |
| Customer traffic | Verify identity, enforce the operation, read or change data, release the result | Bounded local work, isolated pools, no remote AI decision on every request |
| Administration and distribution | Inventory routes, manage trust roots, publish versioned policy, rotate credentials and control deployments | Separate accounts, reviewed changes, signed artifacts, staged rollout, expiry checks, emergency revocation and independent recovery |
| Evidence and response | Record decisions, detect abnormal patterns, alert operators, support incident response | One-way minimized events, restricted reads, tamper-evident retention, no direct privilege to change access rules |

**Deployment model.** Begin with one provider-neutral reference deployment. For external services prefer an existing maintained reverse proxy and established TLS libraries. Use workload identities such as SPIFFE where practical. Compare an embedded policy engine against existing platform controls before adopting it. A data-service adapter can demonstrate PostgreSQL row-level security with a restricted role and verified session binding. Language choice follows the measurements. An SDK or sidecar alone cannot force a hostile process to route through it.

**Policy lifecycle.** A change receives an owner, expected permission difference, tests, compatibility range, revision, activation time and expiry. Validate against synthetic requests and previously approved invariants. Observe the new decision in shadow mode without weakening the existing rule. Release to one internal cell, then a small cohort, then broader traffic. Keep a known-good version ready. Emergency rollback requires a newly approved release and must preserve current revocations. Separate the ability to deploy a service from the ability to grant it new rights.

**Secrets and supply chain.** Keep secrets in a managed vault, issue short-lived identities, restrict access to signing keys, rotate with overlap and rehearse trust-root replacement. Isolate builds from production. Pin and review dependencies, record an SBOM and provenance, verify release identity at deployment and define vulnerability reporting, patch response and supported versions. Reject unverified builds.

**Privacy and evidence.** Label fields public, internal, confidential or restricted. Define collection purpose, region, permitted recipients, retention, deletion, backup behavior and access review per class. Log a pseudonymous actor and tenant reference, route template, action, policy revision, decision reason code, timings, counts and final state. Never log bearer tokens, raw payloads, sensitive URLs or secrets. Ensure errors, traces, metrics labels, crash dumps, analytics and support tools obey the same rules. Do not propagate untrusted trace baggage into authorization decisions.

**Availability and disaster recovery.** Maintain spare capacity, health checks, bulkheads between cells and separately tested backups. Decide which region owns each write. Avoid simultaneous primary ownership during a partition. Fail over only to a region with current identity, permissions, revocation data, capacity and required residency. If safe ownership cannot be established, pause the affected writes. Restore into an isolated environment, verify backups and permissions, reconcile pending operations and measure recovery time and data loss before reconnecting.

</details>
