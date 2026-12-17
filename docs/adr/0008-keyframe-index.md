# 0008 — Keyframe index (and nesso)

Status: **proposed**. **Reopened:** DBoW3 comes first, and its index is not a float-vector search. Whether to reuse nesso's vector search for the MegaLoc float descriptors is decided later. nesso is by the same author (nesso license: Apache-2.0 [verify]), so reuse as a dependency or as a small shared library are both open; the earlier "no dependency, copy kernels" text below is the default if nothing else is chosen.

## Context

The first AGENTS.md planned retrieval on "`nesso` Core". nesso is offline semantic log search; its text embedding, log parsing and index lifecycle don't fit a drone. What does fit is its SIMD cosine/L2 kernels (AVX2, NEON), since an image descriptor is a float vector like a text embedding.

## Decision

- No dependency on nesso. Kestrel Nav has its own `kestrel_core/index`.
- Brute-force cosine search over L2-normalized FP16 descriptors, kernels copied from nesso (same author) with their tests, unless the later decision picks reuse as a dependency or shared library.
- Fixed capacity set at configure time; inserts never allocate.
- Temporal exclusion: skip keyframes from the last N seconds or M keyframes (config).
- Top-k (default 5) to verification.
- Separate partitions per peer drone in multi-drone operation.
- Approximate search (HNSW) only past about 100k keyframes or if the retrieval latency target is missed. Not before.
- If the kernels end up maintained twice, extract a small shared library used by both projects.

## Consequences

- Predictable latency and memory, trivially deterministic.
- AGENTS.md states that there is no nesso dependency for now.
