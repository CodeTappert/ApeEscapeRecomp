"""Extract overlay loader tables from a PS-X EXE by destination value.

The German build stores absolute destinations in its tables (unlike the first
assumption that they were computed at runtime). This finds every 8-byte record
of the shape {member:u16, postprocess:i16, destination:u32} for the destination
values the loader is known to use, plus the mode table's {entry, member} pairs.

Analysis metadata only: addresses, member indices, destinations.

Usage:
    python tools/extract_overlay_tables.py disc/SCES_020.29 --json aot/overlay_tables.json
"""
from __future__ import annotations

import argparse
import json
import struct
from collections import Counter

PSX_EXE_MAGIC = b"PS-X EXE"
DEFAULT_DESTINATIONS = (0x8013D000, 0x80136000, 0x80146000, 0x80154000, 0x8013A000)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("exe")
    ap.add_argument("--json", default="aot/overlay_tables.json")
    ap.add_argument("--dest", action="append", type=lambda s: int(s, 0),
                    help="destination to look for (repeatable); defaults to the known set")
    ap.add_argument("--member-lo", type=lambda s: int(s, 0), default=0x100)
    ap.add_argument("--member-hi", type=lambda s: int(s, 0), default=0x1FF)
    args = ap.parse_args()
    destinations = args.dest or list(DEFAULT_DESTINATIONS)

    data = open(args.exe, "rb").read()
    if data[:8] != PSX_EXE_MAGIC:
        raise SystemExit("not a PS-X EXE")
    load = struct.unpack_from("<I", data, 0x18)[0]
    size = struct.unpack_from("<I", data, 0x1C)[0]
    text = data[0x800:0x800 + size]

    def va(off: int) -> int:
        return load + off

    area, modes = [], []
    for off in range(0, len(text) - 8, 4):
        value = struct.unpack_from("<I", text, off)[0]
        if value in destinations:
            # record may start 4 bytes before the destination
            rec = off - 4
            if rec >= 0:
                member, post = struct.unpack_from("<Hh", text, rec)
                if args.member_lo <= member <= args.member_hi and -64 <= post <= 64:
                    area.append({"record_va": f"0x{va(rec):08X}", "member": member,
                                 "postprocess": post, "destination": f"0x{value:08X}"})
        # mode record {entry:u32, member:u32}
        if 2 <= off <= len(text) - 8:
            nxt = struct.unpack_from("<I", text, off + 4)[0]
            if 0x80000000 <= value < 0x80200000 and args.member_lo <= nxt <= args.member_hi:
                modes.append({"record_va": f"0x{va(off):08X}",
                              "entry": f"0x{value:08X}", "member": nxt})

    # de-duplicate by record address
    area = list({r["record_va"]: r for r in area}.values())
    modes = list({r["record_va"]: r for r in modes}.values())
    area.sort(key=lambda r: int(r["record_va"], 16))
    modes.sort(key=lambda r: int(r["record_va"], 16))

    per_dest = Counter(r["destination"] for r in area)
    out = {
        "exe": args.exe.split("/")[-1].split("\\")[-1],
        "load_address": f"0x{load:08X}",
        "text_size": f"0x{size:08X}",
        "destinations": [f"0x{d:08X}" for d in destinations],
        "area_records": area,
        "mode_records": modes,
        "area_by_destination": dict(per_dest),
    }
    with open(args.json, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"area records: {len(area)}  mode records: {len(modes)}")
    for dest, count in per_dest.most_common():
        print(f"  {dest}: {count}")
    if area:
        print(f"  first area VA {area[0]['record_va']}  last {area[-1]['record_va']}")
    print(f"wrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
