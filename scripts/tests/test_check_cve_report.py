"""Policy over Grype JSON: Critical with a fix fails; High warns only."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check-cve-report"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _allow(tmp: Path, expires: str, vuln_id: str = "CVE-2024-0001", package: str = "libfoo") -> Path:
    path = tmp / "vuln-allowlist.yaml"
    path.write_text(
        "\n".join(
            [
                "entries:",
                f"  - id: {vuln_id}",
                f"    package: {package}",
                "    reason: accepted until the image is rebuilt",
                "    owner: Lorenzo Caprari",
                f"    expires: {expires}",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return path


def _empty(tmp: Path) -> Path:
    path = tmp / "vuln-allowlist.yaml"
    path.write_text("entries: []\n", encoding="utf-8")
    return path


def _run(tmp: Path, grype: Path, allowlist: Path, today: str = "2026-12-09") -> subprocess.CompletedProcess[str]:
    summary = tmp / "summary.md"
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--allowlist",
            str(allowlist),
            "--grype",
            str(grype),
            "--summary",
            str(summary),
            "--today",
            today,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    result.summary = summary.read_text(encoding="utf-8") if summary.is_file() else ""  # type: ignore[attr-defined]
    return result


def test_critical_with_fix_fails(tmp_path: Path) -> None:
    result = _run(tmp_path, FIXTURES / "grype-critical-fix.json", _empty(tmp_path))
    assert result.returncode == 1
    assert "CVE-2024-0001" in result.stderr
    assert "Critical" in result.summary


def test_critical_without_fix_passes(tmp_path: Path) -> None:
    result = _run(tmp_path, FIXTURES / "grype-critical-nofix.json", _empty(tmp_path))
    assert result.returncode == 0, result.stderr
    assert "CVE-2024-0002" in result.summary


def test_allowed_critical_passes(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        FIXTURES / "grype-critical-fix.json",
        _allow(tmp_path, "2027-03-09"),
    )
    assert result.returncode == 0, result.stderr
    assert "allow-list" in result.summary.lower() or "allowlist" in result.summary.lower()


def test_expired_allow_does_not_cover_critical(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        FIXTURES / "grype-critical-fix.json",
        _allow(tmp_path, "2026-12-01"),
        today="2026-12-09",
    )
    assert result.returncode == 1
    assert "CVE-2024-0001" in result.stderr


def test_high_only_warns(tmp_path: Path) -> None:
    result = _run(tmp_path, FIXTURES / "grype-high.json", _empty(tmp_path))
    assert result.returncode == 0, result.stderr
    assert "CVE-2024-0003" in result.summary
    assert "High" in result.summary
