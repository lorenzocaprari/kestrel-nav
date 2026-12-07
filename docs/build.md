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
| onnxruntime | 1.18.1 (`with_cuda=False`, static; newer Center packages pull Eigen 5). Source via [conan-sources](https://github.com/lorenzocaprari/conan-sources) when GitHub 404s |
| behaviortree.cpp | 4.9.0 |
