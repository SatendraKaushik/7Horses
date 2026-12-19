# How do we stop one problem from spreading?

[Architecture](../../ARCHITECTURE.md) | [Previous](failures.md) | [Next](recovery.md)

Imagine two helpers are checking orders. One starts giving the wrong answers. Chakravyuha can pause that helper and stop its unfinished replies. The second helper can still do its own job.

This is called **containment**. The goal is to keep a problem as small as possible.

```mermaid
flowchart TD
    P["A helper gives a wrong result"] --> R["Restrict that helper"]
    R --> B["Stop pending replies"]
    R --> Q["Stop pending notifications"]
    R --> C["Check the helper before reuse"]
```

[What happens next?](recovery.md)

<details>
<summary>For developers · Adaptive containment</summary>

**Design rule.** Permission to start work is separate from permission to release its effects. Bind every proposed effect to one authenticated actor, workload, operation, resource, recipient and short deadline. When risk increases, remove the affected authority at the components that can actually send, publish or commit. Never rely on a worker voluntarily stopping.

In the Chakravyuha analogy, closing a gap means invalidating follow-up work already issued through that gap. Cutting off support means stopping delegation, associated jobs and outbound access. Restoring the formation means replacing an unhealthy identity or workload without reviving any old authority. These are engineering interpretations.



## Five controls with observable outcomes

| Capability | Decision and bounded action | Evidence available now | Production gate still open |
| --- | --- | --- | --- |
| Detect unfamiliar behavior | Check allowed operations and typed results first. Measure request bursts per session. Detect unexpected fields even if the request looked normal. | The fourth admission attempt within one second in the fixture restricts that session. An invalid worker result is discarded and restricts its worker. | Replay representative normal traffic with consent. Measure missed cases, false restrictions per 10,000 legitimate actions and detection delay by route. A low-rate attacker using valid permissions can still be missed. |
| Adaptive escalation | One anomaly restricts only its scope. Two distinct, current signal classes in 30 seconds isolate it. One signal cannot shut down a tenant or the fleet. | Repeated evidence from one class never counts twice. New events for stale generations are rejected. | Establish independent sensor identities and authenticated freshness. Test sensor loss, duplicates, delayed events and disagreement. Two labels from one compromised reporter are one source. |
| Immune memory | Only review evidence tied to a current isolated scope. Two distinct reviewers may promote a recent observed class into a temporary local rule. A matching recurrence goes straight to isolation. | The fixture stores an expiring decision per scope and signal for 300 seconds. Withdrawal cannot restore access. No prompt, payload, token or generated code enters memory. | Verify reviewer independence and signed rule provenance, record a reason and expiry, test a shadow cohort, protect the store against replay, and rehearse rollback. No automatic global promotion. |
| Controlled self-healing | Invalidate leases, replace the affected identity or worker, rotate credentials, verify integrity and access independently and obtain approval before serving traffic. | A failed check returns the scope to isolation. Duplicate integrity checks cannot satisfy the access check. Old credentials and pending work remain invalid after recovery. | Independent infrastructure must actually replace the worker, revoke old secrets, check the release, test restricted access and reconcile side effects. The model takes these as trusted inputs. |
| Threat-specific isolation | A session anomaly affects its pending work across workers. A worker violation affects all pending work tied to that worker. Escalation beyond one scope needs explicit incident review. | A second tenant still completes a read during session isolation. A healthy worker can serve a valid request after another worker is isolated. | Verify independent storage and network restrictions even with a compromised worker, including DNS, telemetry, webhooks and cached outputs. |

The thresholds above are deliberately small test fixtures. Do not copy them to production. The lab associates each named user with one session scope. Real deployments must distinguish a stable account, login session, device, agent delegation, service and worker instance. Bind each operation to the relevant identities and choose the narrowest affected scope.

</details>
