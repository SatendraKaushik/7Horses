# How does Maya’s phone find the right server?

[Architecture](../../ARCHITECTURE.md) | [Previous](trust.md) | [Next](request.md)

Maya taps **Track order**. Before her phone sends the order number, it needs to find the store and check that it has reached the right place.

1. **Find the address.** The phone looks up the store’s name in DNS, the internet’s address book.
2. **Check the server.** The phone checks a digital certificate. If the certificate doesn’t match the store, the phone should stop.
3. **Send the question privately.** TLS is the part of HTTPS that protects the conversation while it travels.

The connection tells the phone which server it reached. The server still needs to check whose order Maya wants to see.

**In our demo**, the client and server run on the same computer. The address `127.0.0.1` means “this computer,” so there’s no public DNS lookup. The demo still checks the certificate.

**Next in the story** · [What is Maya allowed to ask?](request.md)

<details>
<summary>For developers · design steps 0–5</summary>

| Step | What actually happens | Control and failure behavior |
| --- | --- | --- |
| 0. Define intent | A user chooses an action. A client resolves a configured service name. | Choose a trusted origin, define the operation and timeout. Client validation helps users. Repeat security checks on the server. Never embed a privileged server secret in an app. |
| 1. Resolve and route | A resolver may answer from cache or query DNS. Traffic crosses networks to the edge. | Protect registrar and DNS administration, use change review, recovery accounts, DNSSEC where supported and certificate issuance monitoring. Use multiple healthy edge locations. DNS alone does not authenticate the peer. |
| 2. Admit packets | The provider, firewall and load balancer receive TCP or UDP traffic. | Expose only required listeners. Restrict origins to authenticated ingress. Apply upstream volumetric protection, connection limits and per-region capacity budgets before expensive work. Test origin isolation. |
| 3. Establish transport | HTTP/1.1 or HTTP/2 normally uses a TCP handshake followed by TLS. HTTP/3 uses QUIC over UDP with TLS integrated. | Bound handshake attempts, incomplete connections, idle time, concurrent streams and work per connection. Validate certificates and hostnames, select allowed protocols with ALPN. Prefer TLS 1.3. Disable early data initially to avoid replay-sensitive processing. |
| 4. Establish trust at each hop | TLS ends where a component can read plaintext. An outer CDN may be this component. | Record termination points. Authenticate and encrypt onward hops, validate service identity and destination. Use an opaque edge with TLS pass-through when the CDN must not see plaintext. Internal re-encryption cannot hide plaintext from a previous terminator. |
| 5. Accept one operation | A new or reused connection carries a request or stream. | Assign an internal request ID, stream association, absolute deadline, byte and compute budgets. Treat public correlation IDs as hints only. Reject unexpected host, protocol or route. Never share one user's decision with another stream. |

A TCP handshake is roughly SYN → SYN-ACK → ACK. The OS and mature libraries handle it. Building new packet parsers, transport protocols or cryptographic algorithms is outside this project. For pooled connections steps 1–4 may be reused. The application repeats permission checks for every operation.

</details>
