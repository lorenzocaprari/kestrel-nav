"""Smoke: every interface file from architecture/interfaces.md is present."""

from pathlib import Path

_MSG_DIR = Path(__file__).resolve().parents[1] / "msg"
_EXPECTED = {
    "KeyframeId.msg",
    "Keyframe.msg",
    "GraphUpdate.msg",
    "LoopClosure.msg",
    "KestrelStatus.msg",
}


def test_msg_files_match_interface_draft():
    present = {path.name for path in _MSG_DIR.glob("*.msg")}
    assert present == _EXPECTED
