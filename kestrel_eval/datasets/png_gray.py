"""Grayscale PNG codec for 8- and 16-bit images.

EuRoC and the TUM-VI euroc export store frames as grayscale PNG. Decoding
here keeps the tools on the standard library (no Pillow, no ROS).
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class PngError(ValueError):
    """The file is not a grayscale PNG we can decode."""


def read_gray_png(path: Path) -> tuple[int, int, int, bytes]:
    """Return width, height, bit depth, and row-major samples in PNG byte order.

    16-bit samples are big-endian, as in the PNG file.
    """
    return decode_gray_png(Path(path).read_bytes())


def decode_gray_png(data: bytes) -> tuple[int, int, int, bytes]:
    if not data.startswith(_SIGNATURE):
        raise PngError("not a PNG")
    offset = len(_SIGNATURE)
    width: int | None = None
    height = 0
    bit_depth = 0
    idat = bytearray()
    while offset + 8 <= len(data):
        (length,) = struct.unpack(">I", data[offset : offset + 4])
        offset += 4
        tag = data[offset : offset + 4]
        offset += 4
        chunk = data[offset : offset + length]
        offset += length
        if len(chunk) != length or offset + 4 > len(data):
            raise PngError("truncated PNG chunk")
        (crc,) = struct.unpack(">I", data[offset : offset + 4])
        offset += 4
        if crc != (zlib.crc32(tag + chunk) & 0xFFFFFFFF):
            raise PngError(f"bad CRC in PNG chunk {tag!r}")
        if tag == b"IHDR":
            if len(chunk) != 13:
                raise PngError("bad IHDR")
            width, height, bit_depth, color, compression, png_filter, interlace = struct.unpack(
                ">IIBBBBB", chunk
            )
            if color != 0:
                raise PngError(f"PNG color type {color} is not grayscale")
            if bit_depth not in (8, 16):
                raise PngError(f"PNG bit depth {bit_depth} is not 8 or 16")
            if compression != 0 or png_filter != 0:
                raise PngError("unsupported PNG compression or filter method")
            if interlace != 0:
                raise PngError("interlaced PNG is not supported")
        elif tag == b"IDAT":
            idat.extend(chunk)
        elif tag == b"IEND":
            break
    if width is None or height <= 0 or not idat:
        raise PngError("PNG is missing IHDR or IDAT")
    try:
        raw = zlib.decompress(bytes(idat))
    except zlib.error as exc:
        raise PngError(f"PNG inflate failed: {exc}") from exc
    bytes_per_pixel = 2 if bit_depth == 16 else 1
    stride = width * bytes_per_pixel
    if len(raw) != height * (stride + 1):
        raise PngError(f"PNG image data length {len(raw)} does not match {width}x{height}")
    return width, height, bit_depth, _unfilter(raw, height, stride, bytes_per_pixel)


def write_gray_png(
    path: Path, width: int, height: int, pixels: bytes, *, bit_depth: int = 8
) -> None:
    """Write a filter-None grayscale PNG. 16-bit ``pixels`` are big-endian."""
    if bit_depth not in (8, 16):
        raise PngError(f"PNG bit depth {bit_depth} is not 8 or 16")
    bytes_per_pixel = 2 if bit_depth == 16 else 1
    expected = width * height * bytes_per_pixel
    if width <= 0 or height <= 0 or len(pixels) != expected:
        raise PngError(f"pixel buffer is {len(pixels)} bytes, expected {expected}")
    stride = width * bytes_per_pixel
    raw = bytearray()
    for row in range(height):
        start = row * stride
        raw.append(0)
        raw.extend(pixels[start : start + stride])
    ihdr = struct.pack(">IIBBBBB", width, height, bit_depth, 0, 0, 0, 0)
    payload = b"".join(
        (
            _SIGNATURE,
            _chunk(b"IHDR", ihdr),
            _chunk(b"IDAT", zlib.compress(bytes(raw), level=9)),
            _chunk(b"IEND", b""),
        )
    )
    Path(path).write_bytes(payload)


def ros_image_encoding(bit_depth: int, pixels: bytes) -> tuple[str, int, bytes]:
    """Return ROS encoding, ``is_bigendian``, and sample bytes.

    PNG 16-bit samples are big-endian. ``mono16`` with ``is_bigendian`` 0 is
    little-endian, so the pairs are swapped and the numeric samples stay put.
    """
    if bit_depth == 8:
        return "mono8", 0, pixels
    if bit_depth != 16 or len(pixels) % 2 != 0:
        raise PngError(f"cannot map bit depth {bit_depth} to mono8/mono16")
    swapped = bytearray(len(pixels))
    swapped[0::2] = pixels[1::2]
    swapped[1::2] = pixels[0::2]
    return "mono16", 0, bytes(swapped)


def _chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def _paeth(left: int, up: int, up_left: int) -> int:
    estimate = left + up - up_left
    distance_left = abs(estimate - left)
    distance_up = abs(estimate - up)
    distance_up_left = abs(estimate - up_left)
    if distance_left <= distance_up and distance_left <= distance_up_left:
        return left
    if distance_up <= distance_up_left:
        return up
    return up_left


def _unfilter(raw: bytes, height: int, stride: int, bytes_per_pixel: int) -> bytes:
    rows = bytearray()
    previous = bytearray(stride)
    cursor = 0
    for _ in range(height):
        filter_type = raw[cursor]
        cursor += 1
        scan = bytearray(raw[cursor : cursor + stride])
        cursor += stride
        if filter_type == 0:
            pass
        elif filter_type == 1:
            for index in range(stride):
                left = scan[index - bytes_per_pixel] if index >= bytes_per_pixel else 0
                scan[index] = (scan[index] + left) & 0xFF
        elif filter_type == 2:
            for index in range(stride):
                scan[index] = (scan[index] + previous[index]) & 0xFF
        elif filter_type == 3:
            for index in range(stride):
                left = scan[index - bytes_per_pixel] if index >= bytes_per_pixel else 0
                scan[index] = (scan[index] + ((left + previous[index]) // 2)) & 0xFF
        elif filter_type == 4:
            for index in range(stride):
                left = scan[index - bytes_per_pixel] if index >= bytes_per_pixel else 0
                up = previous[index]
                up_left = previous[index - bytes_per_pixel] if index >= bytes_per_pixel else 0
                scan[index] = (scan[index] + _paeth(left, up, up_left)) & 0xFF
        else:
            raise PngError(f"unsupported PNG filter {filter_type}")
        previous = scan
        rows.extend(scan)
    return bytes(rows)
