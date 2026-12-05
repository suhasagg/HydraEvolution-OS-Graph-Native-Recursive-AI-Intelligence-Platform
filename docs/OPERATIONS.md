# Operations and validation

## Dedicated graph
Provision a dedicated graph and a least-privilege token using the upstream HydraDB documentation. Never share the numeric ID namespace with another workload. Record the upstream git revision and graph name; do not reuse an existing local ledger with a different remote endpoint without resetting its projection flags.

## Recovery
Back up SQLite using its backup API or after shutting down all writers. Restore the ledger to a fresh directory. If the remote graph was lost, point at the empty replacement graph, run resync and repeat sync until pending is zero. If a sync fails, investigate the error before retrying; no event is marked complete until its last relationship upsert returns.

## Verification
Compare local and remote graph output for each family with identical cutoff and limit. Investigate mismatches before reporting performance. Verify TLS and graph identity, then exercise interrupted sync in a disposable environment. Run the upstream Bolt smoke test before attributing failures to the adapter.

## Production gaps
A distributed deployment needs a leased outbox, separate tenant namespaces, structured telemetry, backup verification, security review, authenticated API and a benchmark plan that includes storage and network costs. CI is offline, and no live HydraDB performance figures are asserted.
