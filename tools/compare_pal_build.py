"""Check whether a target PAL build matches the German layout at every configured site.

Fast-path check before porting the German metadata to another PAL language
release (SCES-01564 English, SCES-02028 French, SCES-02030 Italian,
SCES-02031 Spanish). If every site below matches, the target's code layout is
the same as the German build's and the German addresses transfer; if not, use
the full mapping path in docs/PORTING_PAL.md.

Usage:
    python tools/compare_pal_build.py --ref disc/SCES_020.29 --new <new-exe> \
        [--config game.toml] [--title title.toml] [--presentation aot/presentation_sites.json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import tomllib


def load(path: str):
    data = open(path, "rb").read()
    if data[:8] != b"PS-X EXE":
        raise SystemExit(f"{path}: not a PS-X EXE")
    load = struct.unpack_from("<I", data, 0x18)[0]
    size = struct.unpack_from("<I", data, 0x1C)[0]
    entry = struct.unpack_from("<I", data, 0x10)[0]
    return data, load, size, entry, data[0x800:0x800 + size]


def word(text: bytes, load: int, addr: int):
    off = addr - load
    if off < 0 or off + 4 > len(text):
        return None
    return struct.unpack_from("<I", text, off)[0]


def hexes(values) -> list[int]:
    return [int(v, 16) for v in values or []]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ref", required=True, help="German reference boot EXE")
    ap.add_argument("--new", required=True, help="target PAL build boot EXE")
    ap.add_argument("--config", default="game.toml")
    ap.add_argument("--title", default="title.toml")
    ap.add_argument("--presentation", default="aot/presentation_sites.json")
    args = ap.parse_args()

    ref_data, ref_load, ref_size, ref_entry, ref_text = load(args.ref)
    new_data, new_load, new_size, new_entry, new_text = load(args.new)

    print(f"ref: {args.ref}")
    print(f"  sha1={hashlib.sha1(ref_data).hexdigest()} load=0x{ref_load:08x} "
          f"entry=0x{ref_entry:08x} text=0x{ref_size:x}")
    print(f"new: {args.new}")
    print(f"  sha1={hashlib.sha1(new_data).hexdigest()} load=0x{new_load:08x} "
          f"entry=0x{new_entry:08x} text=0x{new_size:x}")
    if (ref_load, ref_entry, ref_size) != (new_load, new_entry, new_size):
        print("NOTE: load/entry/text size differ; the fast path will not apply as-is.")

    n = min(len(ref_text), len(new_text)) // 4
    same = 0
    cmp_bytes = min(len(ref_text), len(new_text))
    for off in range(0, cmp_bytes - 3, 4):
        if ref_text[off:off + 4] == new_text[off:off + 4]:
            same += 1
    print(f"text words identical at the same address: {same}/{n} "
          f"({100.0 * same / max(1, n):.1f}%)")

    cfg = tomllib.load(open(args.config, "rb"))
    title = tomllib.load(open(args.title, "rb"))
    rc = cfg.get("recompiler", {})
    ws = cfg.get("widescreen", {})
    cull = ws.get("cull", {})
    timing = cfg.get("timing", {})

    sites: list[tuple[str, int, int | None]] = []   # label, address, expected word
    for i, a in enumerate(hexes(rc.get("mod_instruction_sites"))):
        sites.append((f"mod_instruction_sites[{i}]", a, None))
    for a in rc.get("geometry_control_frames", {}):
        sites.append(("geometry_control_frames", int(a, 16), None))
    for a in hexes(rc.get("geometry_scratch_frames")):
        sites.append(("geometry_scratch_frames", a, None))
    for key in ("slti_sites", "bias_sites", "range_sites"):
        for i, a in enumerate(hexes(cull.get(key))):
            sites.append((f"widescreen.cull.{key}[{i}]", a, None))
    for i, entry in enumerate(cull.get("keep", [])):
        sites.append((f"widescreen.cull.keep[{i}]", int(entry["address"], 16),
                      int(entry["expected"], 16)))
    for i, a in enumerate(hexes(ws.get("dome", {}).get("call_sites"))):
        sites.append((f"widescreen.dome.call_sites[{i}]", a, None))
    gate = timing.get("guest_cycle_scale_gate", {})
    if gate.get("addr") is not None:
        sites.append(("timing.guest_cycle_scale_gate", int(str(gate["addr"]), 0), None))
    for i, a in enumerate(hexes(title.get("build", {}).get("native_idle_wait_sites"))):
        sites.append((f"title.native_idle_wait_sites[{i}]", a, None))

    pres = json.load(open(args.presentation, encoding="utf-8"))
    for i, entry in enumerate(pres.get("sites", [])):
        if entry.get("de") and entry.get("expected"):
            sites.append((f"presentation_sites[{i}]", int(entry["de"], 16),
                          int(entry["expected"], 16)))

    matched = 0
    outside = []
    mismatches = []
    for label, addr, expected in sites:
        rw = word(ref_text, ref_load, addr)
        nw = word(new_text, new_load, addr)
        if rw is None or nw is None:
            outside.append((label, addr, expected))
            continue
        ok = rw == nw and (expected is None or nw == expected)
        if ok:
            matched += 1
        else:
            mismatches.append((label, addr, rw, nw, expected))

    in_text = len(sites) - len(outside)
    print(f"configured sites inside the boot EXE: {matched}/{in_text} match the German reference")
    for label, addr, rw, nw, expected in mismatches[:40]:
        es = "" if expected is None else f" expected=0x{expected:08X}"
        print(f"  {label}: 0x{addr:08X} ref=0x{rw:08X} new=0x{nw:08X}{es}")
    if len(mismatches) > 40:
        print(f"  ... and {len(mismatches) - 40} more")
    if outside:
        print(f"{len(outside)} configured site(s) are outside the boot EXE text "
              "(BSS or overlay) and must be checked separately:")
        for label, addr, _ in outside[:20]:
            print(f"  {label}: 0x{addr:08X}")
        if len(outside) > 20:
            print(f"  ... and {len(outside) - 20} more")

    if mismatches:
        print("This is not a code-identical PAL build: follow docs/PORTING_PAL.md's mapping path.")
        return 1
    print("All configured sites checked in the boot EXE match. Re-check the overlay archive, "
          "the BSS/overlay sites above and the runtime behaviour before trusting a direct "
          "copy of the metadata.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
