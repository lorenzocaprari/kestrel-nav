# Build

Conan owns C++ dependencies; CMake presets own the standalone build variants (`kestrel_core`, `kestrel_eval`). Ament packages (`kestrel_msgs`, `kestrel_ros`, `kestrel_bringup`) build with colcon inside the Docker image. `kestrel_guard` is a separate Cargo workspace (no Corrosion / `cxx`). Do not use `conan build` for the workspace.

## In the stored image

```sh
docker pull "$(./docker/image-tag.sh)"
docker run --rm -it \
  --cap-add=SYS_NICE --cap-add=IPC_LOCK \
  -v "$PWD":/workspace \
  "$(./docker/image-tag.sh)"
```

## Conan backup sources

`microsoft/onnxruntime` returns 404 on GitHub since 18 Nov 2026, so ConanCenter cannot fetch `onnxruntime/1.18.1` from its recipe URL. Append [conan/global.conf](../conan/global.conf) to your Conan home once:

```sh
cat conan/global.conf >> "$(conan config home)/global.conf"
```

Conan tries the original URL first, then the `conan-sources` release of [conan-sources](https://github.com/lorenzocaprari/conan-sources), checking the recipe sha256. That archive is byte-identical to the original.

## Export local recipes

ConanCenter has no `gtsam/4.3.0`, `sophus/1.24.6`, or DBoW3. Export the repo recipes once per Conan cache:

```sh
./scripts/conan-export-recipes
```

## Install dependencies

```sh
conan install . \
  --profile:all=conan/profiles/gcc \
  --build=missing \
  -of build/conan
```

Clang sanitizer presets use the clang profile for a matching dependency graph:

```sh
conan install . \
  --profile:all=conan/profiles/clang \
  --build=missing \
  -of build/conan
```

`conan.lock` is committed. Prefer `--lockfile=conan.lock` in CI once the lock exists.

## Configure, build, test

```sh
cmake --preset debug
cmake --build --preset debug
ctest --preset debug
```

Presets: `debug`, `release`, `clang-debug`, `asan-ubsan`, `tsan`, `coverage`. The `jetson` preset arrives later.

## CI (V0-5)

GitHub Actions (`.github/workflows/ci.yml`) pulls the pinned GHCR dev image and runs:

- C++: gcc `debug` (Conan + CMake preset + Catch2). Clang / ASan / TSan wait until Conan packages are baked into the image.
- Lint: `clang-format-18 --dry-run -Werror`, `clang-tidy-18`, `scripts/check-no-ros-in-core`, `scripts/check-licenses`
- Rust: `cargo test`, `clippy -D warnings`, `cargo deny`
- ROS: `colcon build/test --paths kestrel_msgs kestrel_ros kestrel_bringup`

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

See the roadmap `architecture/stack.md`. Local recipe pins:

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
