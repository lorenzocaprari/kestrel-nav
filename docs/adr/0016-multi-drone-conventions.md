# 0016 — Multi-drone conventions from day one

Status: **proposed**
## Decision

- Namespaces for every node and topic (`/d1/...`), TF frame prefixes (`d1/base_link`).
- Global ids for keyframes and detections (`{drone, seq}` packed in `uint64`).
- Time sync assumed by every multi-source computation (chrony; PTP where hardware allows; one master clock per drone, ADR 0022).
- No global singletons in `kestrel_core` (several instances must run in one process for tests).

## Consequences

- Single-drone code pays almost nothing; adding multi-drone support later needs no rename pass.
