#!/usr/bin/env python3
"""Copy the Conan recipe revision onto each component purl (V0-11).

Conan 2.34's cyclone_1.6 deployer puts ``rrev`` on ``bom-ref`` and leaves
``purl`` as ``pkg:conan/<name>@<version>``. Licenses stay as the deployer
emitted them.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path


def normalize(doc: dict) -> dict:
    if doc.get("bomFormat") != "CycloneDX":
        raise ValueError(f"bomFormat must be CycloneDX, got {doc.get('bomFormat')!r}")
    spec = str(doc.get("specVersion") or "")
    parts = spec.split(".")
    if len(parts) < 2 or not all(part.isdigit() for part in parts[:2]):
        raise ValueError(f"specVersion must be 1.5 or newer, got {spec!r}")
    if (int(parts[0]), int(parts[1])) < (1, 5):
        raise ValueError(f"specVersion must be 1.5 or newer, got {spec}")
    components = doc.get("components") or []
    if not components:
        raise ValueError("SBOM has no components")
    for component in components:
        name = component.get("name")
        version = component.get("version")
        if not name or not version:
            raise ValueError(f"component missing name or version: {component!r}")
        bom_ref = str(component.get("bom-ref") or "")
        purl = str(component.get("purl") or "")
        match = re.search(r"rrev=([^&]+)", bom_ref)
        if bom_ref.startswith("pkg:conan/") and match:
            component["purl"] = bom_ref
            revision = match.group(1)
            properties = component.setdefault("properties", [])
            if not any(
                isinstance(item, dict) and item.get("name") == "conan:recipe_revision"
                for item in properties
            ):
                properties.append({"name": "conan:recipe_revision", "value": revision})
        elif not purl.startswith("pkg:conan/"):
            raise ValueError(f"{name}: purl {purl!r} is not pkg:conan/")
    return doc


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        print("usage: normalize_conan_sbom.py <src> <dest>", file=sys.stderr)
        return 2
    src, dest = Path(args[0]), Path(args[1])
    doc = normalize(json.loads(src.read_text(encoding="utf-8")))
    dest.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {dest} ({len(doc['components'])} components, spec {doc['specVersion']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
