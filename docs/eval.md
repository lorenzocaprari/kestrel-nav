# Evaluation

`kestrel_eval/eval/run_evo.py` scores a pair of trajectories. It does not need ROS, and it is not installed into the ROS workspace or the dev image.

## Setup

Install [uv](https://docs.astral.sh/uv/). From the repo root:

```sh
uv sync --locked --project kestrel_eval
```

That creates `kestrel_eval/.venv` from `kestrel_eval/uv.lock` (Python 3.12). `uv sync --locked` fails if the lock file does not match `pyproject.toml`. The same environment runs the dataset tools (`docs/datasets.md`).

## Command

Inputs are TUM files: `timestamp tx ty tz qx qy qz qw`, one pose per line. Blank lines and `#` comments are ignored. Timestamps, translations, and quaternion components must be finite.

```sh
uv run --project kestrel_eval python kestrel_eval/eval/run_evo.py \
  --ref ref.tum \
  --est est.tum \
  --out result.json \
  --align se3 \
  --rpe-delta 1.0 \
  --rpe-unit m
```

`--align` is `se3` (default), `sim3`, or `none`. `se3` is Umeyama without scale (`evo` `-a`). `sim3` also corrects scale (`-a -s`). The same alignment is used for ATE and RPE. `--rpe-delta` defaults to `1.0` and `--rpe-unit` to `m` (also `f`, `d`, `r`).

Each evo process gets a temporary `HOME`. evo writes `~/.evo/settings.json` on first launch, and those settings would otherwise change the score.

The script checks both files before starting evo: at least one pose, strictly increasing timestamps, and a quaternion norm within `1e-6` of 1. The two files must share at least two identical timestamps. A failed check prints the reason and exits 2. If `evo_ape`, `evo_rpe`, or `evo` is missing from the uv environment, the script exits 1 and says so.

## JSON

Distances are metres (evo pose relation `trans_part`).

```json
{
  "evo_version": "1.38.1",
  "alignment": "se3",
  "ate": {"rmse": 0.0, "mean": 0.0, "median": 0.0, "std": 0.0, "min": 0.0, "max": 0.0},
  "rpe": {"rmse": 0.0, "mean": 0.0, "median": 0.0, "std": 0.0, "min": 0.0, "max": 0.0, "delta": 1.0, "unit": "m"},
  "n_matched": 500,
  "ref": "ref.tum",
  "est": "est.tum"
}
```

`ate` and `rpe` are the rmse, mean, median, std, min, and max from evo's `stats.json`. `rpe.delta` and `rpe.unit` are the arguments passed to `evo_rpe`. `n_matched` is the length of the ATE `error_array.npy` in that zip. `ref` and `est` are the paths given on the command line. `evo_version` is `evo pkg --version` with a leading `v` removed.

## evo stays a separate process

evo 1.38.1 is GPL-3.0. Importing it, or copying it into this tree, would make the combined work a derivative that has to be distributed under GPL-3.0. This repository is intended to be Apache-2.0. The wrapper only executes `evo_ape` and `evo_rpe` as other programs and reads the zip they write (`stats.json` and `error_array.npy`). It does not import the package.

`scripts/check-no-evo-import` fails CI if `import evo` or `from evo` appears anywhere outside `docs/`.
