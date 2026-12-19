# Can the app still send the answer?

[Architecture](../../ARCHITECTURE.md) | [Previous](request.md) | [Next](contracts.md)

The server found **SHIPPED**. The answer is ready, but it hasn’t left the server yet.

| What happens next? | What does Maya see? |
| --- | --- |
| The order still belongs to Maya and the helper still has permission. | SHIPPED |
| The order now belongs to someone else. | An error with no order details |
| The helper loses permission before the final check. | An error with no order details |

**The order of events matters.** If permission is withdrawn before the final decision, the server can stop the reply. Once the answer has left, it can’t be taken back.

This is also why a payment needs its own check before money moves. Hiding a receipt won’t undo a payment. Payments are an example for future work.

**Next in the story** · [How does a stopped helper come back?](recovery.md)

<details>
<summary>For developers · design steps 13–18</summary>

| Step | Enforced rule | Failure behavior |
| --- | --- | --- |
| 13. Read or change state | Data service derives tenant and subject from verified evidence. Apply object, row and column checks. Query only required fields. Use parameterized queries, database constraints and least-privileged roles. | Reject a tenant mismatch even if the worker omits a filter. Owners and bypass roles cannot be app roles. Scope and reset pooled connection state. |
| 14. Call dependencies | Use an explicit destination, method, schema, credentials and cost budget per integration. Enforce egress below the worker, including controlled DNS, redirects, metadata endpoints, queues, logs and private links. | Deny unregistered routes. Revalidate redirects and resolved destinations. An approved vendor also needs an allowed data class and purpose. Arbitrary payloads to an allowed host are hazardous. |
| 15. Commit or abort | Recheck permissions and state inside the transaction. Bind retries to actor, tenant, operation, key and request contents. Store the mutation outcome and an outbox event atomically. | Before commit, abort on invalid state. After commit, recover by looking up the outcome. Never blindly repeat a payment or irreversible operation. |
| 16. Construct result | Return a typed result with resource and recipient binding. Sensitive fields stay in the data service. High-risk routes require origin-authenticated results or direct delivery from the data service to the release component. | If the app can invent arbitrary text, it can hide secrets in an allowed string. Prefer enumerations, narrow ranges and trusted formatting. For a mismatch, suppress the entire protected result. |
| 17. Authorize release | Check current recipient, request and stream association, allowed fields, size, content type, tenant, authorization freshness and cache policy. Validate headers, cookies, redirects, error bodies and trailers too. | Buffer small sensitive results until approved. Cancel on revocation, expiry or rule mismatch. For large data, use an authorized export workflow. Bytes already delivered cannot be recalled. |
| 18. Send and finish | Return only on the bound channel. Set appropriate cache and browser security headers. Release quotas, close or reuse transport safely and discard request context. | On disconnect propagate cancellation. Record final state and outcome even when the client never sees the reply. Reset only the affected stream where protocol semantics permit. |

**Analysis happens throughout.** Deterministic checks run before access, before irreversible changes and before release. Aggregate detection uses redacted events asynchronously. A risk signal may reduce authority or require approval. It cannot grant a right, rewrite a production rule or silently remove a mandatory check.

## Which action wins when revocation and release race?

1. **Admission.** Verify the actual subject and workload. Resolve ownership from the authoritative record. Record the operation, allowed destination and current generations. A short-lived, single-use handle represents pending work. Keep it inside the trusted component.
2. **Restriction.** Advance the generation of the affected identity. Remove outstanding handles for that scope and decline fresh work. In production send cancellation to workers, but enforce revocation at every final destination even if the message is lost.
3. **Release.** Consume the handle once, including on failure. Recheck both identities, current permission, recipient, destination, ownership, expiry and permitted output. Construct the final response from approved values. Never forward arbitrary worker bytes.
4. **Ordering.** In the model one lock orders revocation and the in-memory handoff. If revocation wins, the effect is denied. If release wins, later revocation cannot retract it. The lab socket write happens after that handoff. A test showing a blocked body before handoff does not establish wire-level atomicity.
5. **Distributed enforcement.** In production use a durable monotonic generation per scope. Send a newer generation with each restriction and reject older generations at the resource owner. For sensitive writes, serialize the generation check and state transition in one authority or transaction. A cache refresh or cancellation notification alone cannot establish that ordering. If current authority cannot be established, stop the action.
6. **Long operations.** Check again at queue consumption, each external effect and each bounded stream chunk. Workers cannot directly access public networks. Use stable operation IDs and an outcome ledger for retries. A transport failure after handoff requires reconciliation. A single-use local handle provides no cross-process delivery guarantee.

</details>
