"""Vectors + determinism for the seal hashes. Runs on whichever backend is active
(C++ if built, else pure-Python) — and if BOTH are importable, asserts parity.

Self-locating: puts the repo root on sys.path so `tooling` imports without a
repo-specific conftest (this test ships into many repos via stack-law-kit).
"""
from __future__ import annotations

import pathlib
import sys

_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from tooling import epoch_native  # noqa: E402
from tooling.epoch_native import content_seal, djb2, fnv1a64  # noqa: E402


def test_djb2_known_vectors():
    assert djb2(b"") == 5381
    assert djb2(b"abc") == 193485963  # 5381 -> *33+97 -> *33+98 -> *33+99


def test_fnv1a64_empty_is_offset_basis():
    # FNV-1a of empty input is the 64-bit offset basis, unchanged.
    assert fnv1a64(b"") == 14695981039346656037


def test_content_seal_shape():
    s = content_seal(b"x")
    assert len(s) == 32
    assert all(c in "0123456789abcdef" for c in s)


def test_determinism_and_distinctness():
    assert content_seal(b"hello") == content_seal(b"hello")
    assert content_seal(b"hello") != content_seal(b"world")


def test_str_and_bytes_agree():
    assert content_seal("abc") == content_seal(b"abc")
    assert djb2("abc") == djb2(b"abc")


def test_cpp_fallback_parity_when_available():
    """If the compiled extension is present, it must match the pure-Python ref."""
    try:
        import epoch_native_cpp as cpp
    except ImportError:
        import pytest

        pytest.skip("epoch_native_cpp not built — pure-Python fallback in use")
    for sample in (b"", b"abc", b"the quick brown fox", b"\x00\x01\x02seal"):
        assert cpp.djb2(sample) == epoch_native._djb2_py(sample)
        assert cpp.fnv1a64(sample) == epoch_native._fnv1a64_py(sample)
        assert cpp.content_seal(sample) == epoch_native._content_seal_py(sample)
