# How can an app send a message?

[Architecture](../../ARCHITECTURE.md) | [Previous](contracts.md) | [Next](failures.md)

A tracking app can ask once, keep listening for updates or leave a job in a queue for later. A **queue** is a waiting list of jobs. Each way of sending a message needs its own checks.

The pilot demonstrates a secure web request and a local queue. The table below is a design checklist for more ways to connect.

<details>
<summary>For developers · Protocols and channels</summary>

| Channel | Extra requirements |
| --- | --- |
| Browser UI and cookies | Authorization Code with PKCE through established identity software where applicable. Secure, HttpOnly, appropriately scoped SameSite cookies, CSRF defenses on changes, strict origin handling, output encoding and CSP. CORS is a browser control and conveys no business permission. |
| Mobile, CLI and partner APIs | Registered clients, least-scope tokens, bounded sessions and secure platform credential storage. Consider sender-constrained tokens for high risk. Use workload credentials for machine actors. Never assume a distributed client can keep a shared secret. |
| REST over HTTP/1.1, HTTP/2 and HTTP/3 | GET and HEAD require equivalent access checks. HEAD has no response body. OPTIONS describes allowed transport behavior only. POST handles explicit actions. PUT replaces, PATCH restricts changed fields and DELETE checks lifecycle rules. Use preconditions against lost updates. Disable TRACE, CONNECT and method overrides unless an isolated feature requires them. |
| GraphQL | Authorize operation, resolver, object and selected fields. Bound aliases, nesting, batching and total cost. Enforce subscription rights over time. Protect schema and errors. |
| gRPC and streaming RPC | Authenticate channel and RPC, validate method and metadata, cap decompressed messages and concurrent streams, propagate deadlines and sanitize trailers. Recheck authorization during long streams. |
| WebSocket, SSE and live feeds | Validate browser origin where applicable, authenticate handshake, authorize each subscription and action, bound queues and message rates, enforce expiry and revoke active subscriptions. Recheck replay cursors. |
| Webhooks and callbacks | Verify the sender and signed message components using the provider's supported method before business processing. Check freshness and event identity. Store accepted events durably, deduplicate retries, constrain callback destinations. |
| Queues, scheduled jobs and batch | Authorize producers and consumers separately, preserve tenant and purpose, recheck authority at execution, set maximum age, retries, dead-letter permissions and per-item checks. Jobs use a named limited identity. |
| Upload, download, cache and CDN | Quarantine uploads pending validation. Cap expansion and storage, use isolated scanners, authorize every download including ranges. Scope temporary URLs to object and time. Default to private no-store for sensitive replies. Keep tenant data out of shared cache keys and error caches unless explicitly designed for isolation. |
| AI tools and extensions | Treat prompts, retrieved text and tool output as untrusted. Expose typed actions, constrain recipients, cap cumulative reads and cost, require independent confirmation before high-impact actions. No generic shell, network or broad database handle. |
| Administration and recovery | Dedicated management origin, separate identities, phishing-resistant MFA, time-limited elevation, dual approval for critical changes and tested emergency revocation. Never expose admin operations via the public routing wildcard. |

</details>
