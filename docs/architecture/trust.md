# Who can see what?

[Architecture](../../ARCHITECTURE.md) | [Previous](overview.md) | [Next](connection.md)

Maya’s app asks a question. The **authority** checks permission. The **worker** is a small helper that checks a status code. Each part has its own job.

In the local example, the worker gets a number that means “shipped.” It doesn’t need Maya’s address. The plan below shows how a larger service could separate these jobs further.

<details>
<summary>For developers · System map and trust boundaries</summary>

### Proposed design for a larger service

```text
Customer device, partner service, worker or AI agent
              |
         DNS and routing
              |
  [A] Public edge and connection limits           Internet boundary
              |  protected origin path
  [B] TLS endpoint and protocol gateway          Connection -> operation
              |
  [C] Session verifier and authorization         User + workload + intent
              |  narrowly scoped decision
              v
  [D] Application worker in a tenant cell        Bounded business work
        |                         |
        v                         v
  [E] Data service          [F] Outbound broker -> approved destinations
      + storage rules           + queue and event policies
        |                         |
        +------- typed result ----+
                     |
  [G] Response enforcement at the trusted edge   Recipient + fields + size
                     |
       Original authorized stream or channel

  Separate administrative path -> reviewed versioned policy -> local checks
  Separate evidence path       <- redacted decisions and deployment events
```

A **cell** is a bounded deployment serving a defined set of tenants with its own workload identities, quotas and data permissions. Start with one test cell, then require a second in integration tests to prove isolation. Higher-risk tenants may require dedicated compute, accounts and encryption keys. A cell limits damage only if its credentials cannot access other cells.

These letters denote responsibilities, not seven mandatory network hops. Use existing gateways, local checks and storage controls wherever possible. Two functions in the same process share one compromise boundary. Count them once.

| Boundary | Authority it needs | Authority it must lack |
| --- | --- | --- |
| Edge | Route to approved origins, cap traffic, bind the reply stream | Direct database access, permission to mint user identities |
| Identity service | Verify a principal, issue bounded identity evidence | Customer database access or permission to approve its own policy changes |
| Policy administrator | Propose and review versioned rules | Direct production queries, independent access to release signing keys |
| Application | Invoke named operations for the current actor | Broad database credentials, arbitrary internet access, ability to change the gateway |
| Data service | Verify actor and operation, enforce current ownership and field permissions | Public listener, ability to issue user identities or relax network policy |
| Output gate | Validate the intended recipient and typed response | Arbitrary backend selection, data-store administration |
| Audit system | Append and retain minimized security evidence | Business permissions and raw request secrets |

**Trust assumptions.** Start with hostile client inputs, a stolen session, an erroneous allow decision, a compromised application worker, a malicious plugin, an unreliable dependency and a compromised deployment credential as separate scenarios. Distinguish a misconfiguration from full process takeover. A host administrator, signing root, identity provider or TLS terminator can defeat controls that rely on it. Collusion across authorities, physical attacks, unknown runtime bugs and provider-wide compromise require separate analysis. No universal one-layer survival guarantee is justified.

</details>
