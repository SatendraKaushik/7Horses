# What if a check goes wrong?

[Architecture](../../ARCHITECTURE.md) | [Previous](protocols.md) | [Next](containment.md)

Suppose the app lets Jay ask for Maya’s order by mistake. The part that reads the orders should still check the owner and refuse. That only helps if the second check can make its own decision.

The table describes what we want each backup check to catch and what might still go wrong.

<details>
<summary>For developers · Independent safeguards and failure modes</summary>

## An independent fallback must already exist

Do not generate new executable defenses during an incident. Prepare and review stronger restrictions in advance. A suspected breach switches the affected operation, identity or cell into a narrower state. An attacker must not be able to trigger unbounded work or a global shutdown through one request.

| Fault introduced in a controlled test | Independent limit that should remain | Residual risk |
| --- | --- | --- |
| Edge screening misses an abusive client | Service concurrency ceilings, query limits, tenant quotas and separate pools | Upstream bandwidth may still saturate |
| Gateway mistakenly allows a forbidden action | Receiver's operation checks and data authority's ownership and field constraints | Shared policy mistakes can defeat both if they blindly follow one decision |
| Session credential is stolen | Short lifetime, sender constraints where supported, revocation, separate confirmation bound to a high-risk action | Ordinary permitted reads may be possible before revocation |
| Application worker is fully controlled | Separate data identity verification, no general SQL role, external network restriction, independent result validation | Worker can abuse legitimate calls, see accessible plaintext and cause disruption within its scope |
| Storage filter is incorrect | Independent data service ownership query, narrow storage grants and release check with trusted provenance | Application compromise plus storage failure requires a separate multi-fault analysis |
| Release gateway is compromised | Data minimization, cell isolation, limited recipients upstream and separation of high-value services | A compromised plaintext endpoint can leak what it sees. Move termination or use a separately evaluated end-to-end delivery design if this is unacceptable |
| Policy distributor is compromised or offline | Verify approved versions locally, reject rollback, enforce non-overridable local ceilings, expire old decisions | A shared signing root compromise needs independent recovery and reissuance |
| Audit or model service fails | Core authorization stays deterministic. Reserve durable audit capacity for critical actions | Loss of supporting evidence requires explicit stop rules for privileged operations |
| Entire node or cell is compromised | Separate cell identities, storage grants, admin roles and network boundaries | The affected cell may need full isolation, credential replacement and restoration |

**Independence review.** For every critical harm identify the preventive check, second check, their credentials, code owners, hosts, policy sources, administrators and shared dependencies. A pair sharing a root capable of overriding both cannot be counted as independent against that root. Show this as a dependency graph before promising protection against any single failure.

## Error and outage contract

- Invalid framing is rejected early. Malformed requests may receive 400, excess size 413 and unsupported media 415. Use 401 for missing authentication with the appropriate challenge, 403 for denied operations or consistent 404 when concealing resource existence. Method failures use 405 with the permitted methods when appropriate.
- Use bounded 429 or 503 responses for quota and capacity failures. Retry only eligible operations with backoff, jitter and a single retry budget across services. Do not retry invalid authentication or a denied action automatically.
- Unknown identity keys, expired sessions, missing mandatory checks, inconsistent policy versions or unverifiable ownership result in no protected work. When a policy service fails, use only a still-valid, locally verified version within its approved freshness window. High-risk writes require current revocation and approval state.
- Noncritical telemetry may drop with counters and alerts. Privileged changes require a durable audit record before their effects take place. If the evidence store cannot accept the record, pause those changes.
- Bound work with deadlines, loss of client interest, idle limits and cancellation. Keep no external error details about stack traces, internal hosts, rules, token contents or query text.

</details>
