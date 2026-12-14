"""Disassemble a region of a PS-X EXE to a text listing (analysis aid only).

The listing is a derived artifact for reverse engineering; it is written outside
the repository so no game-derived code is published.

Usage:
    python tools/dump_region.py disc/SCES_020.29 0x80011000 0x80011D00 --out ../_analysis/loader.txt
"""
from __future__ import annotations

import argparse
import struct

from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("exe")
    ap.add_argument("start", type=lambda s: int(s, 0))
    ap.add_argument("end", type=lambda s: int(s, 0))
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    data = open(args.exe, "rb").read()
    if data[:8] != b"PS-X EXE":
        raise SystemExit("not a PS-X EXE")
    load = struct.unpack_from("<I", data, 0x18)[0]
    size = struct.unpack_from("<I", data, 0x1C)[0]
    text = data[0x800:0x800 + size]

    lo = max(args.start, load)
    hi = min(args.end, load + size)
    md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 + CS_MODE_LITTLE_ENDIAN)
    with open(args.out, "w", encoding="utf-8") as f:
        for insn in md.disasm(text[lo - load:hi - load], lo):
            f.write(f"{insn.address:08X}: {insn.mnemonic:<8} {insn.op_str}\n")
    print(f"wrote {args.out} ({lo:#x}..{hi:#x})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
