# Development image

CPU-only Ubuntu 24.04 image: ROS 2 Jazzy, Gazebo Harmonic, PX4 v1.17.0 SITL, Micro XRCE-DDS Agent 2.4.3, and `px4_msgs` `release/1.17`.

Docker Hub does not publish `px4io/px4-sitl-gazebo-ros2:v1.17.0`, so [`dev.Dockerfile`](dev.Dockerfile) starts from `ros:jazzy` and builds those pins from source. There is no CUDA and no NVIDIA runtime. The laptop has no NVIDIA GPU; ONNX Runtime's CPU provider is the laptop path.

`CC` and `CXX` are `gcc-14` / `g++-14`. The unqualified `g++` on Ubuntu 24.04 is GCC 13, so the image puts GCC 14 on `/usr/local/bin` ahead of that default. PX4 inside the image is built with the distro compiler before that switch.

## Pull

CI builds [`dev.Dockerfile`](dev.Dockerfile) once and pushes it to GHCR, tagged by a hash of that file, [`entrypoint.sh`](entrypoint.sh), and the Conan bake inputs (`conanfile.py`, `conan.lock`, `conan/profiles/gcc`, recipes, `global.conf`). The image bakes the Conan package cache at `CONAN_HOME=/opt/conan2`. Later CI jobs use `--no-remote` against that cache. Same pattern as nesso's `deps-<hash>` build-env image.

```sh
echo "$CR_PAT" | docker login ghcr.io -u lorenzocaprari --password-stdin
docker pull "$(./docker/image-tag.sh)"
```

`CR_PAT` is a GitHub personal access token with `read:packages`. The package is private, like the repository.

## Build locally

Only when changing the image. From the repository root:

```sh
docker build -f docker/dev.Dockerfile -t kestrel-nav:dev .
```

## Run

Headless is the default (`HEADLESS=1`). Host rendering on this laptop is llvmpipe, so do not expect a Gazebo GUI.

Stored image:

```sh
docker run --rm -it \
  --cap-add=SYS_NICE --cap-add=IPC_LOCK \
  -v "$PWD":/workspace \
  "$(./docker/image-tag.sh)"
```

Image just built locally:

```sh
docker run --rm -it \
  --cap-add=SYS_NICE --cap-add=IPC_LOCK \
  -v "$PWD":/workspace \
  kestrel-nav:dev
```

`SYS_NICE` and `IPC_LOCK` let `SCHED_FIFO` and `mlockall` code start. WSL2 and Docker are not PREEMPT_RT; this is a structure check, not a latency result.

Smoke checks:

```sh
g++ --version
ros2 doctor
gz sim -s -r -v 1 --iterations 5 empty.sdf
```

PX4 SITL (Gazebo Harmonic, x500), still headless:

```sh
cd /opt/PX4-Autopilot
HEADLESS=1 make px4_sitl gz_x500
```

Micro XRCE-DDS Agent, when a SITL instance should talk to ROS 2:

```sh
MicroXRCEAgent udp4 -p 8888
```
