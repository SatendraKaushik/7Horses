# Chakravyuha

Chakravyuha is a security demo built around one idea. **Check permission before reading private information, then check again before sharing it.**

[Read in Hinglish](docs/architecture/overview.md) · [See how it works](ARCHITECTURE.md) · [Explore the code](docs/architecture/pilot.md)

## Has Maya’s package shipped?

Maya taps **Track order**. The app finds her order. Just then, the program helping with the lookup stops working. Should the app still send the answer?

![Maya asks about order 42. If either permission check fails, the app keeps the order private. If both pass, Maya sees SHIPPED.](docs/order-flow.svg)

**The second check matters because things can change.** If the program loses permission before the answer leaves, the app stops the reply. Maya may see an error, but the order details stay private.

## Try it in one minute

With Python 3.12 installed, open a terminal in this folder and run the small example. It uses made-up orders and needs no extra packages.

```sh
python chakra.py
```

```text
Selected order: SHIPPED. Tracking is available.
Another customer's order: DENIED
```

Maya can see her own order. Knowing someone else’s order number doesn’t let her read theirs.

## Try the full demo

The larger example stops one helper while another keeps working. It restarts the service and checks that old permissions still fail.

<details>
<summary><strong>Set up and run on Windows</strong> · Python 3.12 and PowerShell</summary>

Open PowerShell in this folder. Create the local Python environment once. If you already have `.venv`, skip the first line.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: --require-hashes -r requirements.txt
.\.venv\Scripts\python.exe pilot.py
```

Look for `Second tenant DELIVERED` and `After restart RESTRICTED`. Here, a *tenant* is a company using the same service.

</details>

<details>
<summary><strong>Run the tests, secure connection demo and speed check</strong></summary>

Run these commands after setup. Only the middle command needs OpenSSL 3 on your PATH or the copy included with Git for Windows.

```powershell
.\.venv\Scripts\python.exe -m unittest
.\.venv\Scripts\python.exe pilot_https.py
.\.venv\Scripts\python.exe pilot_benchmark.py
```

[What the tests check](docs/architecture/verification.md) · [How to read the timings](docs/architecture/performance.md)

</details>

## Where to start

| I want to… | Open |
| --- | --- |
| Follow a request from a phone to a server | [How a connection starts](docs/architecture/connection.md) |
| See what happens when a helper fails | [How recovery works](docs/architecture/recovery.md) |
| Help improve the project | [Roadmap and first contributions](docs/architecture/roadmap.md) |

**Project status** · v0.4 is a local learning project. Keep real customer data out of it. [What it can and cannot protect](docs/architecture/hardening.md)

**License** · No open-source license has been selected yet.
# 7Horses
