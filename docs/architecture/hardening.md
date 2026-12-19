# How does the demo check permission?

[Architecture](../../ARCHITECTURE.md) | [Implementation](pilot.md) | [Verification](verification.md)

A **signed grant** works like a permission slip for one order. The store checks who signed it, what it allows and when it expires. A copy of a used slip cannot start a new session.

A **session** is the short time the app can keep working under that permission. The server can end access early if it spots a problem.

<details>
<summary>For developers · v0.4 security checks and limits</summary>

## One signed request

A local test issuer creates a fresh Ed25519 key pair for each authority boot. The private key stays with the supervisor. A one-use signed assertion binds the registered actor, worker, both generations, a single order, permitted actions, issuer, audience, issue time, expiry and a request identifier. The authority independently verifies it with PyJWT, a fixed public key, an explicit algorithm, a dedicated token type and a 60-second maximum lifetime. A restarted authority has a new audience and key.

An exchange creates a short-lived session on the private API pipe. An assertion is single-use. An IPC session can serve multiple operations within its scope. The HTTPS example ends the read session after each request. The database still checks ownership. A signed grant to another person's order is insufficient.

| Event | Response |
| --- | --- |
| Invalid signature, issuer, audience, time, binding, operation or generation | Deny. No fallback login by username. |
| Repeat an assertion | Deny while its identifier remains in the replay cache. Expired assertions also fail time validation. |
| Repeated requests for a different order | Each fails. Three distinct out-of-scope order IDs in 30 seconds restrict this actor and cancel associated pending releases. A duplicate ID does not count twice. |
| Session pressure | Cap active sessions at 16 per actor and 64 per cell. Keep at most 256 live assertion IDs per actor. |
| Cross-cell traffic | Separate authority processes, databases, public keys and audiences. Credentials and restrictions stay local to each cell in the test. |

The issuer is a trusted fixture in the same supervisor as the loopback gateway. Credentials are bearer grants and the first holder to present one could use it. A separate identity provider, protected signing keys, sender binding where needed, key rotation and independent administrative approval remain deployment work. The prototype does not claim general detection of unknown attacks.

## Worker failure and recovery

1. Before loading the Wasm fixture on Windows, the worker waits for its parent to install and verify a Job Object. The job limits committed process memory to 256 MiB and active processes to one. Closing the last job handle ends its process. Startup fails if Windows cannot enforce the requested job configuration. Other platforms do not receive this Windows-specific control.
2. The authority monitors process exit handles alongside its command pipes. When it sees an unexpected normal worker exit, it persists the restriction first. If the incident is already severe enough for isolation, it skips replacement. A result mismatch also stops release and restricts the worker.
3. For a newly restricted unexpected exit, attempt one replacement. Verify all three allowed outputs against the reviewed table, check Windows job limits where applicable and confirm no stale work or new traffic eligibility in recovery.
4. The replacement waits for explicit supervisor clearance. A failed probe or another exit during recovery isolates it. New sessions require current generations. The local recovery tests exercise the child process and the same handler used by the monitor.

The checks test behavior on a finite set. They cannot attest the host or prove isolation from another process under the same OS user. A Job Object does not deny sockets or filesystem access. OS network restrictions, distinct service identities and independent key storage remain release blockers.

## Evidence and next review

Run `.\.venv\Scripts\python.exe -m unittest -v test_hardening` from the project root. The two-cell test runs separate local services. Real failover, independent network enforcement, representative false-positive measurement, sustained load, penetration testing by an authorized reviewer and incident exercises are still required before a production readiness score is credible.

The design uses [JWT best current practices](https://www.rfc-editor.org/rfc/rfc8725.html), [Microsoft Job Object limits](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_extended_limit_information) and [nested job rules](https://learn.microsoft.com/en-us/windows/win32/procthread/nested-jobs).

</details>
