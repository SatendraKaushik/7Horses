# How fast is it?

[Architecture](../../ARCHITECTURE.md) | [Previous](operations.md) | [Next](verification.md)

A millisecond (ms) is one thousandth of a second. **p99** means 99 out of 100 measurements were at or below that time, roughly speaking.

In one small test, p99 was about **5 ms**. That measures part of the work inside one computer. A person on a phone would also wait for the network and other steps.

## Local measurements

**v0.4.** A local run with signed sessions completed 180 verified reads with p50 3.312 ms, p95 4.704 ms and p99 5.136 ms. Session creation and signature verification happened before timing. A separate 32-thread exercise rejected 1,024 stale admissions, denied one outstanding ticket and completed all three unrelated reads. The shared pipe serializes calls. This measures local behavior under contention, not distributed throughput.

### v0.3 comparison

[pilot_benchmark.py](../../pilot_benchmark.py) exercised three caller threads, two worker processes and a single serialized API pipe on Windows with Python 3.12.3. Each run checked 180 responses in 20 batches. Each batch included three reads per caller. The pause between batches kept traffic within the pilot limits.

| One run per variant | p50 | p95 | p99 |
| --- | ---: | ---: | ---: |
| Checkpoint arrival counters on every admission | 20.222 ms | 25.074 ms | 28.531 ms |
| Keep arrival counters in memory and wait out the window on restart | 3.110 ms | 4.816 ms | 5.455 ms |

Both runs returned 180 correct results. Times include local IPC, query, guest invocation and final release. They exclude TLS, startup, queuing outside the caller, intentional pauses and deployment overhead. The second run retained durable restrictions and used SQLite EXTRA synchronization. These small runs cannot establish capacity, production tail latency or the incremental cost versus an equivalent unprotected baseline.

## Proposed service objectives

These are proposed experiments for a single region and one small response. Adjust after the workload and business impact review.

| Question | Starting target | Evidence required |
| --- | --- | --- |
| Can we keep access checks fast? | Up to 1 ms additional p99 for a warm local read at 60% of baseline sustainable throughput | Compare identical hardware, TLS, payloads and authorization semantics. Report absolute latency, CPU, memory, errors and confidence across runs. Record cold starts separately. |
| Do we preserve capacity? | At least 90% of baseline completed operations at the same error and latency limits | Sweep offered load through saturation. Report denied, timed-out and shed work separately. Never count fast errors as successful requests. |
| Can a legitimate user finish work? | Trial objective of 99.95% successful eligible requests over 30 days within the route deadline | Count unexpected denials, service errors, timeouts and valid requests shed during overload. Include independent synthetic probes so gateway outages are visible. |
| Can rights be removed promptly? | Demonstrate a 30-second upper bound for ordinary permission revocation including active streams. Critical writes check current approval at commit. | Measure end-to-end propagation, clock skew, partitions, stale caches and dropped events. Refuse protected actions outside the freshness budget. |
| Can we recover? | Exercise a 30-minute service restoration target and a 5-minute data-loss budget for the pilot. Financial commitments need separate stricter durability rules. | Timed restore, data validation, revocation checks and reconciliation under simulated region loss. |
| Can a team adopt it? | One documented read route and its negative tests onboarded in under 30 minutes on an already provisioned test platform | Observe an unfamiliar developer, including time lost on errors. Count manual changes and privileged steps. |

**Benchmark protocol.** Compare the existing service with equivalent security semantics, the instrumented service and each added control separately. Use fixed-rate arrivals to expose queueing. Include fresh and reused connections, HTTP/2 multiplexing, multiple tenants, mixed allowed and denied operations, large inputs, slow clients, cache misses, rotating credentials and slow dependencies. Record p50, p95, p99, p99.9, request completion, bytes, saturation and cost per million successful operations. Publish hardware, versions, traffic mix, repetition count and raw aggregate results. Specify limits per endpoint. No universal fixed request rate is meaningful without this context.

## Earlier experiment with one process

<details>
<summary>Why the small example runs faster</summary>

Windows AMD64, Python 3.12.3, Wasmtime 51.0.0. Ranges across three single-thread runs. Each path had 500 warmups and 10,000 timed calls per run. All paths perform the same in-memory access checks and rendering.

| Response selection | Median per call | 99th percentile |
| --- | ---: | ---: |
| Built-in Python rule | 0.8–1.0 µs | 1.0–1.2 µs |
| Fresh Wasm instance on every call | 50.9–56.0 µs | 78.3–85.1 µs |
| Prepared table | 0.8–1.0 µs | 1.0–1.1 µs |

The prepared table performed about as well as the built-in rule here. These tiny timings include timer noise. They exclude startup, authentication, database and network access, concurrency and model inference. They cannot predict production throughput.

</details>
