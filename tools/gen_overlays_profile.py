"""Generate aot/overlays.json for the German disc from extracted table metadata.

Inputs (all produced by the other tools in this directory, no game bytes):
  aot/kkiddzz_members.json   archive member sizes/offsets   (parse_kkiddzz_hed.ps1)
  aot/overlay_tables.json    area records member->destination (extract_overlay_tables.py)

The mode table itself is read from the supplied executable at the region the
area records end at (German 0x800AFB00 = USA 0x800AFA30 + 0xD0). Records are
{address:u32, member:u32}; 0xFFFFFFFF as the member separates mode blocks.

Members with no established placement are emitted as explicit exclusions with a
reason, which the pipeline requires instead of a guessed address.

Usage:
    python tools/gen_overlays_profile.py disc/SCES_020.29
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct

FIRST, LAST = 0x180, 0x1B0
MODE_TABLE_VA = 0x800AFB00
MODE_TABLE_END_VA = 0x800AFC00
MODE_BASE = 0x80136000


def read_mode_table(data: bytes, load: int, size: int) -> dict[int, list[int]]:
    text = data[0x800:0x800 + size]
    entries: dict[int, list[int]] = {}
    va = MODE_TABLE_VA
    while va < MODE_TABLE_END_VA:
        off = va - load
        addr, member = struct.unpack_from("<II", text, off)
        if addr == 0:
            break
        if member != 0xFFFFFFFF and FIRST <= member <= LAST:
            entries.setdefault(member, [])
            if addr != MODE_BASE and addr not in entries[member]:
                entries[member].append(addr)
        va += 8
    return entries


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("exe")
    ap.add_argument("--members", default="aot/kkiddzz_members.json")
    ap.add_argument("--tables", default="aot/overlay_tables.json")
    ap.add_argument("--out", default="aot/overlays.json")
    ap.add_argument("--sha256", required=True, help="SHA-256 of the data track (Track 01 BIN)")
    args = ap.parse_args()

    data = open(args.exe, "rb").read()
    load = struct.unpack_from("<I", data, 0x18)[0]
    size = struct.unpack_from("<I", data, 0x1C)[0]

    members_meta = {m["index"]: m for m in json.load(open(args.members))["descriptors"]}
    tables = json.load(open(args.tables))

    placement: dict[int, tuple[str, list[str]]] = {}
    for rec in tables["area_records"]:
        idx = rec["member"]
        if FIRST <= idx <= LAST:
            placement[idx] = (rec["destination"], [rec["destination"]])

    # 0x1ab has no area/mode record, but the generic extraction pass places it
    # at the mode base (43008 bytes). Declared with that evidence, not a guess.
    placement.setdefault(0x1AB, (f"0x{MODE_BASE:08X}", [f"0x{MODE_BASE:08X}"]))
    mode = read_mode_table(data, load, size)
    for idx, entries in mode.items():
        placement[idx] = (f"0x{MODE_BASE:08X}", entries or [f"0x{MODE_BASE:08X}"])

    members, excluded = [], []
    for idx in range(FIRST, LAST + 1):
        meta = members_meta.get(idx)
        if meta is None:
            excluded.append({"index": f"0x{idx:x}", "reason": "no descriptor in the archive table"})
            continue
        if idx not in placement:
            excluded.append({"index": f"0x{idx:x}",
                             "reason": "no loader placement established in this build"})
            continue
        load_addr, entries = placement[idx]
        members.append({"index": f"0x{idx:x}", "load_addr": load_addr, "entries": entries})

    profile = {
        "schema": "psxrecomp AOT methods v1",
        "game_id": "SCES-02029",
        "disc_hashes": {"sha256": args.sha256.lower()},
        "bios_resident": False,
        "strict_bounds": True,
        "expected_records": len(members) + 2,  # + the two minigame PS-X EXEs
        "images": [
            {
                "method": "psx_exe",
                "files": [
                    "MINIGAME/MINI1/MINI1.EXE",
                    "MINIGAME/MINI2/MINI2.EXE",
                ],
            },
            {
                "method": "packed_sector_members",
                "table_file": "KKIIDDZZ.HED",
                "payload_files": ["KKIIDDZZ.DAT", "KKIIDDZZ.BNS"],
                "sector_size": 2048,
                "offset_bits": 20,
                "inventory_range": {"first": "0x180", "last": "0x1b0"},
                "cover_payloads": ["KKIIDDZZ.BNS"],
                "allow_missing": True,
                "members": members,
                "excluded_members": excluded,
            }
        ],
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2)
    print(f"members: {len(members)}  excluded: {len(excluded)}")
    print(f"  mode-placed: {sum(1 for m in members if m['load_addr'] == f'0x{MODE_BASE:08X}')}")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
