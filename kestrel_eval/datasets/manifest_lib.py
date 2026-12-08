"""Load and check the archives/sequences manifest."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from datasets.errors import ManifestError, UnknownSequence

_SHA256 = re.compile(r"[0-9a-fA-F]{64}")
_MD5 = re.compile(r"[0-9a-fA-F]{32}")
_ARCHIVE_KEYS = frozenset({"url", "filename", "size_bytes", "sha256", "md5_published"})
_SEQUENCE_KEYS = frozenset({"archive", "member"})
_TOP_KEYS = frozenset({"archives", "sequences"})

DEFAULT_MANIFEST = Path(__file__).resolve().parent / "manifest.yaml"


@dataclass(frozen=True)
class Archive:
    name: str
    url: str
    filename: str
    size_bytes: int
    sha256: str | None
    md5_published: str | None


@dataclass(frozen=True)
class Sequence:
    name: str
    archive: str
    member: str


@dataclass(frozen=True)
class Manifest:
    archives: dict[str, Archive]
    sequences: dict[str, Sequence]

    def sequence(self, name: str) -> Sequence:
        try:
            return self.sequences[name]
        except KeyError as exc:
            known = ", ".join(sorted(self.sequences))
            raise UnknownSequence(f"unknown sequence {name!r}; known: {known}") from exc

    def archive_for(self, sequence: Sequence) -> Archive:
        try:
            return self.archives[sequence.archive]
        except KeyError as exc:
            raise ManifestError(
                f"sequence {sequence.name!r} references unknown archive {sequence.archive!r}"
            ) from exc


def load_manifest(path: Path | None = None) -> Manifest:
    manifest_path = DEFAULT_MANIFEST if path is None else Path(path)
    if not manifest_path.is_file():
        raise ManifestError(f"manifest not found: {manifest_path}")
    loaded = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ManifestError(f"{manifest_path}: manifest must be a mapping")
    extra = set(loaded) - _TOP_KEYS
    if extra:
        raise ManifestError(f"{manifest_path}: unknown keys {sorted(extra)}")
    if "archives" not in loaded or "sequences" not in loaded:
        raise ManifestError(f"{manifest_path}: need archives and sequences")
    archives = _archives(loaded["archives"], manifest_path)
    sequences = _sequences(loaded["sequences"], archives, manifest_path)
    return Manifest(archives=archives, sequences=sequences)


def _archives(raw: object, path: Path) -> dict[str, Archive]:
    if not isinstance(raw, dict) or not raw:
        raise ManifestError(f"{path}: archives must be a non-empty mapping")
    found: dict[str, Archive] = {}
    for name, body in raw.items():
        entry_name = _plain_name(name, "archive", path)
        if not isinstance(body, dict):
            raise ManifestError(f"{path}: archive {entry_name} must be a mapping")
        extra = set(body) - _ARCHIVE_KEYS
        if extra:
            raise ManifestError(f"{path}: archive {entry_name} has unknown keys {sorted(extra)}")
        for key in ("url", "filename", "size_bytes", "sha256"):
            if key not in body:
                raise ManifestError(f"{path}: archive {entry_name} missing {key}")
        url = body["url"]
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            raise ManifestError(f"{path}: archive {entry_name} url must be http(s)")
        filename = body["filename"]
        if (
            not isinstance(filename, str)
            or "/" in filename
            or "\\" in filename
            or filename.startswith(".")
        ):
            raise ManifestError(f"{path}: archive {entry_name} filename is not a base name")
        size = body["size_bytes"]
        if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
            raise ManifestError(f"{path}: archive {entry_name} size_bytes must be a positive int")
        found[entry_name] = Archive(
            name=entry_name,
            url=url,
            filename=filename,
            size_bytes=size,
            sha256=_sha256(body["sha256"], entry_name, path),
            md5_published=_md5(body.get("md5_published"), entry_name, path),
        )
    return found


def _sequences(raw: object, archives: dict[str, Archive], path: Path) -> dict[str, Sequence]:
    if not isinstance(raw, dict) or not raw:
        raise ManifestError(f"{path}: sequences must be a non-empty mapping")
    found: dict[str, Sequence] = {}
    for name, body in raw.items():
        entry_name = _plain_name(name, "sequence", path)
        if not isinstance(body, dict):
            raise ManifestError(f"{path}: sequence {entry_name} must be a mapping")
        extra = set(body) - _SEQUENCE_KEYS
        if extra:
            raise ManifestError(f"{path}: sequence {entry_name} has unknown keys {sorted(extra)}")
        archive = body.get("archive")
        member = body.get("member")
        if not isinstance(archive, str) or archive not in archives:
            raise ManifestError(f"{path}: sequence {entry_name} archive {archive!r} is unknown")
        if (
            not isinstance(member, str)
            or not member
            or member in (".", "..")
            or ".." in member.split("/")
        ):
            raise ManifestError(f"{path}: sequence {entry_name} member path is invalid")
        found[entry_name] = Sequence(name=entry_name, archive=archive, member=member)
    return found


def _plain_name(name: object, kind: str, path: Path) -> str:
    if not isinstance(name, str) or not name or name in (".", "..") or "/" in name or "\\" in name:
        raise ManifestError(f"{path}: invalid {kind} name {name!r}")
    return name


def _sha256(value: object, archive: str, path: Path) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or _SHA256.fullmatch(value) is None:
        raise ManifestError(f"{path}: archive {archive} sha256 must be 64 hex chars or null")
    return value.lower()


def _md5(value: object, archive: str, path: Path) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or _MD5.fullmatch(value) is None:
        raise ManifestError(
            f"{path}: archive {archive} md5_published must be 32 hex chars or omitted"
        )
    return value.lower()
