"""Build the epoch_native_cpp extension.

    pip install ./native

Requires a C++17 compiler (MSVC Build Tools on Windows, gcc/clang on Linux/macOS)
and pybind11. If the build can't run, nothing breaks — tooling/epoch_native.py
falls back to a byte-identical pure-Python implementation. Python stays apex.
"""
from pybind11.setup_helpers import Pybind11Extension, build_ext
from setuptools import setup

ext_modules = [
    Pybind11Extension(
        "epoch_native_cpp",
        ["epoch_native.cpp"],
        cxx_std=17,
    ),
]

setup(
    name="epoch_native_cpp",
    version="0.1.0",
    description="EpochCore native muscle — deterministic seal hashes (subordinate to Python).",
    ext_modules=ext_modules,
    cmdclass={"build_ext": build_ext},
    zip_safe=False,
    python_requires=">=3.9",
)
