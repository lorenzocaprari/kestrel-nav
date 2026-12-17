# 0017 — Deployment: containers first, Yocto later

Status: **proposed**
## Context

JetPack 7.2.1 (L4T r39.2.1) for the Orin is Ubuntu 24.04 based [cited, NVIDIA JetPack release notes, checked 1 Nov 2026], the same OS as our ROS baseline, Jazzy on 24.04 (ADR 0003). The earlier JetPack 6 / Ubuntu 22.04 assumption is dropped. Yocto gives a reproducible, minimal, real-time image with A/B updates, but it is slow to learn and build.

## Decision

- **Hardware bring-up:** JetPack 7.2.1 on the Orin, our stack in a container (same image family as development), TensorRT engines built on the device, the real-time kernel option if JetPack provides it for the release in use [verify], CPU isolation for Kestrel Nav threads.
- **Yocto image:** Poky + meta-tegra (OE4T) + meta-ros + meta-rust, PREEMPT_RT, read-only root, RAUC A/B updates, signed images; built in CI on a self-hosted runner. Check meta-ros support for the ROS distro in use before starting.
- No algorithm development inside Yocto.

## Consequences

- Identical images and signed updates arrive with the Yocto image.
- Cyber Resilience Act obligations build on the Yocto image.
