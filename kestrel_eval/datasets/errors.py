"""Failures a caller can fix (bad arguments, checksums, archives)."""


class DatasetError(Exception):
    """Expected failure of a dataset tool."""


class ManifestError(DatasetError):
    """The manifest is missing or does not match the schema."""


class UnknownSequence(DatasetError):
    """The sequence name is not in the manifest."""


class ChecksumMismatch(DatasetError):
    """An archive's SHA-256 does not match the manifest."""
