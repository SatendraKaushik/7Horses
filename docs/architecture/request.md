# What can Maya ask for?

[Architecture](../../ARCHITECTURE.md) | [Previous](connection.md) | [Next](release.md)

An **API** is a set of requests an app can make. Think of a menu. The app has to choose an action the server offers.

Maya’s app asks for `GET /v1/orders/42/status`.

| Part | Meaning |
| --- | --- |
| `GET` | Read something. |
| `v1` | Use the first version of this API. |
| `orders/42` | Find order number 42. |
| `status` | Ask how far the order has progressed. |

The server checks a signed permission slip. It names the user, the order, the helper program and the allowed action. It also has an expiry time. **Knowing the order number alone is never enough.**

The demo can read the status. Cancelling an order would need its own permission and is still a design example.

**Next in the story** · [What if permission changes?](release.md)

<details>
<summary>For developers · design steps 6–12</summary>

| Step | Enforced rule | If a previous check failed |
| --- | --- | --- |
| 6. Parse once at ingress | Use maintained parsers. Enforce limits on request line, headers, body, time, nesting, decompressed size and field count. Reject conflicting framing, ambiguous routing, repeated security headers and unsupported encodings. | Send a new, typed internal request with a canonical route. Downstream services reject nonconforming input and unintended methods. Test consistency across protocol translation. |
| 7. Match the operation | Inventory every method, path, version, media type, schema, owner and risk class. Match exact operations. Unknown combinations are closed. Remove external identity and forwarding assertions unless supplied by a trusted proxy. | The destination service checks its own operation list and caller identity. No fallback to an administrative route. |
| 8. Authenticate | Validate issuer, intended audience, lifetime, key and accepted algorithms through established libraries. Resolve session state and revocation. Authenticate the calling service independently. | The data service verifies integrity-protected identity evidence from the trusted issuer. It never trusts a tenant string sent by the app. A missing or invalid credential stops work. |
| 9. Authorize intent | Evaluate principal, delegated actor, tenant membership, resource, action, field set, business state and risk. Deny by default. Require strong reauthentication or independent approval for sensitive operations. | The data authority checks current relationships and mandatory restrictions with its own permissions. A gateway allow is insufficient. |
| 10. Validate payload and cost | Check types, lengths, allowed fields, business constraints, pagination and query cost. Bound uploads before buffering. Rate-limit by tenant, user, operation and workload in addition to source. | Enforce per-cell concurrency, pool limits and downstream timeouts. Do not allow a cheap request to cause unlimited fan-out. |
| 11. Delegate narrowly | Pass only the actor evidence and authority needed by the next service. Bind it to the destination, operation and deadline. Restrict onward delegation. | Each receiver verifies audience, caller, user context and scope. A delegated permission cannot grant more than the original intent. Broad bearer credentials never enter the plugin. |
| 12. Execute business logic | Use isolated worker identities, restricted filesystem, CPU, memory and time budgets. Separate high-risk extensions and sensitive workloads into different OS or VM boundaries. | Restrict file, network and data permissions outside the worker. A compromised worker must not be able to disable these controls. |

</details>
