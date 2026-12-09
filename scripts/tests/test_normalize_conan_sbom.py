"""CycloneDX post-processing for the Conan cyclone_1.6 deployer."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "scripts" / "normalize_conan_sbom.py"


def _load():
    spec = importlib.util.spec_from_file_location("normalize_conan_sbom", MODULE)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_purl_gains_recipe_revision_and_keeps_license() -> None:
    module = _load()
    doc = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "components": [
            {
                "name": "eigen",
                "version": "3.4.0",
                "purl": "pkg:conan/eigen@3.4.0",
                "bom-ref": "pkg:conan/eigen@3.4.0?rrev=abc123",
                "licenses": [{"license": {"id": "MPL-2.0"}}],
            }
        ],
    }
    out = module.normalize(json.loads(json.dumps(doc)))
    component = out["components"][0]
    assert component["purl"] == "pkg:conan/eigen@3.4.0?rrev=abc123"
    assert {"name": "conan:recipe_revision", "value": "abc123"} in component["properties"]
    assert component["licenses"] == [{"license": {"id": "MPL-2.0"}}]


def test_rejects_spec_below_1_5() -> None:
    module = _load()
    try:
        module.normalize({"bomFormat": "CycloneDX", "specVersion": "1.4", "components": [{"name": "a", "version": "1"}]})
    except ValueError as exc:
        assert "1.4" in str(exc)
    else:
        raise AssertionError("expected ValueError")
