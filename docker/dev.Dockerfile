# syntax=docker/dockerfile:1
# Kestrel Nav development image (V0-2). CPU only — no CUDA, no NVIDIA runtime.
#
# ADR 0003 points at PX4's official SITL image, but Docker Hub has no
# px4io/px4-sitl-gazebo-ros2:v1.17.0 (only a 1.18 beta). This image starts
# from ros:jazzy and builds the pinned stack from source:
#   PX4 Autopilot v1.17.0, px4_msgs release/1.17, Micro XRCE-DDS Agent 2.4.3.
# GCC 14 is the developer default (CC/CXX). PX4 itself is built with the
# image's distro compiler before that switch, which is what v1.17 expects.

FROM ros:jazzy

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    RUNS_IN_DOCKER=true \
    HEADLESS=1

ARG PX4_TAG=v1.17.0
ARG PX4_MSGS_BRANCH=release/1.17
ARG XRCE_AGENT_TAG=v2.4.3
ARG CONAN_VERSION=2.34.0

RUN apt-get update && apt-get install -y --no-install-recommends \
        sudo \
        ca-certificates \
        curl \
        git \
        wget \
        gnupg \
        lsb-release \
        build-essential \
        cmake \
        ninja-build \
        ccache \
        python3-pip \
        python3-venv \
        python3-numpy \
        python3-colcon-common-extensions \
        pkg-config \
        g++-14 \
        gcc-14 \
        clang-18 \
        libclang-rt-18-dev \
        clang-tidy-18 \
        clang-format-18 \
    && rm -rf /var/lib/apt/lists/*

# Gazebo Harmonic and PX4 SITL host dependencies (NuttX toolchain omitted).
# Shallow submodules: NuttX's full history is not needed to compile SITL.
RUN git clone --branch "${PX4_TAG}" --depth 1 https://github.com/PX4/PX4-Autopilot.git /opt/PX4-Autopilot \
    && git -C /opt/PX4-Autopilot submodule update --init --recursive --depth 1

# ubuntu.sh pip-installs PX4's requirements. ROS already owns numpy (and
# other modules) as Debian packages without a RECORD file, so an unconstrained
# upgrade fails. Pin the installed distributions and let pip add only what is missing.
RUN apt-get update && apt-get install -y --no-install-recommends python3-packaging \
    && rm -rf /var/lib/apt/lists/* \
    && python3 - <<'PY' > /tmp/px4-python-constraints.txt
from importlib.metadata import distributions
from packaging.version import InvalidVersion, Version

for dist in distributions():
    name = dist.metadata["Name"]
    if not name or not dist.version:
        continue
    try:
        Version(dist.version)
    except InvalidVersion:
        continue
    print(f"{name}=={dist.version}")
PY
RUN PIP_CONSTRAINT=/tmp/px4-python-constraints.txt \
        bash /opt/PX4-Autopilot/Tools/setup/ubuntu.sh --no-nuttx \
    && rm -f /tmp/px4-python-constraints.txt \
    && rm -rf /var/lib/apt/lists/*

# Compile SITL and the in-tree Gazebo plugins. The ExternalProject target `gz`
# configures Tools/simulation/gz, which has no CMakeLists.txt at v1.17.0.
# gz_* airframe targets launch the simulator, so they are not used here.
RUN cmake -S /opt/PX4-Autopilot -B /opt/PX4-Autopilot/build/px4_sitl_default \
        -G Ninja -DCONFIG=px4_sitl_default -DCMAKE_BUILD_TYPE=RelWithDebInfo \
    && cmake --build /opt/PX4-Autopilot/build/px4_sitl_default --target px4 \
    && cmake --build /opt/PX4-Autopilot/build/px4_sitl_default --target px4_gz_plugins \
    && ln -sfn /opt/PX4-Autopilot/build/px4_sitl_default/bin/px4 /usr/local/bin/px4

# Micro XRCE-DDS Agent 2.4.3 (tag v2.4.3).
RUN git clone --branch "${XRCE_AGENT_TAG}" --depth 1 --recursive \
        https://github.com/eProsima/Micro-XRCE-DDS-Agent.git /tmp/Micro-XRCE-DDS-Agent \
    && cmake -S /tmp/Micro-XRCE-DDS-Agent -B /tmp/Micro-XRCE-DDS-Agent/build \
        -G Ninja -DCMAKE_BUILD_TYPE=Release -DUAGENT_BUILD_TESTS=OFF \
    && cmake --build /tmp/Micro-XRCE-DDS-Agent/build \
    && cmake --install /tmp/Micro-XRCE-DDS-Agent/build \
    && ldconfig \
    && rm -rf /tmp/Micro-XRCE-DDS-Agent

# px4_msgs must match the firmware tag.
RUN mkdir -p /opt/px4_ros2/src \
    && git clone --branch "${PX4_MSGS_BRANCH}" --depth 1 \
        https://github.com/PX4/px4_msgs.git /opt/px4_ros2/src/px4_msgs \
    && bash -lc 'source /opt/ros/jazzy/setup.bash && cd /opt/px4_ros2 && colcon build --cmake-args -DCMAKE_BUILD_TYPE=Release'

RUN apt-get update && apt-get install -y --no-install-recommends \
        ros-jazzy-rmw-zenoh-cpp \
        ros-jazzy-foxglove-bridge \
        ros-jazzy-ros-gz \
    && rm -rf /var/lib/apt/lists/*

# Default g++ on noble is 13. Point the unqualified names at GCC 14 and
# at Clang 18's tidy/format. PX4 was already built above.
RUN ln -sfn /usr/bin/gcc-14 /usr/local/bin/gcc \
    && ln -sfn /usr/bin/g++-14 /usr/local/bin/g++ \
    && ln -sfn /usr/bin/gcc-14 /usr/local/bin/cc \
    && ln -sfn /usr/bin/g++-14 /usr/local/bin/c++ \
    && ln -sfn /usr/bin/clang-tidy-18 /usr/local/bin/clang-tidy \
    && ln -sfn /usr/bin/clang-format-18 /usr/local/bin/clang-format

ENV CC=gcc-14 \
    CXX=g++-14 \
    CMAKE_GENERATOR=Ninja

RUN curl --proto '=https' --tlsv1.2 -fsSL https://sh.rustup.rs \
        | sh -s -- -y --default-toolchain stable --profile minimal \
    && /root/.cargo/bin/rustup component add rustfmt clippy

ENV PATH="/root/.cargo/bin:${PATH}"

RUN python3 -m pip install --break-system-packages --no-cache-dir \
        "conan==${CONAN_VERSION}" \
        mcap \
    && python3 -c "import numpy, mcap; import conan; print('conan', conan.__version__)"

# Fixed path: GitHub Actions container jobs override HOME to /github/home, so a
# cache under ~/.conan2 is invisible to CI. Bake and consume from CONAN_HOME.
# Remote is only for this bake; CI jobs use --no-remote against this cache.
ENV CONAN_HOME=/opt/conan2

WORKDIR /tmp/kestrel-conan
COPY conanfile.py conan.lock ./
COPY conan/profiles/gcc ./conan/profiles/gcc
COPY conan/global.conf ./conan/global.conf
COPY conan/recipes ./conan/recipes
COPY scripts/conan-export-recipes ./scripts/conan-export-recipes
RUN chmod +x scripts/conan-export-recipes \
    && conan profile detect --force \
    && mkdir -p "${CONAN_HOME}" \
    && cat conan/global.conf >> "${CONAN_HOME}/global.conf" \
    && conan remote add conancenter https://center2.conan.io --force \
    && ./scripts/conan-export-recipes \
    && conan install . \
        --profile:all=conan/profiles/gcc \
        --lockfile=conan.lock \
        --build=missing \
    && conan cache clean "*" --build --source --download --temp \
    && rm -rf /tmp/kestrel-conan /tmp/* /var/tmp/*

# aarch64 cross toolchain and the core-only Conan graph (Eigen + Catch2).
# After the x86 bake so that layer stays cacheable.
RUN apt-get update && apt-get install -y --no-install-recommends \
        g++-14-aarch64-linux-gnu \
        qemu-user \
        file \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /tmp/kestrel-conan-arm
COPY conan/profiles/gcc ./conan/profiles/gcc
COPY conan/profiles/aarch64-gcc ./conan/profiles/aarch64-gcc
COPY conan/core-only ./conan/core-only
RUN conan install ./conan/core-only \
        --profile:build=conan/profiles/gcc \
        --profile:host=conan/profiles/aarch64-gcc \
        --lockfile=conan/core-only/conan.lock \
        --build=missing \
    && conan cache clean "*" --build --source --download --temp \
    && rm -rf /tmp/kestrel-conan-arm /tmp/* /var/tmp/*

COPY docker/entrypoint.sh /usr/local/bin/kestrel-entrypoint.sh
RUN chmod 0755 /usr/local/bin/kestrel-entrypoint.sh

ENV PX4_DIR=/opt/PX4-Autopilot \
    GZ_SIM_RESOURCE_PATH=/opt/PX4-Autopilot/Tools/simulation/gz/models:/opt/PX4-Autopilot/Tools/simulation/gz/worlds

WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/kestrel-entrypoint.sh"]
CMD ["bash"]
