# Where did the ideas come from?

[Architecture](../../ARCHITECTURE.md) | [Previous](roadmap.md)

The examples below explain how different parts of the design work. Start with the OWASP guides for API safety or the Google SRE guides for what happens when a service gets too busy.

These sources inform the design. The proposed product, numerical targets and release gates are project decisions.

- [NIST SP 800-160 Vol. 2 Rev. 1](https://csrc.nist.gov/pubs/sp/800/160/v2/r1/final) and [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) inform resilience and incident recovery. [OWASP API4](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/) motivates explicit resource ceilings. The lab thresholds and decision rules are project choices.

- [Google BeyondProd](https://docs.cloud.google.com/docs/security/beyondprod) and [NIST SP 800-207A](https://csrc.nist.gov/pubs/sp/800/207/a/final) inform the separation of end-user identity, workload identity and policy enforcement.
- [TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html), [TLS deployment guidance](https://www.rfc-editor.org/rfc/rfc9325.html), [HTTP semantics](https://www.rfc-editor.org/rfc/rfc9110.html), [HTTP/1.1 framing](https://www.rfc-editor.org/rfc/rfc9112.html) and [HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html) define transport, request and retry behavior.
- [OAuth security best practice](https://www.rfc-editor.org/rfc/rfc9700.html), [DPoP](https://www.rfc-editor.org/rfc/rfc9449.html) and [SPIFFE](https://spiffe.io/docs/latest/spiffe-about/overview/) inform user and service authentication. Sender constraints alone do not prove the user approved transaction details.
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/), [REST controls](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html), [authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) and [transaction authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) inform operation and data controls.
- [OWASP WebSocket security](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html), [outbound request protection](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) and [excessive AI agency](https://genai.owasp.org/llm2026/llm032026-excessive-agency/) cover specialized paths.
- [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) documents enforceable storage policies and exceptions for privileged roles.
- [Google SRE on overload](https://sre.google/sre-book/handling-overload/) and [service objectives](https://sre.google/workbook/implementing-slos/) inform capacity planning and service measurement.
- [OpenTelemetry sensitive data guidance](https://opentelemetry.io/docs/security/handling-sensitive-data/) and [NIST Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final) inform evidence handling and release practices.
