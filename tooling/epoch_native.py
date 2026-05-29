"""Python apex API for the deterministic seal hashes.

This module IS the public interface. It prefers the compiled C++ muscle
(`epoch_native_cpp`, built from native/) and transparently falls back to a
byte-identical pure-Python implementation when the extension isn't built.

Python is the apex: callers import from here and never touch the C++ directly.
The C++ is a subordinate accelerator — optional, swappable, never in control.

    from tooling.epoch_native import content_seal, BACKEND
    seal = content_seal(b"...")     # 32-hex, identical regardless of BACKEND
"""
from __future__ import annotations

_MASK64 = (1 << 64) - 1
_FNV_OFFSET = 14695981039346656037
_FNV_PRIME = 1099511628211


def _as_bytes(data) -> bytes:
    if isinstance(data, str):
        return data.encode("utf-8")
    if isinstance(data, (bytes, bytearray, memoryview)):
        return bytes(data)
    raise TypeError(f"expected bytes or str, got {type(data).__name__}")


def _djb2_py(data: bytes) -> int:
    h = 5381
    for c in data:
        h = ((h << 5) + h + c) & _MASK64  # h * 33 + c
    return h


def _fnv1a64_py(data: bytes) -> int:
    h = _FNV_OFFSET
    for c in data:
        h ^= c
        h = (h * _FNV_PRIME) & _MASK64
    return h


def _content_seal_py(data: bytes) -> str:
    return f"{_djb2_py(data):016x}{_fnv1a64_py(data):016x}"


try:
    import epoch_native_cpp as _cpp  # compiled from native/epoch_native.cpp

    BACKEND = "cpp"

    def djb2(data) -> int:
        return _cpp.djb2(_as_bytes(data))

    def fnv1a64(data) -> int:
        return _cpp.fnv1a64(_as_bytes(data))

    def content_seal(data) -> str:
        return _cpp.content_seal(_as_bytes(data))

except ImportError:
    BACKEND = "python"

    def djb2(data) -> int:
        return _djb2_py(_as_bytes(data))

    def fnv1a64(data) -> int:
        return _fnv1a64_py(_as_bytes(data))

    def content_seal(data) -> str:
        return _content_seal_py(_as_bytes(data))


__all__ = ["djb2", "fnv1a64", "content_seal", "BACKEND"]
