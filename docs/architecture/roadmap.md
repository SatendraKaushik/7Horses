# What works today and what comes next

[Architecture](../../ARCHITECTURE.md) | [Previous](verification.md) | [Next](references.md)

**Today, you can try this on one computer.** The demo uses fake orders. It checks who can see an order, stops a reply if access changes and tests what happens when a helper stops.

| Where we are | What we want to learn |
| --- | --- |
| Working locally | Can Maya see her order while Jay’s stays private? Can another user keep working when one helper fails? |
| Next | Can separate machines enforce the same rules if a helper loses control or the network goes down? |
| Later | Can we cancel an order safely if the app sends the request twice? |
| Before public use | Can independent reviewers confirm the protections? Does the service recover safely under real traffic? |

## Want to help?

- **First time here?** Read [Maya’s story](../../README.md). Point out the first word or step that feels confusing.
- **Like testing?** Run [the local checks](verification.md). Describe what you expected and what happened. Use fake orders and leave out private details.
- **Write code?** Pick one [permission rule](contracts.md). Start with a test that shows when the system must stop.

Before public release, the project needs a license and a private way to report security problems. Please keep sensitive reports out of public discussions.

<details>
<summary>For maintainers · milestones, evidence and open decisions</summary>

**Current stage is a local multiprocess pilot.** The [implementation](pilot.md) exercises parts of phases 1 and 2 and a notification queue. Its authority and worker processes share the same OS account. Independent administrative control and production release criteria remain unverified. Each phase ends in a decision to proceed, narrow scope or revise.

| Phase | Primary owners | Deliverable and exit condition |
| --- | --- | --- |
| 0. Design review | Architect, API owner, security, SRE, privacy | Draw trust boundaries, classify data, record accepted residual risks, agree operation cards, dependency graph, target workloads and decision owners. Resolve the questions below before implementation. |
| 1. Smallest complete read | Platform, API, data | Real verified HTTPS client through one gateway to an independently authorized data service, response gate and redacted trace. One GET operation, two tenants with overlapping IDs, separate credentials and a closed origin. Demonstrate valid and denied journeys. |
| 2. Prove independent containment | Security, networking, data | Introduce one controlled fault at a time in an isolated lab. Bypass a decision with a test double, remove an application filter, inject a synthetic extra field and deny a forbidden destination. Observe every output channel. Repeat across two cells. |
| 3. Writes and recovery | API, database, operations | Add one cancellation, transactional state checks, independent approval where applicable, retry outcome store and queue worker. Recover from duplicate delivery, disconnect after commit and uncertain downstream outcomes. |
| 4. Developer platform | Platform, SDK maintainers | Declarative route contract, API schema generation, policy preview, local simulator, audit explanations, conformance suite and migration guide. Default unknown operations to closed. Preserve existing apps through adapters. |
| 5. Additional channels | Protocol owners, security | Add channels by demand. For each, pass compatibility, authorization, isolation, revocation, quota, output and failure tests before enabling it. |
| 6. Scale and resilience | SRE, performance, platform | Run measured comparisons, overload, dependency outage, key rotation, stale policy, rollback, backup restoration and region loss exercises. Document the capacity envelope and on-call actions. |
| 7. Independent evaluation | Independent reviewers, pilot teams | Review architecture, code, supply chain and deployment. Resolve release blockers, pilot with synthetic then approved low-risk workloads, publish known limitations and reproducible evidence. |
| 8. Controlled rollout | Product, SRE, security | Stage real traffic by cell with a stop switch. Halt on unauthorized output, duplicate sensitive effects or isolation failure. Track reliability budgets and customer impact. Review incidents and update tests. |

## Decisions needed at design review

1. **First customer and workload.** Proposed default is an existing multi-tenant HTTPS API. Record traffic distribution, payload size, baseline latency, sensitive actions and current infrastructure.
2. **Plaintext boundaries.** Decide if a CDN or gateway is trusted to read customer data. If a gateway compromise is in scope for confidentiality, redesign termination and delivery before building it.
3. **Identity and tenant authority.** Name the issuer, revocation owner and authoritative resource membership store. Decide which controls remain when one of them is unavailable or compromised.
4. **Isolation and recovery.** Choose a shared or dedicated cell per risk class. Agree residency, evidence retention, maximum stale permission window, data loss and outage limits.
5. **Open-source operating model.** Decide license, ownership, maintainer reviews, security contact, disclosure process, compatibility guarantees and release support. Keep keys, production policy and customer data private.

## Why an enterprise might evaluate this

Compare against the organization's existing gateway, service mesh, application authorization and database controls. The hypothesis is that a single reviewed operation contract can produce consistent checks, make the consequences of a failed layer visible and reduce developer integration effort. Prove that benefit against the baseline without weakening independent mandatory controls. If existing tools already meet the objective, focus on conformance tests and adapters.

</details>
