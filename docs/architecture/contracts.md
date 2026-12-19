# Reading and cancelling are different jobs

[Architecture](../../ARCHITECTURE.md) | [Previous](release.md) | [Next](protocols.md)

Imagine Maya can track her book. Does that mean she can cancel someone else’s order? **No.** Each action needs its own rules. Developers call this list of rules a *contract*.

The demo supports the status check. The cancellation example shows how a future feature could work.

<details>
<summary>For developers · Operation contracts and failure traces</summary>

## Example operation card

| Decision | Read status | Cancel order |
| --- | --- | --- |
| Public interface | GET /v1/orders/42/status | POST /v1/orders/42/cancellations |
| Authority | Current owner or explicitly delegated viewer | Current owner with cancellation permission, stronger verification for financial consequences |
| Accepted input | Valid order ID, no body | Order ID, expected version, approved reason code, retry key |
| Tenant | Derived from verified membership and selected account | Same verified account, independently checked in transaction |
| Data access | One row and its status | One permitted state transition, no arbitrary updates |
| Response | One allowed status value | Cancellation reference and outcome only |
| Other effects | No business writes or third-party calls | One stored outcome, one logical event, retry-safe downstream handling |
| Failure test | Replace order or tenant and verify no data release | Retry after loss of response and verify one transition |

**Internal context.** The gateway owns connection and stream association. The identity authority supplies verified principal, authentication strength and expiry. The service identity layer supplies the actual caller. The authorization decision records the actor chain, recipient, tenant, action, resource, allowed fields, policy revision, cost, purpose and deadline. Each receiver validates the parts it relies on. Logging identifiers are never permissions.

**Decision rule.** Effective rights are the intersection of user rights, delegating application's rights, workload permissions, operation contract, resource policy and current restrictions. An assistant acting for a person needs both identities. A missing mandatory input denies the action. Cache compiled policies locally. Keep ownership, revocation and transaction state current.

## Two worked failure traces

**A. Read with a faulty gate**

1. Maya at tenant North requests order 42. Tenant South also has order 42. A test double forces the gateway authorization decision to allow.
2. The workload attempts to select South. The data service verifies the original issuer's evidence and computes North independently. It rejects conflicting scope before reading South. An app-controlled database session variable would invalidate this claim.
3. In a separate test the service returns an authorized status but the worker adds an address. The release component rejects the whole result before sending headers or bytes.
4. In a third test a worker tries an unapproved outbound call. Network policy and the destination broker deny it. Inspect response, headers, logs, caches, traces and captured test destinations for synthetic marker data.

**B. Write with a lost response**

1. Authenticate and authorize a cancellation. If funds are involved, bind approval to the exact order, beneficiary, value, currency, action and expiry as applicable. A changed instruction requires a new approval.
2. Inside one transaction, check ownership, state version, prior outcome and approval consumption. Apply the transition and record both the outcome and a pending event. Concurrent attempts cannot both win the same state transition.
3. The connection fails after commit. The same user retries with the same key and contents. Reauthorize access to the outcome. Return the stored outcome without repeating the change. Conflicting contents with that key are rejected.
4. A worker delivers the pending event. Consumers deduplicate by stable event identity. For uncertain third-party effects, reconcile with the provider before repeating. Define retention longer than the maximum agreed retry window. There is no universal exactly-once delivery guarantee.

</details>
