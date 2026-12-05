# HydraEvolution OS
### Graph-native recursive AI intelligence research • Experience graphs • Auditable agent memory

![Platform map](docs/visuals/platform.svg)

**Independent portfolio and database workload reference, not an official HydraDB product.** Inspired by [RecursiveAI OS](https://github.com/suhasagg/RecursiveAI-OS) and [FoundryEvolution OS](https://github.com/suhasagg/FoundryEvolutionOS-RecursiveAI). HydraEvolution explores the data infrastructure needed to study cumulative agent intelligence: preserving experience, linking evidence, inspecting failures, comparing fixed policies and measuring graph workload behavior. The core does not autonomously modify agents, train models, or deploy generated code.

## Quick start

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
hydra-evolution --db demo.db seed
hydra-evolution --db demo.db report
hydra-evolution --db demo.db verify
hydra-evolution --db demo.db related --family billing
hydra-evolution --db demo.db graph --family billing
hydra-evolution --db demo.db dashboard --output dashboard.html
hydra-evolution --db demo.db benchmark --rounds 50
```

The seed command imports authored synthetic execution traces, not live LLM outputs. Repeated imports are idempotent. Open dashboard.html locally. To use HydraDB, provision a dedicated test graph using its upstream instructions, install the optional driver and set the credentials through your secret manager:

```bash
pip install -e '.[hydra]'
export HYDRA_URI=bolt://127.0.0.1:7687
export HYDRA_GRAPH=default
# Set HYDRA_TOKEN securely; never commit credentials.
hydra-evolution --db demo.db sync
hydra-evolution --db demo.db graph --family billing --backend hydra
hydra-evolution --db demo.db benchmark --backend hydra --rounds 50
```

Plaintext Bolt is allowed only on localhost. For deployed databases use a trusted TLS URI. A dedicated empty graph scope is essential: this reference derives numeric IDs within its own namespace and never deletes remote graph data. Do not point it at a shared production graph.

## 1. Why HydraDB

Conventional vector memory makes similarity retrieval straightforward, but experience analysis also needs typed relationships, temporal lineage and evidence attribution. HydraDB's Rust query engine, object-store-backed SlateDB storage, snapshot-consistent graph reads and GraphBLAS traversal make this an interesting workload to evaluate. The project uses parameterized OpenCypher through the official Neo4j Python driver and deliberately targets HydraDB's documented subset. See [upstream usage](https://github.com/hydra-db/hydradb/blob/main/USING-HYDRADB.md), [Cypher compatibility](https://github.com/hydra-db/hydradb/blob/main/cypher-compat.md) and [architecture](https://github.com/hydra-db/hydradb/blob/main/architecture.md).

![Experience graph](docs/visuals/experience.svg)

## 2. System context and architectural principles

The source of truth for imported experiment evidence is a transactional SQLite ledger. HydraDB is the intended graph query plane, populated by replayable idempotent projections. A local SQL traversal provides a reproducible offline baseline. The implementation is intentionally a single-operator reference: there is no hidden orchestration service, automated improvement controller, or distributed transaction between the two systems.

| Component | Responsibility |
|---|---|
| Trace importer | Validate immutable authored task, agent, strategy, result and timestamp records |
| Evidence ledger | Deduplicate by event identity, reject conflicting replays, preserve durable outbox state |
| Graph projector | Create typed task-family, attempt, agent and strategy nodes with directed relations |
| HydraDB adapter | Parameterized numeric-ID upserts, idempotent relationships, bounded graph reads |
| Offline adapter | Equivalent bounded family-to-attempt lookup using SQLite |
| Evidence analysis | Aggregate outcomes by strategy and family; report counts, uncertainty, cost proxies |
| Dashboard | Static escaped HTML with observed data and provenance |
| Benchmark harness | Measure actual query latency for selected backend; no precomputed performance claims |

![Data planes](docs/visuals/planes.svg)

## 3. Data model and temporal semantics

Each immutable trace has a caller-supplied identifier, family, agent, strategy, outcome, observed UTC timestamp and token count. A SHA-256 digest of canonical JSON detects conflicting reimports. Graph node IDs are deterministic nonnegative 60-bit hashes of typed names. A collision check in the local node registry rejects conflicts before projection. External graph collisions are prevented operationally by using a dedicated graph. Relationships use explicit direction: Family -HAS_ATTEMPT-> Attempt -USED_STRATEGY-> Strategy and Agent -EXECUTED-> Attempt. Attempt properties preserve evidence identity, observed time, outcome and token count. The current model records observation time, not bitemporal validity.

![Schema](docs/visuals/schema.svg)

## 4. Write path, durability and recovery

1. Parse and validate each trace with bounded field sizes and a timezone-aware timestamp.
2. In one SQLite transaction, insert the canonical trace and its graph nodes and edges; reject duplicate IDs with different content.
3. Mark the trace pending for the graph projection.
4. A manually invoked sync command projects each node using MERGE followed by MATCH/SET, then MERGE each typed edge. Each remote statement is separate.
5. Only after every write succeeds mark the event projected in SQLite. If interrupted, rerun sync. The graph may contain a partial prefix until replay completes.
6. Read back graph evidence and compare with the local ledger before interpreting results.

![Projection sequence](docs/visuals/projection.svg)

HydraDB differs from Neo4j: numeric IDs are identity keys; repeated CREATE relationships may duplicate edges. Avoid unbounded traversal, arbitrary queries, multi-statement requests and unsupported MERGE modifiers. No cross-store atomicity is claimed. Use one sync worker per ledger. A remote reset requires an explicit local resync command; do not reset a production graph.

## 5. Query and experience analysis

Family lookup starts from a deterministic family node ID, traverses HAS_ATTEMPT and returns an explicitly named property projection. Results are capped, deterministically ordered and optionally restricted by observation cutoff. The offline backend uses the same ordering and limit. The report computes per-family and per-strategy success rate, Wilson descriptive interval and mean token count. These are observations, not causal estimates or recommendations to change an agent. There is no automatic selection or feedback loop.

![Retrieval](docs/visuals/retrieval.svg)

### Recursive intelligence research distinction

Task improvement, improvement-process effectiveness and sustained recursive improvement are separate hypotheses. This repository implements evidence collection and measurement infrastructure for studying them, not an autonomous recursive improvement mechanism. Compare fixed, independently authored strategies on matched tasks with independent holdouts, budgets and operator-controlled study design before making any scientific claim.

![Research scope](docs/visuals/research.svg)

### Two-hop cross-agent experience inspection

The related command traverses Family → Attempt → Strategy and counts observed attempts by strategy, with identical local and remote projections. It helps inspect historical strategy usage across agents without changing their behavior. The verify command recomputes local canonical trace digests and graph topology and fails with a nonzero exit code on discrepancies. This detects local integrity errors, not malicious rewriting of an entire unsigned ledger.

## 6. API and interfaces

CLI commands: seed (optional JSON file), sync, resync, graph, related, verify, report, dashboard, benchmark. All evidence is user-supplied or synthetic. Graph results return immutable event IDs and outcome metadata. The dashboard does not call external services or execute model-generated text. No public HTTP endpoint is exposed. A future shared API would require authenticated principals, tenant routing, RBAC, request limits and signed audit records.

## 7. Security and reliability

![Trust boundaries](docs/visuals/security.svg)

Treat trace text as data; never run it as a command or query. Labels and relationship types are fixed in source. Parameters carry only validated values. The driver reads credentials from environment variables and rejects plaintext remote endpoints. Use a dedicated least-privilege graph credential, TLS, encrypted backups, restricted SQLite file permissions and secret rotation. No raw customer prompt is needed by the schema. Single-process CLI authorization relies on operating-system access; no multi-tenant claim is made. Remote writes are recoverable but not atomic across statements. The ledger is not cryptographically signed.

## 8. Benchmark methodology

![Benchmark methodology](docs/visuals/benchmark.svg)

The benchmark measures monotonic elapsed time for actual bounded family reads. It emits backend, rounds, result count, p50 and p95 milliseconds; it does not fabricate graph scale or performance. For meaningful HydraDB evaluation, pin the upstream revision, record object store, disk cache, graph scope, node/edge cardinality, concurrency and cold/warm conditions. Compare equivalent query semantics with Neo4j and SQL; measure ingest throughput separately. Proposed large-scale experiments: 1M/10M/100M edges, concurrent readers, index freshness, interrupted projection recovery and object-store cost. These scale tests are not included or claimed to have run.

## 9. Deployment and operations

Python 3.11+, SQLite WAL, optional Neo4j driver. The Dockerfile runs the CLI as a non-root user; mount a writable data directory and provide secrets at runtime. HydraDB is provisioned separately according to its upstream server and object-store instructions. CI runs offline unit tests; live Bolt tests require configured external infrastructure. A shared service needs durable event ingestion, an outbox lease, distributed quotas, metrics/tracing, backup/restore drills, isolation and independent security review before production deployment.

![Deployment](docs/visuals/deployment.svg)

## 10. Failure modes

| Failure | Handling |
|---|---|
| Duplicate event | Identical content is a no-op |
| Conflicting event ID | Reject import, retain original |
| Local numeric hash collision | Reject transaction |
| Interrupted graph sync | Keep outbox pending, replay idempotently |
| Remote query failure | Fail visibly; never substitute local results silently |
| Stale remote graph | Compare evidence IDs after sync; resync after remote reset |
| Malformed or oversized trace | Reject at input boundary |
| Empty dataset | Return empty report; no fabricated success rate |

## 11. Roadmap and implementation boundaries

| Capability | Status |
|---|---|
| Immutable experience ingestion, graph projection, offline queries | Implemented reference |
| HydraDB Bolt adapter and bounded query | Implemented; live compatibility requires verification |
| Temporal cutoff, evidence metrics, dashboard, microbenchmark | Implemented reference |
| GraphRAG semantic retrieval, causal inference, community detection | Proposed research |
| Kafka ingestion, graph-native MCP, live LLM evaluation | Proposed integration |
| Multi-tenant cloud deployment, 100M-edge benchmark | Proposed; not validated |
| Autonomous self-modification or recursive self-improvement | Not implemented |

## 12. Architecture gallery

The diagrams in docs/visuals are original SVGs describing this repository's design, not official HydraDB diagrams. All dashboard metrics come from imported data; synthetic fixtures must be identified as such.

## 13. Repository layout

- hydraevolution/core.py — trace contract, ledger, projection and reports
- hydraevolution/hydra.py — HydraDB Bolt integration
- hydraevolution/cli.py — operator commands and benchmark
- hydraevolution/dashboard.py — static report
- tests/ — regression tests
- docs/ — architecture visuals and operational design
- .github/workflows/ci.yml — offline test workflow

**Engineering status:** production-oriented research reference, not a certified production service. Live HydraDB connectivity, load tests and security review remain necessary.
