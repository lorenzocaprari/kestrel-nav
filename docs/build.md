# Build

V0-3 build path: Conan owns C++ dependencies; CMake presets own the build variants. Do not use `conan build` for the workspace.

## In the stored image

```sh
docker pull "$(./docker/image-tag.sh)"
docker run --rm -it \
  --cap-add=SYS_NICE --cap-add=IPC_LOCK \
  -v "$PWD":/workspace \
  "$(./docker/image-tag.sh)"
```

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

Presets: `debug`, `release`, `asan-ubsan`, `tsan`, `coverage`. The `jetson` preset arrives later.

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
| onnxruntime | 1.18.1 (`with_cuda=False`; newer Center packages pull Eigen 5). **Not in `conanfile.py` yet** — `github.com/microsoft/onnxruntime` 404s from the current host, so the Center recipe cannot fetch sources. CMake `find_package` is QUIET until restored. |
| behaviortree.cpp | 4.9.0 |
