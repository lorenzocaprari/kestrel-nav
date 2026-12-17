"""Restricted parser for security/vuln-allowlist.yaml.

The file is a mapping with one key, `entries`, either `[]` or a list of
flat mappings. Values are scalars. Double quotes are optional.
"""

from __future__ import annotations

from datetime import date

REQUIRED = ("id", "package", "reason", "owner", "expires")


def parse_allowlist(text: str) -> list[dict[str, str]]:
    lines = [raw for raw in text.splitlines() if raw.strip() and not raw.lstrip().startswith("#")]
    if not lines:
        raise ValueError("missing entries")
    first = lines[0].strip()
    if first == "entries: []":
        if len(lines) != 1:
            raise ValueError("trailing content after entries: []")
        return []
    if first != "entries:":
        raise ValueError("expected 'entries:'")

    entries: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    for raw in lines[1:]:
        if raw.startswith("  - "):
            if current is not None:
                entries.append(current)
            current = {}
            key, value = _split_field(raw[4:])
            current[key] = value
        elif raw.startswith("    ") and current is not None:
            key, value = _split_field(raw.strip())
            if key in current:
                raise ValueError(f"duplicate field {key}")
            current[key] = value
        else:
            raise ValueError(f"unexpected line: {raw!r}")
    if current is not None:
        entries.append(current)
    return entries


def _split_field(text: str) -> tuple[str, str]:
    if ":" not in text:
        raise ValueError(f"expected key: value, got {text!r}")
    key, rest = text.split(":", 1)
    key = key.strip()
    value = _unquote(rest.strip())
    if not key:
        raise ValueError("empty field name")
    return key, value


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
        return value[1:-1].replace('\\"', '"')
    return value


def schema_failures(entries: list[dict[str, str]], today: date) -> list[str]:
    failures: list[str] = []
    for index, entry in enumerate(entries, start=1):
        label = entry.get("id") or f"entry {index}"
        for field in REQUIRED:
            if field not in entry or entry[field].strip() == "":
                failures.append(f"{label}: missing {field}")
        expires = entry.get("expires", "")
        if "expires" in entry and entry["expires"].strip():
            try:
                expiry = date.fromisoformat(entry["expires"])
            except ValueError:
                failures.append(f"{label}: expires must be YYYY-MM-DD, got {expires}")
            else:
                if expiry < today:
                    failures.append(f"{label}: expired on {entry['expires']}")
    return failures


def active_entries(entries: list[dict[str, str]], today: date) -> list[dict[str, str]]:
    active: list[dict[str, str]] = []
    for entry in entries:
        try:
            expiry = date.fromisoformat(entry.get("expires", ""))
        except ValueError:
            continue
        if expiry >= today and all(entry.get(field, "").strip() for field in REQUIRED):
            active.append(entry)
    return active
