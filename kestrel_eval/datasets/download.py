"""Download one manifest sequence and extract only that sequence's folder.

Checksums are archive-level SHA-256. A null sha256 is a warning, not a
guessed hash. ``--from-archive`` still verifies SHA-256 when the manifest
has one.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import stat
import sys
import tarfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

if __name__ == "__main__" and __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from datasets.errors import ChecksumMismatch, DatasetError
from datasets.manifest_lib import DEFAULT_MANIFEST, Archive, Manifest, load_manifest
from datasets.paths import archives_dir, resolve_data_dir, sequence_dir

_USER_AGENT = "kestrel-nav-datasets/0.1"
_CHUNK = 1024 * 1024


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(_CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_file(url: str, dest: Path, *, size_bytes: int | None, timeout: float = 120.0) -> None:
    """Download ``url`` to ``dest``, resuming a ``*.partial`` file when the server allows it."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_name(dest.name + ".partial")
    if dest.is_file():
        return
    if partial.exists() and size_bytes is not None:
        have = partial.stat().st_size
        if have > size_bytes:
            partial.unlink()
        elif have == size_bytes:
            partial.replace(dest)
            return
    existing = partial.stat().st_size if partial.is_file() else 0
    headers = {"User-Agent": _USER_AGENT}
    if existing:
        headers["Range"] = f"bytes={existing}-"
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = int(getattr(response, "status", response.getcode()))
            if existing and status == 200:
                mode = "wb"
            elif existing and status == 206:
                mode = "ab"
            elif not existing and status == 200:
                mode = "wb"
            else:
                raise DatasetError(f"unexpected HTTP {status} for {url}")
            with partial.open(mode) as out:
                shutil.copyfileobj(response, out, length=_CHUNK)
    except urllib.error.HTTPError as exc:
        raise DatasetError(f"download failed for {url}: HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise DatasetError(f"download failed for {url}: {exc.reason}") from exc
    if size_bytes is not None and partial.stat().st_size != size_bytes:
        raise DatasetError(
            f"{dest.name} is {partial.stat().st_size} bytes after download; "
            f"manifest size_bytes is {size_bytes}"
        )
    partial.replace(dest)


def extract_member(archive: Path, member: str, dest: Path) -> int:
    """Extract ``member`` (a path component) into ``dest``. Returns the file count.

    The tree is written to a sibling ``*.partial`` directory and renamed onto
    ``dest`` only after every symlink resolves inside it. An interrupt or a
    failed check removes the partial tree and leaves ``dest`` unpublished.
    A per-sequence tarball whose only top-level entry is ``mav0`` is extracted
    whole when ``member`` is not a directory inside it.
    """
    if dest.exists():
        raise DatasetError(f"{dest} already exists")
    staging = dest.with_name(dest.name + ".partial")
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    try:
        kind = _archive_kind(archive)
        entries = _list_entries(archive, kind)
        selected = _select(entries, member)
        if not selected:
            tops = sorted({_parts(name)[0] for name, _, _ in entries if _parts(name)})
            if tops == ["mav0"]:
                selected = [
                    (name, "/".join(_parts(name)), is_dir, is_link)
                    for name, is_dir, is_link in entries
                ]
            else:
                preview = ", ".join(tops[:12]) or "(empty)"
                raise DatasetError(
                    f"{archive.name} has no path component {member!r}. Top-level entries: {preview}"
                )
        written = _write_entries(archive, kind, selected, staging)
        if written == 0:
            raise DatasetError(f"{archive.name} member {member!r} contained no files")
        _assert_symlinks_contained(staging)
        staging.rename(dest)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return written


def download_sequence(
    sequence: str,
    *,
    manifest: Manifest | None = None,
    manifest_path: Path | None = None,
    data_dir: Path | None = None,
    from_archive: Path | None = None,
    from_dir: Path | None = None,
) -> Path:
    """Return the extracted ASL root for ``sequence`` (the directory that contains ``mav0``)."""
    if from_archive is not None and from_dir is not None:
        raise DatasetError("pass only one of --from-archive and --from-dir")
    loaded = manifest if manifest is not None else load_manifest(manifest_path)
    spec = loaded.sequence(sequence)
    root = resolve_data_dir(data_dir)
    dest = sequence_dir(root, spec.name)
    if from_dir is not None:
        return _link_from_dir(Path(from_dir), dest)
    if _looks_extracted(dest):
        return dest
    archive = loaded.archive_for(spec)
    cached = _prepare_archive(archive, archives_dir(root), from_archive=from_archive)
    extract_member(cached, spec.member, dest)
    if not _looks_extracted(dest):
        shutil.rmtree(dest, ignore_errors=True)
        raise DatasetError(f"extracted {dest} but mav0/cam0/data.csv is missing")
    return dest


def _prepare_archive(archive: Archive, cache_root: Path, *, from_archive: Path | None) -> Path:
    cached = cache_root / archive.filename
    if from_archive is not None:
        source = Path(from_archive)
        if not source.is_file():
            raise DatasetError(f"--from-archive is not a file: {source}")
        _check_size(source, archive)
        _verify(source, archive, own_cache=False)
        _place_in_cache(source, cached)
        return cached if cached.exists() else source
    if cached.is_file():
        _check_size(cached, archive)
        _verify(cached, archive, own_cache=True)
        return cached
    download_file(archive.url, cached, size_bytes=archive.size_bytes)
    _check_size(cached, archive)
    _verify(cached, archive, own_cache=True)
    return cached


def _check_size(path: Path, archive: Archive) -> None:
    size = path.stat().st_size
    if size != archive.size_bytes:
        raise DatasetError(
            f"{path.name} is {size} bytes; manifest size for {archive.name} is {archive.size_bytes}"
        )


def _verify(path: Path, archive: Archive, *, own_cache: bool) -> None:
    if archive.sha256 is None:
        print(
            f"warning: {archive.filename}: unverified archive checksum (manifest sha256 is null)",
            file=sys.stderr,
        )
        return
    digest = sha256_file(path)
    if digest == archive.sha256:
        return
    if own_cache:
        rejected = path.with_name(path.name + ".sha256-mismatch")
        path.replace(rejected)
        where = str(rejected)
    else:
        where = str(path)
    raise ChecksumMismatch(
        f"{archive.filename}: sha256 {digest} != manifest {archive.sha256} ({where})"
    )


def _place_in_cache(source: Path, dest: Path) -> None:
    if dest.exists():
        if dest.samefile(source) or sha256_file(dest) == sha256_file(source):
            return
        raise DatasetError(f"cache {dest} exists and differs from {source}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(source, dest)
    except OSError:
        dest.symlink_to(source.resolve())


def _link_from_dir(source: Path, dest: Path) -> Path:
    root = _asl_root(source)
    if dest.is_symlink():
        if dest.resolve() == root:
            return dest
        raise DatasetError(f"{dest} already points at {dest.resolve()}, not {root}")
    if dest.exists():
        if _looks_extracted(dest) and dest.resolve() == root:
            return dest
        if _looks_extracted(dest):
            raise DatasetError(
                f"{dest} already exists and is not {root}; remove it or pass that same folder"
            )
        raise DatasetError(f"{dest} exists and is not an ASL sequence; remove it and retry")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.symlink_to(root, target_is_directory=True)
    return dest


def _asl_root(path: Path) -> Path:
    candidate = path.expanduser().resolve()
    if _looks_extracted(candidate):
        return candidate
    if candidate.name == "mav0" and _looks_extracted(candidate.parent):
        return candidate.parent
    raise DatasetError(f"{path} is not an ASL folder (expected mav0/cam0/data.csv)")


def _looks_extracted(path: Path) -> bool:
    return (path / "mav0" / "cam0" / "data.csv").is_file()


def _archive_kind(path: Path) -> str:
    name = path.name.lower()
    if name.endswith(".zip"):
        return "zip"
    if name.endswith(".tar") or name.endswith(".tar.gz") or name.endswith(".tgz"):
        return "tar"
    raise DatasetError(f"unsupported archive type: {path.name}")


def _parts(name: str) -> tuple[str, ...]:
    normalized = name.replace("\\", "/").lstrip("/")
    parts: list[str] = []
    for part in normalized.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            raise DatasetError(f"archive entry escapes: {name}")
        parts.append(part)
    return tuple(parts)


def _select(
    entries: list[tuple[str, bool, bool]], member: str
) -> list[tuple[str, str, bool, bool]]:
    member_parts = _parts(member)
    if not member_parts:
        raise DatasetError("member path is empty")
    selected: list[tuple[str, str, bool, bool]] = []
    width = len(member_parts)
    for name, is_dir, is_link in entries:
        parts = _parts(name)
        for index in range(len(parts) - width + 1):
            if parts[index : index + width] == member_parts:
                rest = "/".join(parts[index + width :])
                if rest:
                    selected.append((name, rest, is_dir, is_link))
                break
    return selected


def _list_entries(path: Path, kind: str) -> list[tuple[str, bool, bool]]:
    if kind == "zip":
        with zipfile.ZipFile(path) as archive:
            found = []
            for info in archive.infolist():
                mode = info.external_attr >> 16
                found.append((info.filename, info.is_dir(), stat.S_ISLNK(mode)))
            return found
    with tarfile.open(path, mode="r:*") as archive:
        found = []
        for info in archive.getmembers():
            found.append((info.name, info.isdir(), info.issym() or info.islnk()))
        return found


def _write_entries(
    path: Path,
    kind: str,
    selected: list[tuple[str, str, bool, bool]],
    dest: Path,
) -> int:
    written = 0
    if kind == "zip":
        with zipfile.ZipFile(path) as archive:
            by_name = {info.filename: info for info in archive.infolist()}
            for name, rel, is_dir, is_link in selected:
                if is_link:
                    raise DatasetError(f"refusing symlink in zip archive: {name}")
                target = _safe_join(dest, rel)
                if is_dir:
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(by_name[name], "r") as src, target.open("wb") as out:
                    shutil.copyfileobj(src, out, length=_CHUNK)
                written += 1
        return written
    with tarfile.open(path, mode="r:*") as archive:
        by_name = {info.name: info for info in archive.getmembers()}
        for name, rel, is_dir, is_link in selected:
            member = by_name[name]
            if is_link:
                if not member.issym():
                    raise DatasetError(f"refusing hardlink in archive: {name}")
                # TUM-VI's dso/cam*/images entries point at mav0. Keep the link
                # only when the target stays inside the extract.
                _create_internal_symlink(dest, rel, member.linkname)
                continue
            target = _safe_join(dest, rel)
            if is_dir:
                target.mkdir(parents=True, exist_ok=True)
                continue
            if not member.isreg():
                raise DatasetError(f"refusing non-file archive entry: {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            reader = archive.extractfile(member)
            if reader is None:
                raise DatasetError(f"could not read {name} from {path.name}")
            with reader, target.open("wb") as out:
                shutil.copyfileobj(reader, out, length=_CHUNK)
            written += 1
    return written


def _assert_symlinks_contained(root: Path) -> None:
    """Reject a link that only escapes once a later link in the archive is created."""
    root_resolved = root.resolve()
    for path in root.rglob("*"):
        if not path.is_symlink():
            continue
        relative = path.relative_to(root).as_posix()
        try:
            resolved = path.resolve()
        except (OSError, RuntimeError) as exc:
            raise DatasetError(f"symlink {relative} cannot be resolved: {exc}") from exc
        if resolved != root_resolved and root_resolved not in resolved.parents:
            raise DatasetError(
                f"symlink {relative} -> {path.readlink()} escapes the extract (resolves to {resolved})"
            )


def _create_internal_symlink(root: Path, relative: str, linkname: str) -> None:
    if not linkname or linkname.startswith("/") or "\x00" in linkname:
        raise DatasetError(f"refusing absolute symlink {relative} -> {linkname}")
    link_path = _safe_join(root, relative)
    target = (link_path.parent / linkname).resolve()
    root_resolved = root.resolve()
    if target != root_resolved and root_resolved not in target.parents:
        raise DatasetError(f"symlink {relative} -> {linkname} escapes the extract")
    link_path.parent.mkdir(parents=True, exist_ok=True)
    if not link_path.exists() and not link_path.is_symlink():
        link_path.symlink_to(linkname)


def _safe_join(root: Path, relative: str) -> Path:
    target = (root / relative).resolve()
    root_resolved = root.resolve()
    if target != root_resolved and root_resolved not in target.parents:
        raise DatasetError(f"archive entry escapes destination: {relative}")
    return target


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Download and extract one dataset sequence.")
    parser.add_argument("sequence", help="sequence name from manifest.yaml")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--data-dir", type=Path, default=None, help="overrides $KESTREL_DATA_DIR")
    parser.add_argument(
        "--from-archive",
        type=Path,
        default=None,
        help="use this zip/tar instead of downloading",
    )
    parser.add_argument(
        "--from-dir",
        type=Path,
        default=None,
        help="use an already extracted ASL folder",
    )
    args = parser.parse_args(argv)
    try:
        path = download_sequence(
            args.sequence,
            manifest_path=args.manifest,
            data_dir=args.data_dir,
            from_archive=args.from_archive,
            from_dir=args.from_dir,
        )
    except DatasetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
