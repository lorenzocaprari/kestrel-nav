# Build

Conan owns C++ dependencies and drives the standalone C++ build (`kestrel_core`, `kestrel_eval`) via `conan install` + `conan build`. Profiles are the variant switch; sanitizer/debug flags are consumer-only (`user.kestrel:*`) so dependency package IDs stay stable. Ament packages (`kestrel_msgs`, `kestrel_ros`, `kestrel_bringup`) build with colcon. `kestrel_guard` is a separate Cargo workspace (no Corrosion / `cxx`).

`CMakePresets.json` remains for IDE/local workflows. With `cmake_layout`, `conan install . --profile:all=conan/profiles/gcc --lockfile=conan.lock` writes the toolchain and CMakeDeps files to `build/Release/generators/`, which is where the presets point (do not pass `-of`; it would nest the generators under the output folder). CI and the documented path use profiles + `conan build`.

## In the stored image

The GHCR image bakes the Conan package cache at `CONAN_HOME=/opt/conan2` (Release/`gcc` graph). CI uses `--no-remote` against that cache.

```sh
docker pull "$(./docker/image-tag.sh)"
docker run --rm -it \
  --cap-add=SYS_NICE --cap-add=IPC_LOCK \
  -v "$PWD":/workspace \
  "$(./docker/image-tag.sh)"
```

## Conan backup sources

`microsoft/onnxruntime` returns 404 on GitHub since 18 Nov 2026, so ConanCenter cannot fetch `onnxruntime/1.18.1` from its recipe URL. The image already appends [conan/global.conf](../conan/global.conf). On a bare host:

```sh
cat conan/global.conf >> "$(conan config home)/global.conf"
```

Conan tries the original URL first, then the `conan-sources` release of [conan-sources](https://github.com/lorenzocaprari/conan-sources), checking the recipe sha256.

## Export local recipes

ConanCenter has no `gtsam/4.3.0`, `sophus/1.24.6`, or DBoW3. Export once per Conan cache (also done during the image bake):

```sh
./scripts/conan-export-recipes
```

## Install and build

```sh
conan install . \
  --profile:all=conan/profiles/gcc-debug \
  --lockfile=conan.lock \
  --build=never \
  --no-remote
conan build . \
  --profile:all=conan/profiles/gcc-debug \
  --lockfile=conan.lock \
  --build=never \
  --no-remote
ctest --test-dir build/Debug --output-on-failure
```

Inside the stored image, `--build=never --no-remote` makes a missing baked package fail immediately instead of silently compiling ONNX Runtime/OpenCV/GTSAM (hours). On a bare host without the baked cache, use `--build=missing` (and drop `--no-remote`) to build dependencies from source once.

Each profile builds in its own tree: `build/Release` (`gcc`), `build/Debug` (`gcc-debug`), `build/clang-release` (`clang`), `build/clang-tsan-release` (`clang-tsan`), `build/aarch64-release` (`aarch64-gcc`, generators only — the CMake binary dir is `build/aarch64-core`) (selected by `tools.cmake.cmake_layout:build_folder_vars` in those profiles, so switching profiles never reuses stale CMake flag/compiler caches).

Profiles:

| Profile | Consumer | Notes |
|---|---|---|
| `gcc` | Release, g++-14 | Baked into the image |
| `gcc-debug` | Debug + ASan/UBSan | `*:build_type=Release` + `&:build_type=Debug` — reuses baked deps |
| `clang` | Release, clang++-18 | `settings.compiler=gcc` so package IDs match |
| `clang-tsan` | Release + TSan | Same package-id reuse as `clang` |
| `aarch64-gcc` | Release, aarch64-linux-gnu-g++-14 | Host profile. Build profile is `gcc`. Eigen + Catch2 only |

## aarch64 (QEMU)

Cross-builds `kestrel_core` and runs Catch2 under `qemu-user`. This checks correctness (alignment, `char` signedness, Eigen's NEON paths). Do not report timings from QEMU.

`KESTREL_CORE_ONLY` finds Eigen and Catch2 only. OpenCV, GTSAM, Ceres, onnxruntime, BehaviorTree, and DBoW3 are not cross-built. The default x86 profiles leave the option off.

Inside the dev image (cross compiler and the aarch64 Conan cache are already installed):

```sh
conan install ./conan/core-only \
  --profile:build=conan/profiles/gcc \
  --profile:host=conan/profiles/aarch64-gcc \
  --lockfile=conan/core-only/conan.lock \
  --build=never \
  --no-remote
cmake --preset aarch64-core
cmake --build --preset aarch64-core
file build/aarch64-core/kestrel_core_tests   # must say "ARM aarch64"
ctest --preset aarch64-core --output-on-failure
```

`CMAKE_CROSSCOMPILING_EMULATOR` is `qemu-aarch64 -L /usr/aarch64-linux-gnu`. Test discovery uses `DISCOVERY_MODE PRE_TEST` when cross-compiling, so ctest launches the binary through QEMU instead of discovering tests at build time.

`conan/core-only/conan.lock` must keep the same eigen and catch2 recipe revisions as the root `conan.lock`. `scripts/check-core-only-lock` fails CI if they drift.

## CI

GitHub Actions (`.github/workflows/ci.yml`) pulls the pinned GHCR image and runs:

- C++: `gcc-debug` (ASan/UBSan) and `clang-tsan` via `conan build` + `--no-remote`
- aarch64: core-only `conan install` (`--build=never`) then `cmake --preset aarch64-core` and `ctest` under QEMU. The job fails unless `file` reports `ARM aarch64` for `kestrel_core_tests`
- Lint: `clang-format-18 --dry-run -Werror`, `clang-tidy-18` on a `gcc` build, `scripts/check-no-ros-in-core`, `scripts/check-licenses`, `scripts/check-no-evo-import`, `scripts/check-no-x86-intrinsics`, `scripts/check-core-only-lock`, `scripts/check-requirements-trace`
- Coverage: the `coverage` preset (GCC 14) with tests, summarised by `scripts/coverage-report` into the job summary and a `coverage` artifact. Reporting only, no threshold. See [assurance.md](assurance.md), which also covers requirement traceability and the MISRA C++ subset
- Rust: `cargo test`, `clippy -D warnings`, `cargo deny`
- ROS: `colcon build/test --paths kestrel_msgs kestrel_ros kestrel_bringup`
- Python: `uv sync --locked --project kestrel_eval` and pytest for dataset tools, the evo wrapper, and `scripts/tests` (no ROS install, no dataset download)
- Supply chain: CycloneDX SBOMs and a CVE report, parallel with the test jobs. See [supply-chain.md](supply-chain.md)

## ROS packages (colcon)

From the repo root inside the Docker image (ROS 2 Jazzy sourced by the entrypoint):

```sh
colcon build --paths kestrel_msgs kestrel_ros kestrel_bringup
colcon test --paths kestrel_msgs kestrel_ros kestrel_bringup --event-handlers console_direct+
```

## Guard (Cargo)

```sh
cargo test --manifest-path kestrel_guard/Cargo.toml
cargo build --manifest-path kestrel_guard/Cargo.toml --release
```

## Pins

Local recipe pins:

| Package | Version |
|---|---|
| gtsam | 4.3.0 |
| sophus | 1.24.6 |
| dbow3 | `0.0.1+1cc587b` (`1cc587bbfc08c0adb0ea2d00d81ad6cd4103ce39`) |
| catch2 | 3.16.1 |
| ceres-solver | 2.2.0 |
| eigen | 3.4.0 |
| opencv | 4.14.0 (core must compile on OpenCV 4.6+) |
| onnxruntime | 1.18.1 (`with_cuda=False`, static; newer Center packages pull Eigen 5). Source via [conan-sources](https://github.com/lorenzocaprari/conan-sources) when GitHub 404s |
| behaviortree.cpp | 4.9.0 |
