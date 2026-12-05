# HydraEvolution OS
### Graph-native recursive AI intelligence research • Experience graphs • Auditable agent memory

![Platform map](docs/visuals/platform.svg)

**Independent portfolio and database workload reference, not an official HydraDB product.** Inspired by [RecursiveAI OS](https://github.com/suhasagg/RecursiveAI-OS) and [FoundryEvolution OS](https://github.com/suhasagg/FoundryEvolutionOS-RecursiveAI). HydraEvolution explores the data infrastructure needed to study cumulative agent intelligence: preserving experience, linking evidence, inspecting failures, comparing fixed policies and measuring graph workload behavior. The core does not autonomously modify agents, train models, or deploy generated code.

## Animated experience graph

![Animated graph traversal of task families, execution attempts, agents and strategies](docs/visuals/animated-experience-network.svg)

The animated paths illustrate the three actual edge types in the experience graph: HAS_ATTEMPT, USED_STRATEGY and EXECUTED. Colors distinguish task families (blue), attempts (teal), strategies (purple) and agents (gold). This is an explanatory animation, not a live graph visualization, agent learning curve or measured workload. All diagrams are self-contained SVG files with static labels and edges that remain readable when animation is unsupported.

[Open animated architecture atlas](#25-animated-architecture-atlas)

## Architecture navigation

- [Original platform architecture](#2-system-context-and-architectural-principles)
- [Experience graph and recovery](#3-data-model-and-temporal-semantics)
- [v0.2 capability matrix](#14-v02-extension-architecture-and-capability-matrix)
- [Semantic GraphRAG](#15-semantic-graphrag-architecture)
- [Live model gateway](#16-live-model-gateway-and-evidence-grounding)
- [Ontology and consistency](#17-experience-graph-ontology-provenance-and-consistency)
- [Claims and contradictions](#18-causal-hypothesis-graph-and-knowledge-contradictions)
- [MCP](#19-graph-native-mcp-architecture)
- [Distributed execution](#20-distributed-analysis-execution)
- [Research and change review](#21-controlled-research-and-source-change-review)
- [Scale and live validation](#22-scalability-and-live-database-validation)
- [Module contracts](#23-expanded-module-contracts-and-design-decisions)
- [Validation and gallery](#24-validation-operational-limitations-and-architecture-gallery)
- [Animated architecture atlas](#25-animated-architecture-atlas)
- [Detailed storage, recovery and benchmark visuals](#26-storage-recovery-and-benchmark-visuals)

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

## 11. Original v0.1 scope and implementation boundaries

| Capability | Status |
|---|---|
| Immutable experience ingestion, graph projection, offline queries | Implemented reference |
| HydraDB Bolt adapter and bounded query | Implemented; live compatibility requires verification |
| Temporal cutoff, evidence metrics, dashboard, microbenchmark | Implemented reference |
| Semantic GraphRAG, claim conflict detection and authored hypothesis DAG | v0.2 extension; causal inference and community detection not implemented |
| MCP stdio and live LLM synthesis | v0.2 adapters; Kafka and live LLM evaluation not implemented |
| Redis workers and 100M-edge generator | v0.2 tooling; multi-tenancy and large-scale execution not validated |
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


## 14. v0.2 extension architecture and capability matrix

HydraEvolution v0.2 expands the experience-graph workload into read-only graph-augmented retrieval, semantic ranking, live evidence synthesis, typed claim inspection, MCP interoperability and distributed graph analysis. It is an independent portfolio project, not endorsed by HydraDB.

| Capability | Implementation | Validation / boundary |
|---|---|---|
| Semantic GraphRAG | Bounded neighborhood plus optional live embedding similarity | Requires provider credentials; lexical offline fallback is not semantic |
| Live LLM | OpenAI-compatible request shapes on fixed OpenAI HTTPS origin | No tools, no agent modification, provider results unverified |
| Graph-native MCP | Three read-only stdio tools | Optional MCP 1.x SDK; live client test pending |
| Causal graph | Externally authored directed hypotheses and DAG validation | No causal discovery or effect estimation |
| Contradiction detection | Same subject/predicate/context, overlapping time, different value | Potential conflicts; no logical entailment |
| Distributed multi-agent support | Redis Streams read-only analysis job workers | Multi-host deployment and crash tests pending |
| Research comparisons | Paired external outcomes and token accounting | Measurement only; no autonomous recursive improvement |
| Source change evidence | Read-only hash of operator-selected patch artifact | No generation, execution or autonomous source editing |
| 100M-edge workload | Batched synthetic generator with explicit large-run opt-in | Not executed at target size |
| Live HydraDB parity | Explicit fixture write, local/remote result comparisons | Requires dedicated HydraDB deployment; not run |

## 15. Semantic GraphRAG architecture

![Semantic GraphRAG](docs/visuals/semantic-graphrag.svg)

The retrieval module uses graph structure before ranking. It selects a named family and reads at most 100 attempts from the graph, ordered by timestamp and event ID; each record supplies a bounded text representation of its family, agent, strategy, source, outcome and event ID. It also reads up to 20 related strategy groups when no temporal cutoff is specified. With a cutoff, related groups are omitted to prevent mixing future information into historical queries.

Offline ranking uses cosine similarity over lexical token counts. The semantic path makes a single opt-in embedding request for the question and candidate documents, validates the returned vectors, computes cosine similarity and returns at most twenty records with explicit source IDs. The output is not a global nearest-neighbor index; recall is limited by the first 100 chronological graph candidates. This is graph-neighborhood retrieval with optional embedding reranking, not a full community-summary GraphRAG implementation.

```bash
python -m hydraevolution.retrieval --db demo.db --family billing --question "failed direct attempts"
python -m hydraevolution.retrieval --db demo.db --backend hydra --family billing --question "billing failures" --top-k 5
# Explicit consent: metadata and question will be sent to the provider.
python -m hydraevolution.retrieval --db demo.db --family billing --question "billing failures" --allow-network
```

The returned score represents similarity, not truth, policy utility or the likelihood of a causal effect. Do not treat the ranked records as executable instructions. The offline path requires no API credentials.

## 16. Live model gateway and evidence grounding

![Live provider gateway](docs/visuals/llm-provider.svg)

The optional provider calls the fixed OpenAI v1 embeddings and chat/completions endpoints via HTTPS with an environment-provided API key. Redirects are disabled. It validates model identifiers, limits embedding inputs and response size, enforces request timeouts and bounds completion output. The embedding model defaults to text-embedding-3-small; the chat model is supplied by the operator. A chosen model must support the documented API and requested output limit.

```bash
# Export OPENAI_API_KEY securely.
python -m hydraevolution.retrieval --db demo.db --family billing --question "Summarize observations" --allow-network --chat-model YOUR_MODEL
```

The optional synthesis asks for evidence IDs and uncertainty. The raw text is labeled unverified_summary; the program does not verify generated citations or guarantee factual accuracy. No model output can trigger tool calls or modify the system. Do not send private customer data or secrets. Network opt-in is required per invocation; provider availability, costs and quotas are operator responsibilities. Live credentials have not been exercised.

## 17. Experience graph ontology, provenance and consistency

![Experience ontology](docs/visuals/ontology-detail.svg)

For E distinct attempts, F families, A agent identities and S strategy names, the local graph has E+F+A+S nodes and 3E directed edges under the current schema. The 48-observation synthetic fixture therefore has 57 expected nodes and 144 edges. Each attempt contains event_id, observed_at, family, agent, strategy, success, tokens and source. No separate Skill or Outcome nodes are materialized. Graph IDs are 60-bit numeric hashes over typed names; the full canonical trace SHA-256 is independent of graph identity. Collisions in the local registry are rejected; remote graph scope must be dedicated.

![Consistency and replay](docs/visuals/consistency-detail.svg)

The local ledger uses SQLite WAL, foreign keys, synchronous FULL and BEGIN IMMEDIATE for atomic ingestion. Each event projects through eight sequential remote statements: four node MERGE operations, one property SET and three relationship MERGE operations. The local pending flag is acknowledged only after those operations return. This is intended at-least-once replay, not distributed atomicity. A remote read may observe a partial prefix. Remote resets require an explicit resync; do not reuse projection flags across different destinations. Large query limits constrain returned results, not the database's scanned edge count.

## 18. Causal hypothesis graph and knowledge contradictions

![Claim graph](docs/visuals/claims-dag.svg)

The claims module accepts explicitly authored claims and hypotheses. Claim identity and source are validated identifiers. Claims contain subject, predicate, value, context and a half-open validity interval [start, end). A conflict candidate requires identical subject, predicate and context, overlapping intervals and different values. This detects inconsistent single-valued observations, not all semantic contradictions; multi-valued predicates may produce false positives. Potential conflicts are capped at 1,000 and the report exposes truncation.

Hypothesis edges reference known claim IDs and carry source labels. Duplicate edges are collapsed, self-loops and unknown endpoints rejected, and Kahn's topological sort detects cycles. Acyclicity does not establish causal validity or identify causal effects. The claim graph is evaluated in memory; persistence of claims in HydraDB is not yet implemented.

Example input:

```json
{
  "claims": [
    {"id":"a","subject":"service","predicate":"status","value":"up","context":"test","start":"2026-01-01T00:00:00Z","end":"2026-01-02T00:00:00Z","source":"fixture"},
    {"id":"b","subject":"service","predicate":"status","value":"down","context":"test","start":"2026-01-01T00:00:00Z","end":"2026-01-02T00:00:00Z","source":"fixture"}
  ],
  "hypotheses": [{"cause":"a","effect":"b","source":"authored-hypothesis"}]
}
```

Save as claims.json and run python -m hydraevolution.claims claims.json. Review every conflict and causal hypothesis independently.

## 19. Graph-native MCP architecture

![MCP tool surface](docs/visuals/mcp-tools.svg)

Install the optional official MCP 1.x Python SDK and start the local stdio server:

```bash
pip install -e '.[mcp,hydra]'
export HYDRA_BACKEND=local
export HYDRA_LEDGER=demo.db
python -m hydraevolution.services mcp
```

| Tool | Input | Response |
|---|---|---|
| graph_evidence | family, limit, optional cutoff | Trace records |
| related_strategies | family, limit | Historical strategy counts |
| search_evidence | family, question, limit | Lexically ranked evidence |

The dispatcher validates all operations and caps results at twenty. There is no arbitrary Cypher endpoint, code execution, write tool or network LLM invocation through MCP. To use the remote graph, set HYDRA_BACKEND=hydra and configure the existing Bolt environment. Stdio assumes a trusted local host and does not provide multi-tenant authorization. A hosted transport would require separate access control, TLS, rate limits and security review.

## 20. Distributed analysis execution

![Redis worker topology](docs/visuals/distributed-workers.svg)

The optional Redis Streams integration separates job submission, distributed read-only graph workers and results. Producers submit allowlisted evidence, related or search jobs. Workers join one consumer group, reclaim deliveries idle for two minutes using XAUTOCLAIM, or consume a new entry via XREADGROUP. Results are stored with a 24-hour TTL and acknowledged in the same Redis transaction. First result wins via SET NX. A transient backend exception leaves the delivery pending. Invalid jobs return a bounded error. Worker execution is finite and explicitly invoked.

```bash
pip install -e '.[distributed,hydra]'
# Configure HYDRA_REDIS_URL securely; remote Redis requires rediss://.
# Configure all workers to use the same dedicated HydraDB graph.
python -m hydraevolution.services submit --operation evidence --family billing --limit 5
python -m hydraevolution.services worker --consumer worker-a --jobs 10
python -m hydraevolution.services worker --consumer worker-b --jobs 10
python -m hydraevolution.services result STREAM_ENTRY_ID
```

This is at-least-once distributed task delivery for fixed graph analyses, not an autonomous multi-agent planner. Redis ACLs, persistent configuration, TLS, bounded queue retention, admission controls, dead-letter policy, lease tuning and distributed load/failure tests remain deployment requirements. Local workers on different hosts need identical evidence snapshots; a common HydraDB backend is recommended for shared queries. No distributed production deployment is claimed.

## 21. Controlled research and source-change review

![Research boundary](docs/visuals/research-boundary.svg)

The study module compares externally supplied outcomes for distinct fixed baseline and candidate strategies on 8–10,000 uniquely identified paired tasks. It reports four paired outcome categories, paired accuracy delta, aggregate token counts and a canonical digest. It never approves, selects, modifies or deploys a strategy. A positive delta on externally supplied outcomes does not prove an improvement process or sustained recursive intelligence improvement.

```bash
python -m hydraevolution.study compare paired-study.json
python -m hydraevolution.study review-artifact proposed-change.patch
```

The artifact command hashes at most 1 MiB of an explicitly selected file and marks it human_review_required. It does not apply or execute a patch. Autonomous source rewriting, recursive self-improvement, model training and self-deployment are not implemented. A human-reviewed software delivery workflow remains outside the agent's control.

## 22. Scalability and live database validation

![Scale and parity](docs/visuals/scale-validation.svg)

The scale module generates deterministic synthetic batches with three graph edges per event. It uses existing transactional ingest and repeat-safe event IDs, supports resuming at an explicit attempt offset and reports actual inserted counts, actual local edge count and elapsed time. It does not project generated data remotely or fabricate latency. Choose a fresh ledger and sufficient disk before a large run.

```bash
python -m hydraevolution.scale --db scale-small.db generate --edges 3000
# 33,333,334 attempts yield 100,000,002 edges; expensive and not yet run.
python -m hydraevolution.scale --db scale-large.db generate --edges 100000000 --batch-size 1000 --confirm-large
```

The live parity command explicitly writes the small 48-observation fixture to a dedicated configured HydraDB graph and compares one-hop results, two-hop counts and temporal cutoff results with the local ledger. It resets projection flags and replays the fixture. A nonzero exit indicates mismatch. Never run against a shared graph.

```bash
python -m hydraevolution.scale --db parity.db live-parity --confirm-dedicated-graph
```

A full scale study must measure remote ingest throughput, graph cardinality, p50/p95/p99 under concurrent workloads, network costs, object store usage, cache effects, restart behavior and query parity. The 100-million-edge workload has not been executed; live HydraDB, Redis, MCP and provider tests have not been performed in this environment.

## 23. Expanded module contracts and design decisions

| Module | Responsibility | Dependency |
|---|---|---|
| core.py | Immutable evidence, local graph, metrics and integrity checks | Standard library |
| hydra.py | Fixed Bolt projection and graph queries | Neo4j-compatible driver |
| retrieval.py | Bounded retrieval, lexical/embedding rank, opt-in synthesis | Standard library, optional live API |
| claims.py | Typed claims, temporal conflict scan, DAG validation | Standard library |
| services.py | Read-only MCP tools, Redis job dispatch and results | Optional MCP and redis-py |
| scale.py | Deterministic batch generator, live parity | Core and optional HydraDB |
| study.py | Paired descriptive measurement and artifact hashing | Standard library |
| dashboard.py | Escaped static HTML report | Standard library |

The source-of-truth ledger and derived graph plane are intentionally separate. Network access is explicit and limited to configured infrastructure or the fixed provider. Graph evidence is data rather than policy. The current project does not implement a self-modifying agent runtime or unrestricted autonomous agent actions. Large graph workloads are operational experiments, not simulated benchmark claims.

## 24. Validation, operational limitations and architecture gallery

Run the offline unit suite from a checkout:

```bash
python -m unittest discover -s tests -v
```

New tests cover lexical retrieval, mock embeddings, claim conflicts and cycles, small scale generation, parity against a local stand-in, dispatch allowlisting and empty results. Mocks are not live infrastructure verification. Earlier GitHub Actions runs failed and logs were unavailable. Do not treat commits or the test source as proof that all tests pass.

The repository now has 29 original SVG architecture illustrations: ten original overview figures, nine extension diagrams, six animated walkthroughs and four additional detailed static design graphics. The extension figures document the implemented interfaces and explicit research boundaries, not official HydraDB internals or measured performance. The live validation and large-scale experiments remain outstanding.

Reference documentation: [HydraDB](https://github.com/hydra-db/hydradb), [MCP Python SDK 1.x](https://py.sdk.modelcontextprotocol.io/v1/), [Redis Streams consumer groups](https://redis.io/docs/latest/develop/use-cases/streaming/redis-py/).



## 25. Animated architecture atlas

The following animated diagrams use SVG-native motion and opacity animation. They illustrate the movement of requests and observations through the current interfaces, without external scripts, network requests or invented benchmark data. Motion availability depends on the browser and GitHub's image rendering; static labels, nodes and edges are always present.

### 25.1 Semantic GraphRAG traversal and ranking

![Animated GraphRAG retrieval](docs/visuals/animated-graphrag-traversal.svg)

The question and family selector enter the bounded graph lookup. Retrieved attempts are scored through either the local lexical route or the explicitly enabled live embedding route; these are alternative modes, not concurrent processing requirements. The ranked response preserves event identifiers and returns no more than twenty observations. The graph search is restricted to a maximum of one hundred chronological candidates, and a temporal cutoff suppresses aggregate related-strategy context.

### 25.2 Durable graph projection and recovery

![Animated outbox projection and replay](docs/visuals/animated-projection-replay.svg)

A validated trace is committed locally before the operator invokes remote synchronization. The adapter issues eight independent statements for each event. On success, the projected flag is updated. On an interruption, the event remains pending and may be explicitly replayed. Animation on both branches represents possible outcomes, not a claim that both occur during a single operation. Cross-database atomicity and exactly-once delivery are not provided.

### 25.3 MCP tool execution

![Animated graph MCP request flow](docs/visuals/animated-mcp-requests.svg)

MCP clients interact with three typed stdio tools: one-hop evidence retrieval, two-hop historical strategy counts and lexical graph search. The dispatcher uses fixed read-only operations and chooses the configured local or HydraDB backend. The current implementation does not expose unrestricted Cypher, remote code execution, graph write tools or LLM calls through MCP.

### 25.4 Distributed graph analysis

![Animated Redis worker dispatch](docs/visuals/animated-worker-dispatch.svg)

An explicit producer submits a bounded graph analysis task. Redis Streams distributes jobs across consumer-group workers. Workers can reclaim abandoned deliveries; results and acknowledgement are submitted in one Redis transaction with first-result-wins semantics. This is distributed read-only job processing, not an autonomous planner or dynamically self-modifying agent team. Multi-host deployment, Redis recovery and load behavior remain unverified.

### 25.5 Knowledge contradiction detection

![Animated temporal claim comparison](docs/visuals/animated-claim-conflicts.svg)

The inspector checks authored claim pairs for matching subject, predicate and context, intersecting validity intervals and different values. A detected pair is a candidate inconsistency for human review, not a proof of logical contradiction. Directed causal hypotheses are validated separately for known endpoints and cycles; causal effects are not inferred. Claim inspection currently runs in memory and does not persist claims in HydraDB.

## 26. Storage, recovery and benchmark visuals

### 26.1 Temporal retrieval

![Temporal graph query timeline](docs/visuals/temporal-query-timeline.svg)

An inclusive observation-time cutoff excludes records after the specified timestamp. UTC normalization and event-ID tie breaking provide deterministic ordering. The temporal view covers observation time only; the system does not implement full bitemporal transactions or automatically reconcile changing knowledge.

### 26.2 Physical evidence schema and graph identity

![Detailed ledger schema](docs/visuals/storage-identity-detail.svg)

The local ledger records canonical trace bodies and full content digests, while its node registry derives 60-bit identifiers from typed names. Edges have a composite primary key and foreign-key references. A collision check protects the local namespace; remote collision avoidance relies on a dedicated graph scope. The graph is derived state rather than the authoritative event store.

### 26.3 Recovery and failure behavior

![Failure and recovery matrix](docs/visuals/failure-recovery-matrix.svg)

Recovery is determined by the durable local state and the observed remote state. A failed local batch is rolled back. A failed remote operation leaves evidence pending. An acknowledged remote graph that is subsequently lost requires explicit reprovisioning and resynchronization. The local integrity verifier does not replace remote graph parity checks.

### 26.4 HydraDB-specific benchmark design

![HydraDB workload and benchmark matrix](docs/visuals/benchmark-workload-grid.svg)

The benchmark design prioritizes correctness before performance. Compare identical one-hop and two-hop evidence results between local and remote backends, then record actual cardinality, query latency, cache conditions, concurrency and storage costs. The implemented serial benchmark and synthetic generator support an initial workload study; the depicted large-scale benchmark matrix is a proposed experimental plan, not an executed 100-million-edge result.

### 26.5 Architecture asset index

| Asset | Type | Purpose |
|---|---|---|
| [Experience graph](docs/visuals/animated-experience-network.svg) | Animated SVG | Typed graph paths |
| [GraphRAG](docs/visuals/animated-graphrag-traversal.svg) | Animated SVG | Candidate retrieval and ranking |
| [Projection](docs/visuals/animated-projection-replay.svg) | Animated SVG | Outbox and failure branches |
| [MCP](docs/visuals/animated-mcp-requests.svg) | Animated SVG | Read-only tool routing |
| [Workers](docs/visuals/animated-worker-dispatch.svg) | Animated SVG | Distributed jobs and acknowledgement |
| [Claims](docs/visuals/animated-claim-conflicts.svg) | Animated SVG | Conflict candidate inspection |
| [Temporal timeline](docs/visuals/temporal-query-timeline.svg) | Static SVG | Cutoff semantics |
| [Storage identity](docs/visuals/storage-identity-detail.svg) | Static SVG | Registry and evidence model |
| [Recovery matrix](docs/visuals/failure-recovery-matrix.svg) | Static SVG | Failure handling |
| [Benchmark grid](docs/visuals/benchmark-workload-grid.svg) | Static SVG | Proposed workload validation |


**Engineering status:** production-oriented research reference, not a certified production service. Live integration, load testing, CI verification and security review remain necessary.

