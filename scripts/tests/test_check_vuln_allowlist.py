"""Expiry and schema checks for security/vuln-allowlist.yaml."""

from __future__ import annotations

import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check-vuln-allowlist"


def _run(allowlist: Path, today: str = "2026-12-09") -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(allowlist), "--today", today],
        capture_output=True,
        text=True,
        check=False,
    )


def _write(tmp: Path, body: str) -> Path:
    path = tmp / "vuln-allowlist.yaml"
    path.write_text(textwrap.dedent(body), encoding="utf-8")
    return path


def test_empty_allowlist_passes(tmp_path: Path) -> None:
    result = _run(_write(tmp_path, "entries: []\n"))
    assert result.returncode == 0, result.stderr


def test_valid_entry_passes(tmp_path: Path) -> None:
    result = _run(
        _write(
            tmp_path,
            """
            entries:
              - id: CVE-2024-0001
                package: libfoo
                reason: upstream has no rebuild in the pinned image yet
                owner: Lorenzo Caprari
                expires: 2027-03-09
            """,
        )
    )
    assert result.returncode == 0, result.stderr


def test_missing_field_fails(tmp_path: Path) -> None:
    result = _run(
        _write(
            tmp_path,
            """
            entries:
              - id: CVE-2024-0001
                package: libfoo
                reason: waiting on a rebuild
                owner: Lorenzo Caprari
            """,
        )
    )
    assert result.returncode == 1
    assert "expires" in result.stderr


def test_bad_date_fails(tmp_path: Path) -> None:
    result = _run(
        _write(
            tmp_path,
            """
            entries:
              - id: CVE-2024-0001
                package: libfoo
                reason: waiting on a rebuild
                owner: Lorenzo Caprari
                expires: 09-12-2026
            """,
        )
    )
    assert result.returncode == 1
    assert "expires" in result.stderr


def test_expired_entry_fails(tmp_path: Path) -> None:
    result = _run(
        _write(
            tmp_path,
            """
            entries:
              - id: CVE-2024-0001
                package: libfoo
                reason: waiting on a rebuild
                owner: Lorenzo Caprari
                expires: 2026-12-08
            """,
        ),
        today="2026-12-09",
    )
    assert result.returncode == 1
    assert "expired" in result.stderr


def test_expiry_on_today_passes(tmp_path: Path) -> None:
    result = _run(
        _write(
            tmp_path,
            """
            entries:
              - id: CVE-2024-0001
                package: libfoo
                reason: waiting on a rebuild
                owner: Lorenzo Caprari
                expires: 2026-12-09
            """,
        ),
        today="2026-12-09",
    )
    assert result.returncode == 0, result.stderr
