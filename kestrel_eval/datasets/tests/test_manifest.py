from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from datasets.errors import ManifestError
from datasets.manifest_lib import DEFAULT_MANIFEST, load_manifest

_SHA = re.compile(r"[0-9a-f]{64}")


def test_shipped_manifest_schema():
    manifest = load_manifest(DEFAULT_MANIFEST)
    assert set(manifest.sequences) == {"MH_01_easy", "V1_01_easy", "dataset-room1_512_16"}
    assert manifest.sequences["MH_01_easy"].archive == "machine_hall"
    assert manifest.sequences["MH_01_easy"].member == "MH_01_easy"
    assert manifest.sequences["V1_01_easy"].archive == "vicon_room1"
    assert manifest.sequences["V1_01_easy"].member == "V1_01_easy"
    assert manifest.sequences["dataset-room1_512_16"].archive == "tumvi_room1_512_16"
    assert manifest.sequences["dataset-room1_512_16"].member == "dataset-room1_512_16"

    hall = manifest.archives["machine_hall"]
    room = manifest.archives["vicon_room1"]
    tum = manifest.archives["tumvi_room1_512_16"]
    assert hall.filename == "machine_hall.zip"
    assert hall.size_bytes == 12_683_729_426
    assert hall.url.startswith(
        "https://www.research-collection.ethz.ch/server/api/core/bitstreams/"
    )
    assert room.filename == "vicon_room1.zip"
    assert room.size_bytes == 6_042_263_426
    assert tum.filename == "dataset-room1_512_16.tar"
    assert tum.size_bytes == 1_707_110_400
    assert tum.url == (
        "https://vision.in.tum.de/tumvi/exported/euroc/512_16/dataset-room1_512_16.tar"
    )
    # Publisher MD5 values, not hashes we computed. SHA-256 stays null until a real download.
    assert hall.md5_published == "363f5c2502b469cdd97ef85997714806"
    assert room.md5_published == "5ce06b405827e453a82523d3ca9c2fd0"
    assert tum.md5_published == "51d2b8d93ee4ada47ec0b2d10115dcf8"
    assert hall.sha256 is None
    assert room.sha256 is None
    assert tum.sha256 is None or _SHA.fullmatch(tum.sha256)


def test_unknown_key_and_bad_archive_ref(tmp_path: Path):
    path = tmp_path / "manifest.yaml"
    path.write_text(
        """
archives:
  only:
    url: https://example.test/only.zip
    filename: only.zip
    size_bytes: 4
    sha256: null
sequences:
  seq:
    archive: missing
    member: seq
""",
        encoding="utf-8",
    )
    with pytest.raises(ManifestError, match="is unknown"):
        load_manifest(path)

    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    loaded["sequences"]["seq"]["archive"] = "only"
    loaded["notes"] = "nope"
    path.write_text(yaml.safe_dump(loaded), encoding="utf-8")
    with pytest.raises(ManifestError, match="unknown keys"):
        load_manifest(path)


def test_sha256_must_be_hex_or_null(tmp_path: Path):
    path = tmp_path / "manifest.yaml"
    path.write_text(
        """
archives:
  only:
    url: https://example.test/only.zip
    filename: only.zip
    size_bytes: 4
    sha256: "abcd"
sequences:
  seq:
    archive: only
    member: seq
""",
        encoding="utf-8",
    )
    with pytest.raises(ManifestError, match="sha256"):
        load_manifest(path)
