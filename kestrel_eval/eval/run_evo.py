"""Compute ATE and RPE for a pair of TUM trajectories.

Example:
    run_evo.py --ref ref.tum --est est.tum --out result.json --align se3
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

if __name__ == "__main__" and __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eval.evo_process import ALIGNMENTS, EvoError, evaluate
from eval.tum import TrajectoryError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ATE and RPE for two TUM trajectories.")
    parser.add_argument("--ref", required=True, help="reference trajectory (TUM)")
    parser.add_argument("--est", required=True, help="estimated trajectory (TUM)")
    parser.add_argument("--out", required=True, help="JSON output path")
    parser.add_argument(
        "--align",
        choices=ALIGNMENTS,
        default="se3",
        help="Umeyama alignment before ATE and RPE (default: se3)",
    )
    parser.add_argument("--rpe-delta", type=float, default=1.0, help="RPE delta (default: 1.0)")
    parser.add_argument(
        "--rpe-unit",
        choices=("m", "f", "d", "r"),
        default="m",
        help="RPE delta unit: m, f, d, or r (default: m)",
    )
    return parser


def _aliases(out: Path, source: Path) -> bool:
    if out.resolve() == source.resolve():
        return True
    return out.exists() and source.exists() and os.path.samefile(out, source)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    ref = Path(args.ref)
    est = Path(args.est)
    out = Path(args.out)
    for flag, source in (("--ref", ref), ("--est", est)):
        if _aliases(out, source):
            print(f"error: --out {out} is the same file as {flag} {source}", file=sys.stderr)
            return 2
    try:
        result = evaluate(
            ref,
            est,
            alignment=args.align,
            rpe_delta=args.rpe_delta,
            rpe_unit=args.rpe_unit,
            ref_label=args.ref,
            est_label=args.est,
        )
    except TrajectoryError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except EvoError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
