# MISRA C++:2023 deviations

Deviations from the subset in [misra-cpp-subset.md](misra-cpp-subset.md). See ADR 0026 for why they are recorded.

A deviation is any `NOLINT` / `NOLINTNEXTLINE` on a check named in the subset, or any reviewed pattern that is knowingly kept. Add the entry in the same change that introduces it.

| Id | Rule | Location | Reason | Status |
|---|---|---|---|---|

There are no deviations. `kestrel_core` has no `NOLINT` comments and the checks in the subset pass on the current tree.

## Rules not covered by an automatic check

Two subset rules are enforced by review only because the matching clang-tidy check is disabled in `.clang-tidy`: 8.2.5 (`reinterpret_cast`) and 8.2.10 (recursion). These are open gaps in tooling, not deviations. There is currently no use of either in `kestrel_core`.

## Entry format

| Field | Content |
|---|---|
| Id | `DEV-<n>`, never reused |
| Rule | MISRA C++:2023 rule number from the subset |
| Location | file and symbol (not a line number, which moves) |
| Reason | why the rule cannot be followed here, and what limits the impact |
| Status | `open`, `accepted` (with reviewer) or `closed` (with the change that removed it) |
