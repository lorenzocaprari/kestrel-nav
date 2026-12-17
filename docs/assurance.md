# Assurance

Cheap habits that make later certification or design-verification work possible, as decided in [ADR 0026](adr/0026-certifiability-and-supply-chain.md). Three parts: requirements traced to tests, a MISRA C++:2023 subset, and a coverage report. None of this replaces the guard's own checks or the CI test jobs.

## Requirements and traceability

Requirements live in [`requirements.txt`](../requirements.txt) at the repo root, one per line:

```text
REQ-<AREA>-<n>: <statement> | tests: <tag>[, <tag>...]
```

- `<AREA>` is upper case letters and digits (`KFID`, `CORE`), `<n>` is a number. Ids are never reused.
- Each tag is a Catch2 tag in square brackets, exactly as written in a `TEST_CASE` tag string, for example `[keyframe_id_overflow]`.
- Blank lines and lines starting with `#` are ignored.
- A requirement describes behaviour a test verifies. Do not add a requirement before its test exists.

Run the check from the repo root:

```sh
python3 scripts/check-requirements-trace
```

It scans `kestrel_core/test`, `kestrel_eval/test` and `kestrel_ros/test` for Catch2 tags (the ROS tests use GoogleTest, so they carry no tags yet). It fails with exit code 1 on:

- a requirement with no test reference
- a referenced tag that no test declares
- a malformed line or tag
- a duplicate id

Test tags that no requirement references are listed for information only. On success it prints a short table of requirements and tags. The check runs in the `lint` CI job, and `scripts/tests/test_check_requirements_trace.py` tests the script itself.

To add a requirement: give the behaviour a specific tag on its `TEST_CASE` (a tag per behaviour, not only the per-module one), then add the line.

## MISRA C++:2023 subset

[misra-cpp-subset.md](misra-cpp-subset.md) lists the subset applied to `kestrel_core`, and for each rule whether a clang-tidy check enforces it or review does. [misra-deviations.md](misra-deviations.md) records every deviation (a `NOLINT` on a subset check, or a knowingly kept pattern) with its reason and status. There are none at the moment.

## Coverage

The `coverage` CI job configures the existing `coverage` preset (GCC 14, `--coverage`), builds, runs `ctest --preset coverage`, and summarises the result with `gcov` through `scripts/coverage-report`. No gcovr or lcov is needed.

- **Where to find it:** the job summary of the `coverage` job in the CI run shows a per-file table with line and branch coverage and totals. The `coverage` artifact (kept 90 days) holds `summary.md` and `coverage.json`.
- **Scope:** `kestrel_core` and `kestrel_eval` sources and headers. Tests and third-party or system headers are excluded.
- **No threshold.** The job never fails on a coverage value. The baseline is the first coverage report produced by CI; later reports are compared against it by eye until a threshold is decided.

Locally, in the dev image after `conan install . --profile:all=conan/profiles/gcc --lockfile=conan.lock --build=never --no-remote`:

```sh
cmake --preset coverage
cmake --build --preset coverage
ctest --preset coverage
python3 scripts/coverage-report --build-dir build/coverage --out coverage
```

Delete stale `*.gcda` files under `build/coverage` before a re-run if you want counts from a single run.
