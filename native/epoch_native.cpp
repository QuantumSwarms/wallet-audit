// epoch_native — subordinate C++ muscle beneath the Python apex.
//
// Deterministic seal hashes (djb2 + FNV-1a 64-bit) — the most pervasive
// CPU pattern across EpochCore (every artifact gets sealed). Python orchestrates;
// this compiled module is the hot-path accelerator. It is OPTIONAL: tooling/
// epoch_native.py provides a byte-identical pure-Python fallback, so the system
// runs with or without this extension. C++ never calls up into Python.
//
// Build:  pip install ./native      (needs a C++17 compiler + pybind11)
// Import: the Python wrapper imports the compiled module as `epoch_native_cpp`.

#include <pybind11/pybind11.h>
#include <cstdint>
#include <cstdio>
#include <string>

namespace py = pybind11;

// pybind11 converts a Python `bytes` (or `str`) argument to std::string,
// preserving embedded NULs via the length-prefixed buffer.
static uint64_t djb2(const std::string &s) {
    uint64_t h = 5381ULL;
    for (unsigned char c : s) {
        h = ((h << 5) + h) + c; // h * 33 + c, wraps mod 2^64
    }
    return h;
}

static uint64_t fnv1a64(const std::string &s) {
    uint64_t h = 14695981039346656037ULL; // FNV-1a 64-bit offset basis
    const uint64_t prime = 1099511628211ULL; // FNV 64-bit prime
    for (unsigned char c : s) {
        h ^= static_cast<uint64_t>(c);
        h *= prime; // wraps mod 2^64
    }
    return h;
}

// 32-hex deterministic seal: djb2(16 hex) || fnv1a64(16 hex).
static std::string content_seal(const std::string &s) {
    char buf[33];
    std::snprintf(buf, sizeof(buf), "%016llx%016llx",
                  static_cast<unsigned long long>(djb2(s)),
                  static_cast<unsigned long long>(fnv1a64(s)));
    return std::string(buf, 32);
}

PYBIND11_MODULE(epoch_native_cpp, m) {
    m.doc() = "EpochCore native muscle (subordinate to the Python apex): "
              "deterministic seal hashes — djb2 + FNV-1a64.";
    m.def("djb2", &djb2, py::arg("data"),
          "djb2 hash of bytes/str, 64-bit wrap.");
    m.def("fnv1a64", &fnv1a64, py::arg("data"),
          "FNV-1a 64-bit hash of bytes/str.");
    m.def("content_seal", &content_seal, py::arg("data"),
          "32-hex deterministic seal: djb2(16) || fnv1a64(16).");
    m.attr("BACKEND") = "cpp";
}
