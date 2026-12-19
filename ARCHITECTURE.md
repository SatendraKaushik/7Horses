# How Chakravyuha works

[Home](README.md) · [Maya’s story in Hinglish](docs/architecture/overview.md) · [Open the picture](docs/order-flow.svg)

A **request** is a question an app sends. A **response** is the answer it gets back. Maya asks whether her package has shipped.

## Follow one request

```mermaid
flowchart TD
    A["Maya taps Track order"] --> B["The app opens a secure connection"]
    B --> C{"Can Maya read order 42?"}
    C -->|No| X["Stop. Keep the order private."]
    C -->|Yes| D["Look up the order status"]
    D --> E["A helper checks the status code"]
    E --> F{"Do Maya and the helper still have permission?"}
    F -->|No| X
    F -->|Yes| G["Show Maya SHIPPED"]
```

The **helper** is a small program called a worker. It sees a status code. It never needs Maya’s address. The **authority** checks the rules and decides whether to send the answer.

## Read the design

| Your question | Guide |
| --- | --- |
| How does the phone find the right server? | [1. Connect](docs/architecture/connection.md) |
| How does the server know what Maya can do? | [2. Check the request](docs/architecture/request.md) |
| Can the answer still be stopped? | [3. Check the reply](docs/architecture/release.md) |
| What happens when something goes wrong? | [Spot a problem](docs/architecture/containment.md) · [Recover safely](docs/architecture/recovery.md) |

## For developers

[The working pilot](docs/architecture/pilot.md) describes the local example. The other guides also cover ideas for a future service.

| Topic | Read more |
| --- | --- |
| Parts of the system | [Trust boundaries](docs/architecture/trust.md) · [API rules](docs/architecture/contracts.md) · [Ways to connect](docs/architecture/protocols.md) |
| Protection | [Security checks](docs/architecture/hardening.md) · [When a check fails](docs/architecture/failures.md) |
| Evidence | [Tests](docs/architecture/verification.md) · [Speed](docs/architecture/performance.md) |
| Future work | [Running a service](docs/architecture/operations.md) · [Roadmap](docs/architecture/roadmap.md) · [Sources](docs/architecture/references.md) |
