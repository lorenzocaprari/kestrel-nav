# 0011 — Rust safety guard and telemetry

Status: **partly superseded by [ADR 0021](0021-guard-as-separate-process.md)**. The in-process `cxx` + Corrosion bridge originally proposed here is dropped. What stays: the guard is Rust, and its checks are a pure, property-tested function.

## Decision (current)

- Crate `kestrel_guard` (Cargo workspace inside the `kestrel-nav` repo) runs as a **separate Rust process**, not linked into the estimator. No `cxx`, no Corrosion, no FFI. Process and IPC design: ADR 0021.
- The checks are a pure function of (previous output, candidate pose + covariance, timestamps, config) → (decision, output pose, reason). No allocation per call, property-tested with proptest. Keep the checks `no_std`-compatible for the MCU (ADR 0020).
- MCAP diagnostics writer in Rust (`mcap` crate), fed through a lock-free queue, running on its own thread so writes never block the guard's decision path.
- Clippy with `-D warnings` and `cargo test` in CI; `unsafe` forbidden in the crate except inside the small IPC module.

## Consequences

- The safety-critical decision lives in memory-safe code with exhaustive tests, in a process that survives an estimator crash.
- One build system per component: CMake for C++, Cargo for Rust.
