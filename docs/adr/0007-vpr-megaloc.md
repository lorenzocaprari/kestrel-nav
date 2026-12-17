# 0007 — Place recognition: DBoW3 baseline, then MegaLoc

Status: **accepted** for the order: DBoW3 baseline first, MegaLoc as the measured upgrade. The MegaLoc details below stay **proposed**.

## Context

Early designs named EigenPlaces and MixVPR. MegaLoc reports state-of-the-art results on many VPR datasets, indoor and outdoor, and is released under MIT [cited, MegaLoc paper and Hugging Face model card]. It uses a DINOv2 ViT-B backbone with a large descriptor (8448-d is reported by third-party users who reduce it with PCA [cited, Netryx README]), which is heavy for an Orin Nano.

## Decision

- **Baseline first:** DBoW3 bag of words on binary ORB descriptors (Hamming distance), CPU only, extracted at keyframes only. DBoW3 is pinned to a commit (no release since v1.0). FBoW was not chosen: no commits since 2021 [cited, checked 1 Nov 2026]. Both recognizers sit behind one `PlaceRecognizer` interface.
- **Upgrade second:** MegaLoc through ONNX Runtime. It is adopted only on a **measured** comparison against the baseline (recall, latency, ATE with loop closure on TUM-VI and the sim revisit set). If MegaLoc doesn't beat DBoW3 enough to justify its cost on the Orin, DBoW3 stays.
- On the laptop MegaLoc runs on the ONNX CPU provider; TensorRT FP16 numbers come from the Orin or a rented cloud GPU.

- **MegaLoc**, exported to ONNX, run only on keyframes (1–2 Hz), TensorRT FP16 on the Jetson.
- **PCA to 1024-d**, fitted on images from our domain (sim + real), stored with the model as one versioned package (model, PCA matrix, input size, normalization, version). Store descriptors in FP16.
- **EigenPlaces** as the light fallback behind the same interface, for CPU-only CI and if MegaLoc misses its recall target.

## Consequences

- 20k keyframes × 1024 × 2 bytes ≈ 40 MB for the index: fine on the Orin.
- A wrong PCA silently hurts recall; the comparison measures recall@5 with and without PCA.
