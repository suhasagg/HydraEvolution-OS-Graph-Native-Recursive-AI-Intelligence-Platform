# Trace contract

JSON input is an array of objects, up to 10,000 records and 16 MiB per invocation. Identifiers use ASCII letters, digits, underscore, dot, colon and hyphen; max 100 characters. Example:

```json
[{"event_id":"study-001","family":"billing","agent":"agent-a","strategy":"fixed-a","success":true,"observed_at":"2026-01-01T00:00:00Z","tokens":120,"source":"human-reviewed-study"}]
```

Source identifies the dataset, not a trusted signature. The caller must establish label quality and obtain permission for data. Do not import private prompts or secrets. Each event is immutable; correcting it requires a distinct event ID and an external correction policy. Timestamp must include a timezone and is normalized to UTC. Tokens are a supplied count, not independently verified billing.
