# 0009 — Local features for loop verification

Status: **proposed**
## Context

The first AGENTS.md listed SuperPoint + LightGlue as a global descriptor. It is a local feature matcher. LightGlue is Apache-2.0 and ships weights for SuperPoint, DISK, ALIKED and SIFT; the original SuperPoint weights follow a restrictive license, while ALIKED is BSD-3 [cited, LightGlue README]. Glue Factory also provides an open SuperPoint version under Apache-2.0 [cited, glue-factory README].

## Decision

- **ALIKED + LightGlue**, exported to ONNX (the LightGlue-ONNX project exists for this), run only on candidate pairs.
- 2D–3D correspondences from the candidate keyframe's depth or landmarks → `cv::solvePnPRansac` with a USAC method → relative pose.
- Accept only with enough inliers and a second consistent hit (two-hit confirmation), then add a robust factor (ADR 0010).
- Never ship original SuperPoint weights.

## Consequences

- Verification cost is bounded by top-k and keyframe rate.
- CPU path: ORB + OpenCV matching behind the same interface. It is the first verification implementation (with the DBoW3 baseline) and stays as the CI fallback; ALIKED + LightGlue is the upgrade.
