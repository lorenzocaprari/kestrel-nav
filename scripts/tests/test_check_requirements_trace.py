"""Trace checks for requirements.txt against Catch2 tags."""

from __future__ import annotations

import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check-requirements-trace"

TEST_SOURCE = """
#include <catch2/catch_test_macros.hpp>

TEST_CASE("alpha works", "[core][alpha]")
{
    REQUIRE(true);
}

TEST_CASE("beta works",
          "[core][beta]")
{
    REQUIRE(true);
}
"""


def _run(tmp: Path, requirements: str) -> subprocess.CompletedProcess[str]:
    test_dir = tmp / "kestrel_core" / "test"
    test_dir.mkdir(parents=True, exist_ok=True)
    (test_dir / "sample_test.cpp").write_text(TEST_SOURCE, encoding="utf-8")
    req = tmp / "requirements.txt"
    req.write_text(textwrap.dedent(requirements), encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_pass(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        """
        # comment
        REQ-CORE-1: alpha behaves. | tests: [alpha]
        REQ-CORE-2: beta behaves. | tests: [alpha], [beta]
        """,
    )
    assert result.returncode == 0, result.stderr
    assert "REQ-CORE-1" in result.stdout
    assert "REQ-CORE-2" in result.stdout


def test_unreferenced_tag_is_information_only(tmp_path: Path) -> None:
    result = _run(tmp_path, "REQ-CORE-1: alpha behaves. | tests: [alpha]\n")
    assert result.returncode == 0, result.stderr
    assert "[beta]" in result.stdout


def test_missing_test_fails(tmp_path: Path) -> None:
    result = _run(tmp_path, "REQ-CORE-1: alpha behaves. | tests:\n")
    assert result.returncode == 1
    assert "REQ-CORE-1: no test reference" in result.stderr


def test_unknown_tag_fails(tmp_path: Path) -> None:
    result = _run(tmp_path, "REQ-CORE-1: alpha behaves. | tests: [gamma]\n")
    assert result.returncode == 1
    assert "[gamma]" in result.stderr


def test_malformed_line_fails(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        """
        REQ-CORE-1: alpha behaves. | tests: [alpha]
        REQ-CORE-2 no colon and no tests
        """,
    )
    assert result.returncode == 1
    assert "malformed line" in result.stderr


def test_bad_id_fails(tmp_path: Path) -> None:
    result = _run(tmp_path, "REQ-core-1: alpha behaves. | tests: [alpha]\n")
    assert result.returncode == 1
    assert "malformed line" in result.stderr


def test_bare_tag_without_brackets_fails(tmp_path: Path) -> None:
    result = _run(tmp_path, "REQ-CORE-1: alpha behaves. | tests: alpha\n")
    assert result.returncode == 1
    assert "malformed test tag" in result.stderr


def test_duplicate_id_fails(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        """
        REQ-CORE-1: alpha behaves. | tests: [alpha]
        REQ-CORE-1: beta behaves. | tests: [beta]
        """,
    )
    assert result.returncode == 1
    assert "duplicate id REQ-CORE-1" in result.stderr


def test_repository_requirements_pass() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPT)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
