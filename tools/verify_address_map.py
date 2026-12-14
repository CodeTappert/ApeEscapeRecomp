"""Re-verify the USA->German address map against the player's own dumps.

Three classes are checked from the binaries, so a fork can confirm the map is
valid for its own disc before trusting it:

  * hook sites     - the expected instruction word must sit at the German address
  * code addresses - instruction-window agreement with the USA stream
  * data/BSS       - reference-count symmetry (`lui`+`addiu` construction count
                     must match the USA variable's count; struct fields that are
                     never constructed separately sit at zero on both sides)

Exits non-zero when a class fails.

Usage:
    python tools/verify_address_map.py \
        --us ../_analysis/usa/SCUS_944_23 --de disc/SCES_020.29
"""
from __future__ import annotations

import argparse
import json
import struct
import sys


def load(path: str):
    d = open(path, "rb").read()
    if d[:8] != b"PS-X EXE":
        raise SystemExit(f"{path}: not a PS-X EXE")
    return (d[0x800:0x800 + struct.unpack_from("<I", d, 0x1C)[0]],
            struct.unpack_from("<I", d, 0x18)[0])


def construction_count(words: list[int], target: int) -> int:
    his = {(target >> 16) & 0xFFFF, ((target >> 16) + 1) & 0xFFFF}
    count = 0
    for i, x in enumerate(words[:-2]):
        if (x >> 26) != 0x0F or (x & 0xFFFF) not in his:
            continue
        base = (x >> 16) & 0x1F
        for j in (1, 2):
            nxt = words[i + j]
            op = nxt >> 26
            if op not in (0x09, 0x0D) or ((nxt >> 21) & 0x1F) != base:
                continue
            hi, lo = x & 0xFFFF, nxt & 0xFFFF
            value = ((hi << 16) | lo) if op == 0x0D else \
                    ((hi << 16) + (lo - 0x10000 if lo & 0x8000 else lo)) & 0xFFFFFFFF
            if value == target:
                count += 1
                break
    return count


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--us", required=True)
    ap.add_argument("--de", required=True)
    ap.add_argument("--sites", default="aot/presentation_sites.json")
    ap.add_argument("--map", dest="map_path", default="aot/usa_address_map.json")
    args = ap.parse_args()

    us_text, us_load = load(args.us)
    de_text, de_load = load(args.de)
    us_w = [struct.unpack_from("<I", us_text, o)[0] for o in range(0, len(us_text) - 3, 4)]
    de_w = [struct.unpack_from("<I", de_text, o)[0] for o in range(0, len(de_text) - 3, 4)]
    text_end = de_load + len(de_text)

    def de_word(va: int):
        off = va - de_load
        return struct.unpack_from("<I", de_text, off)[0] if 0 <= off < len(de_text) - 3 else None

    failures: list[str] = []

    sites = json.load(open(args.sites, encoding="utf-8"))["sites"]
    for s in sites:
        expected = int(s["expected"], 16)
        got = de_word(int(s["de"], 16))
        if got != expected:
            failures.append(f"hook {s['us']}->{s['de']}: expected 0x{expected:08X}, got {got}")

    data = json.load(open(args.map_path, encoding="utf-8"))
    merged: dict[str, dict] = {}
    for entry in (data.get("code_sites", []) + data.get("other", [])
                  + data.get("gadget_variables", [])):
        prior = merged.get(entry["us"])
        if prior is None or (prior.get("de") is None and entry.get("de")):
            merged[entry["us"]] = entry

    code_checked = data_checked = 0
    for entry in merged.values():
        de_s = entry.get("de")
        if not de_s:
            failures.append(f"{entry['us']}: unmapped")
            continue
        de = int(de_s, 16)
        is_data = "label" in entry or "symmetry" in entry.get("match", "")
        if is_data or de >= text_end:
            us_count = construction_count(us_w, int(entry["us"], 16))
            de_count = construction_count(de_w, de)
            if us_count != de_count:
                failures.append(f"data {entry['us']}->{de_s}: reference counts "
                                f"USA {us_count} vs DE {de_count}")
            else:
                data_checked += 1
            continue
        us = int(entry["us"], 16)
        ui, di = (us - us_load) // 4, (de - de_load) // 4
        if not (4 <= ui < len(us_w) - 10 and 4 <= di < len(de_w) - 10):
            failures.append(f"code {entry['us']}->{de_s}: out of range")
            continue
        score = sum(1 for k in range(-4, 10) if us_w[ui + k] == de_w[di + k])
        if score < 8:
            failures.append(f"code {entry['us']}->{de_s}: window match {score}/14")
        else:
            code_checked += 1

    print(f"hook sites verified:     {len(sites)}")
    print(f"code addresses verified: {code_checked}")
    print(f"data refs symmetric:     {data_checked}")
    if failures:
        print(f"FAILURES: {len(failures)}")
        for f in failures:
            print("  " + f)
        return 1
    print("OK: every map entry verified against these binaries")
    return 0


if __name__ == "__main__":
    sys.exit(main())
