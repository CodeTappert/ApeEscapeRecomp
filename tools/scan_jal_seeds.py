"""Regenerate the function-start seed list for a PS-X EXE.

The seeds are the entry point plus every JAL target inside the boot EXE's text
segment; this is the first-pass list the recompiler uses to discover functions
(overlay targets are added by the overlay pipeline). For a different regional
build, run this against that build's boot EXE and review the result.

Usage:
    python tools/scan_jal_seeds.py disc/SCES_020.29 [--out seeds/ghidra_funcs.txt]
"""
from __future__ import annotations

import argparse
import struct


def read_exe(path: str):
    data = open(path, "rb").read()
    if data[:8] != b"PS-X EXE":
        raise SystemExit(f"{path}: not a PS-X EXE")
    load_addr = struct.unpack_from("<I", data, 0x18)[0]
    size = struct.unpack_from("<I", data, 0x1C)[0]
    entry = struct.unpack_from("<I", data, 0x10)[0]
    return load_addr, size, entry, data[0x800:0x800 + size]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("exe")
    ap.add_argument("--out", default="seeds/ghidra_funcs.txt")
    args = ap.parse_args()

    load_addr, size, entry, text = read_exe(args.exe)
    seeds = {entry}
    end = load_addr + size
    for off in range(0, len(text) - 3, 4):
        word = struct.unpack_from("<I", text, off)[0]
        if (word >> 26) != 3:          # JAL
            continue
        target = ((load_addr + off + 4) & 0xF0000000) | ((word & 0x03FFFFFF) << 2)
        if load_addr <= target < end:
            seeds.add(target)

    name = args.exe.replace("\\", "/").rsplit("/", 1)[-1]
    lines = [
        f"# Auto-scanned JAL targets (+ entry) from {name}",
        f"# entry=0x{entry:08x} load=0x{load_addr:08x} text_size=0x{size:x}",
        "# First-pass only — add overlay / runtime discoveries as you decomp.",
    ]
    lines += [f"0x{a:08X}" for a in sorted(seeds)]
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(f"{len(seeds)} seeds from {name} -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
