# 0026 — Certifiability and supply chain

Status: **accepted**. The practices apply to Kestrel Nav; the certification path concerns products built on it. Claims marked [verify] are from memory and must be checked when the related item starts.

## Context

Can Kestrel be certified, and what is hard real-time for? A full certification is not realistic early. The goal now is to make it **possible later**: cheap habits from day one, no retrofitting.

## What gets certified in the EU

- The EU does not certify software by itself. It approves the **drone and the operation**.
- A search-and-rescue drone built on Kestrel would most likely fly in EASA's **specific category**, often beyond visual line of sight. The operation is approved through a **SORA** risk assessment that results in a **SAIL level from I to VI**. At higher SAIL levels the authority wants design-verification evidence, including for software [verify the exact requirements for the SAIL and category that apply].
- Check every legal point with a lawyer or the authority.

## Decision: architecture for assurance

**ASTM F3269 (run-time assurance)** fits the existing design:

| Role in F3269 | In Kestrel |
|---|---|
| Complex, unassured function ("doer") | Kestrel Nav VIO and mapping on the Orin |
| Simple, assured monitor ("checker") | `kestrel_guard` (ADR 0021) and, after the MCU stage, the MCU (ADR 0020) |
| Safe recovery | PX4 hold, return to launch or land |

Only the checker needs the heavy assurance work. So **the safety-critical part stays tiny** and is kept `no_std`-compatible (ADR 0011, 0020).

## Decision: practices from day one

- **Requirements** with ids, **traced to tests**.
- **MISRA C** on MCU firmware. **MISRA C++:2023**, or a documented subset enforced through clang-tidy and review, for `kestrel_core`. Deviations are written down.
- **Coverage measurement** in CI (the `coverage` preset exists).
- **Deterministic replay as test evidence** (ADR 0025).
- A **certifiability file** that collects these for a SORA or design-verification discussion.

## Decision: RTOS for the MCU

- Zephyr: preferred if the firmware is C or C++, or if certification becomes a goal. A safety-certification effort exists in the project [verify its current status].
- RTIC (Rust): preferred if the firmware is Rust, for compile-time checked priorities. It has **no certification story** today.
- FreeRTOS is only a kernel; **SafeRTOS** is a certified derivative [verify licensing and terms].
- Decide at the MCU stage; a certification goal tips it to Zephyr.

## Decision: what the hard-real-time MCU is for

1. Camera trigger and IMU timestamping at microsecond level.
2. Master clock, disciplined by GNSS PPS (ADR 0022).
3. Watchdog and heartbeat of the Orin with a fixed deadline.
4. Failsafe output to PX4 (hold, return to launch, land), independent of Linux.
5. Later, flight termination or a parachute trigger, often required for operations over people [verify].

All five are small, fixed-deadline jobs, which is why they can be verified while the SLAM code does not have to be.

## Decision: supply chain

Added early because it is cheap at the start and hurts to retrofit:

- **CycloneDX SBOM on every build:** from the Conan lockfile, and from the container image with Syft.
- **CVE scan in CI** with Grype or OSV-Scanner; **fail on known critical** findings.
- **Renovate** keeps dependency pins moving.
- The **Cyber Resilience Act vulnerability-handling process** (disclosure, reporting deadlines) **comes later**, with the product release work.

## Consequences

- Early setup grows slightly: `qemu-user` runs from ADR 0027, the supply-chain checks and the requirements tracing.
- MISRA C++:2023 on a research-style core can be noisy; the documented subset is the escape hatch, and the checker (guard, MCU) is held to the full rule set.
