from __future__ import annotations

import hashlib
import shutil
import tarfile
from http.server import BaseHTTPRequestHandler, SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest

from datasets.download import download_file, download_sequence, extract_member, sha256_file
from datasets.errors import ChecksumMismatch, DatasetError, UnknownSequence
from datasets.manifest_lib import load_manifest
from datasets.paths import sequence_dir
from tests.conftest import write_asl, write_room_zip


def _manifest(path: Path, *, archive: Path, sha256: str | None, sequences: dict[str, str]) -> Path:
    sha = "null" if sha256 is None else f'"{sha256}"'
    sequence_yaml = "\n".join(
        f"  {name}:\n    archive: room\n    member: {member}" for name, member in sequences.items()
    )
    target = path / "manifest.yaml"
    target.write_text(
        f"""
archives:
  room:
    url: http://127.0.0.1:1/not-used
    filename: {archive.name}
    size_bytes: {archive.stat().st_size}
    sha256: {sha}
sequences:
{sequence_yaml}
""",
        encoding="utf-8",
    )
    return target


def test_from_archive_extracts_only_requested_member(tmp_path: Path):
    keep = write_asl(tmp_path / "src" / "MH_01_easy", marker="keep")
    write_asl(tmp_path / "src" / "MH_02_easy", marker="drop")
    archive = write_room_zip(
        tmp_path / "room.zip",
        {"MH_01_easy": keep.root, "MH_02_easy": tmp_path / "src" / "MH_02_easy"},
    )
    manifest = _manifest(
        tmp_path,
        archive=archive,
        sha256=sha256_file(archive),
        sequences={"MH_01_easy": "MH_01_easy", "MH_02_easy": "MH_02_easy"},
    )
    data = tmp_path / "data"
    extracted = download_sequence(
        "MH_01_easy",
        manifest_path=manifest,
        data_dir=data,
        from_archive=archive,
    )
    assert (extracted / "mav0" / "cam0" / "data.csv").is_file()
    text = (extracted / "mav0" / "cam0" / "sensor.yaml").read_text(encoding="utf-8")
    assert "keep-cam0" in text
    assert "drop" not in text
    assert not (extracted / "MH_02_easy").exists()
    cached = data / "archives" / "room.zip"
    assert cached.is_file()
    assert sha256_file(cached) == sha256_file(archive)

    other = download_sequence("MH_02_easy", manifest_path=manifest, data_dir=data)
    assert "drop-cam0" in (other / "mav0" / "cam0" / "sensor.yaml").read_text(encoding="utf-8")
    again = download_sequence(
        "MH_01_easy",
        manifest_path=manifest,
        data_dir=data,
        from_archive=archive,
    )
    assert again == extracted


def test_checksum_mismatch_leaves_user_archive(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    fixture = write_asl(tmp_path / "src")
    archive = write_room_zip(tmp_path / "room.zip", {"MH_01_easy": fixture.root})
    manifest = _manifest(
        tmp_path,
        archive=archive,
        sha256="0" * 64,
        sequences={"MH_01_easy": "MH_01_easy"},
    )
    with pytest.raises(ChecksumMismatch, match="sha256"):
        download_sequence(
            "MH_01_easy",
            manifest_path=manifest,
            data_dir=tmp_path / "data",
            from_archive=archive,
        )
    assert archive.is_file()
    assert not (tmp_path / "data" / "archives" / "room.zip").exists()
    assert capsys.readouterr().err == ""


def test_cached_mismatch_does_not_download(tmp_path: Path):
    payload = b"abcdef" * 8
    other = b"0123456789ab" * 4
    assert len(other) == len(payload)
    archive = tmp_path / "room.zip"
    archive.write_bytes(payload)
    digest = hashlib.sha256(other).hexdigest()
    manifest = _manifest(
        tmp_path,
        archive=archive,
        sha256=digest,
        sequences={"MH_01_easy": "MH_01_easy"},
    )
    cache = tmp_path / "data" / "archives"
    cache.mkdir(parents=True)
    cached = cache / archive.name
    cached.write_bytes(payload)
    with pytest.raises(ChecksumMismatch, match="sha256"):
        download_sequence("MH_01_easy", manifest_path=manifest, data_dir=tmp_path / "data")
    assert not cached.exists()
    assert (cache / f"{archive.name}.sha256-mismatch").is_file()


def test_null_sha256_warns(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    fixture = write_asl(tmp_path / "src")
    archive = write_room_zip(tmp_path / "room.zip", {"MH_01_easy": fixture.root})
    manifest = _manifest(
        tmp_path,
        archive=archive,
        sha256=None,
        sequences={"MH_01_easy": "MH_01_easy"},
    )
    download_sequence(
        "MH_01_easy",
        manifest_path=manifest,
        data_dir=tmp_path / "data",
        from_archive=archive,
    )
    assert "unverified archive checksum" in capsys.readouterr().err


def test_from_dir_symlinks_asl_root(tmp_path: Path):
    fixture = write_asl(tmp_path / "already")
    manifest = load_manifest()
    dest = download_sequence(
        "MH_01_easy",
        manifest=manifest,
        data_dir=tmp_path / "data",
        from_dir=fixture.root,
    )
    assert dest.is_symlink()
    assert dest.resolve() == fixture.root.resolve()
    assert download_sequence(
        "MH_01_easy",
        manifest=manifest,
        data_dir=tmp_path / "data",
        from_dir=fixture.root,
    ) == dest


def test_from_dir_rejects_a_different_existing_tree(tmp_path: Path):
    first = write_asl(tmp_path / "first", marker="first")
    second = write_asl(tmp_path / "second", marker="second")
    manifest = load_manifest()
    data = (tmp_path / "data").resolve()
    dest = sequence_dir(data, "MH_01_easy")
    dest.parent.mkdir(parents=True)
    shutil.copytree(first.root, dest)
    assert (
        download_sequence("MH_01_easy", manifest=manifest, data_dir=data, from_dir=dest) == dest
    )
    with pytest.raises(DatasetError, match="already exists and is not"):
        download_sequence(
            "MH_01_easy",
            manifest=manifest,
            data_dir=data,
            from_dir=second.root,
        )
    sensor = (dest / "mav0" / "cam0" / "sensor.yaml").read_text(encoding="utf-8")
    assert "first-cam0" in sensor
    assert "second-cam0" not in sensor


def test_tar_rooted_at_mav0(tmp_path: Path):
    fixture = write_asl(tmp_path / "src")
    archive = tmp_path / "dataset-room1_512_16.tar"
    with tarfile.open(archive, "w") as tar:
        for file in sorted(fixture.root.rglob("*")):
            if file.is_file():
                relative = file.relative_to(fixture.root).as_posix()
                tar.add(file, arcname=relative)
    manifest = _manifest(
        tmp_path,
        archive=archive,
        sha256=sha256_file(archive),
        sequences={"dataset-room1_512_16": "dataset-room1_512_16"},
    )
    extracted = download_sequence(
        "dataset-room1_512_16",
        manifest_path=manifest,
        data_dir=tmp_path / "data",
        from_archive=archive,
    )
    assert (extracted / "mav0" / "imu0" / "data.csv").is_file()


def test_internal_symlink_is_kept_and_escape_is_rejected(tmp_path: Path):
    payload = tmp_path / "data.csv"
    payload.write_text("#timestamp [ns],filename\n1,a.png\n", encoding="utf-8")
    kept = tmp_path / "kept.tar"
    with tarfile.open(kept, "w") as tar:
        tar.add(payload, arcname="seq/mav0/cam0/data.csv")
        info = tarfile.TarInfo(name="seq/dso/cam0/images")
        info.type = tarfile.SYMTYPE
        info.linkname = "../../mav0/cam0"
        tar.addfile(info)
    dest = tmp_path / "kept"
    extract_member(kept, "seq", dest)
    link = dest / "dso" / "cam0" / "images"
    assert link.is_symlink()
    assert link.resolve() == (dest / "mav0" / "cam0").resolve()

    escaped = tmp_path / "escaped.tar"
    with tarfile.open(escaped, "w") as tar:
        tar.add(payload, arcname="seq/mav0/cam0/data.csv")
        info = tarfile.TarInfo(name="seq/dso/cam0/images")
        info.type = tarfile.SYMTYPE
        info.linkname = "../../../../../../tmp/outside"
        tar.addfile(info)
    with pytest.raises(DatasetError, match="escapes"):
        extract_member(escaped, "seq", tmp_path / "escaped")
    assert not (tmp_path / "escaped").exists()
    assert not (tmp_path / "escaped.partial").exists()


def test_chained_symlink_escape_is_rejected(tmp_path: Path):
    # The first link resolves inside the tree until the second link exists.
    payload = tmp_path / "data.csv"
    payload.write_text("#timestamp [ns],filename\n1,a.png\n", encoding="utf-8")
    archive = tmp_path / "chained.tar"
    with tarfile.open(archive, "w") as tar:
        tar.add(payload, arcname="seq/mav0/cam0/data.csv")
        first = tarfile.TarInfo(name="seq/mav0/cam0/sensor.yaml")
        first.type = tarfile.SYMTYPE
        first.linkname = "../../a/b/c/../../../secret.txt"
        tar.addfile(first)
        second = tarfile.TarInfo(name="seq/a/b/c")
        second.type = tarfile.SYMTYPE
        second.linkname = "../.."
        tar.addfile(second)
    dest = tmp_path / "chained"
    with pytest.raises(DatasetError, match="escapes"):
        extract_member(archive, "seq", dest)
    assert not dest.exists()
    assert not dest.with_name(dest.name + ".partial").exists()


def test_missing_member_names_top_level(tmp_path: Path):
    left = write_asl(tmp_path / "a", marker="a")
    right = write_asl(tmp_path / "b", marker="b")
    archive = write_room_zip(
        tmp_path / "room.zip",
        {"MH_01_easy": left.root, "MH_02_easy": right.root},
    )
    manifest = _manifest(
        tmp_path,
        archive=archive,
        sha256=sha256_file(archive),
        sequences={"nope": "not_in_the_zip"},
    )
    with pytest.raises(DatasetError, match="MH_01_easy"):
        download_sequence(
            "nope",
            manifest_path=manifest,
            data_dir=tmp_path / "data",
            from_archive=archive,
        )
    assert not (tmp_path / "data" / "sequences" / "nope").exists()


def test_unknown_sequence():
    with pytest.raises(UnknownSequence, match="unknown sequence"):
        download_sequence("no-such-sequence", data_dir=Path("/tmp"))


def test_download_resumes_partial_and_ignores_range(tmp_path: Path):
    payload = b"abcdefghijklmnopqrstuvwxyz" * 50
    served = tmp_path / "www"
    served.mkdir()
    (served / "blob.bin").write_bytes(payload)
    resume_dest = tmp_path / "resumed.bin"
    partial = tmp_path / "resumed.bin.partial"
    partial.write_bytes(payload[:100])

    class Quiet(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(served), **kwargs)

        def log_message(self, format: str, *args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    try:
        download_file(
            f"http://127.0.0.1:{port}/blob.bin",
            resume_dest,
            size_bytes=len(payload),
        )
        assert resume_dest.read_bytes() == payload

        class IgnoreRange(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                body = payload
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:
                return

        server2 = ThreadingHTTPServer(("127.0.0.1", 0), IgnoreRange)
        thread2 = Thread(target=server2.serve_forever, daemon=True)
        thread2.start()
        try:
            dest = tmp_path / "restarted.bin"
            (tmp_path / "restarted.bin.partial").write_bytes(b"STALE")
            download_file(
                f"http://127.0.0.1:{server2.server_address[1]}/blob.bin",
                dest,
                size_bytes=len(payload),
            )
            assert dest.read_bytes() == payload
        finally:
            server2.shutdown()
            thread2.join(timeout=2)
    finally:
        server.shutdown()
        thread.join(timeout=2)
