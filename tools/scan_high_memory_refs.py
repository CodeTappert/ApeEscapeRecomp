"""Scan a PS-X EXE for high-memory constants built as lui + addiu/ori.

Overlay destinations are not stored as 32-bit literals in this build, so the
only way to find them without a full disassembly database is to reconstruct the
constant each `lui` + `addiu/ori` pair produces and report the ones pointing at
the 0x801xxxxx range (the overlay load window).

Analysis output only: addresses, constants, counts. No game bytes are written.

Usage:
    python tools/scan_high_memory_refs.py disc/SCES_020.29 --json aot/high_mem_refs.json
"""
from __future__ import annotations

import argparse
import json
import struct
from collections import Counter

from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
from capstone.mips import MIPS_INS_LUI, MIPS_INS_ADDIU, MIPS_INS_ORI, MIPS_INS_ADDU

PSX_EXE_MAGIC = b"PS-X EXE"


def load_exe(path: str):
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] != PSX_EXE_MAGIC:
        raise SystemExit(f"not a PS-X EXE: {path}")
    load_address, text_size = struct.unpack_from("<I", data, 0x18)[0], struct.unpack_from("<I", data, 0x1C)[0]
    text = data[0x800:0x800 + text_size]
    return data, load_address, text_size, text


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("exe")
    ap.add_argument("--json", default="aot/high_mem_refs.json")
    ap.add_argument("--lo", default=0x80100000, type=lambda s: int(s, 0))
    ap.add_argument("--hi", default=0x80200000, type=lambda s: int(s, 0))
    args = ap.parse_args()

    _, load_address, text_size, text = load_exe(args.exe)
    md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 + CS_MODE_LITTLE_ENDIAN)
    md.detail = False

    pending: dict[int, tuple[int, int]] = {}   # reg -> (hi, va)
    hits = []
    constants = Counter()

    for insn in md.disasm(text, load_address):
        # capstone exposes operands only with detail; parse text form instead
        parts = insn.op_str.replace(" ", "").split(",")
        if insn.id == MIPS_INS_LUI and len(parts) == 2:
            try:
                reg, imm = parts[0], int(parts[1], 0)
            except ValueError:
                continue
            pending[reg] = (imm & 0xFFFF, insn.address)
            continue
        if insn.id in (MIPS_INS_ADDIU, MIPS_INS_ORI, MIPS_INS_ADDU) and len(parts) == 3:
            try:
                dst, src, imm = parts[0], parts[1], int(parts[2], 0)
            except ValueError:
                continue
            if src in pending and dst == src:
                hi = pending[src][0]
                if insn.id == MIPS_INS_ORI:
                    value = (hi << 16) | (imm & 0xFFFF)
                else:
                    lo = imm & 0xFFFF
                    if lo & 0x8000:
                        lo -= 0x10000
                    value = ((hi << 16) + lo) & 0xFFFFFFFF
                if args.lo <= value < args.hi:
                    constants[f"0x{value:08X}"] += 1
                    hits.append({"va": f"0x{insn.address:08X}", "value": f"0x{value:08X}",
                                 "lui_at": f"0x{pending[src][1]:08X}"})
                del pending[src]

    out = {
        "exe": args.exe.split("/")[-1].split("\\")[-1],
        "load_address": f"0x{load_address:08X}",
        "text_size": f"0x{text_size:08X}",
        "window": [f"0x{args.lo:08X}", f"0x{args.hi:08X}"],
        "distinct_constants": len(constants),
        "sites": len(hits),
        "top_constants": constants.most_common(20),
        "hits": hits,
    }
    with open(args.json, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"distinct constants: {len(constants)}  reference sites: {len(hits)}")
    for value, count in constants.most_common(12):
        print(f"  {value}  x{count}")
    print(f"wrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
