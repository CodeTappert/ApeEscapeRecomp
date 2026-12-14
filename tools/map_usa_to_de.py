"""Map USA (SCUS-94423) addresses to the German build by binary diff.

Requires the player's own USA dump, extracted to `../usa/SCUS_944.23`
(see `../_analysis/extract_psx.ps1`). Emits metadata only — addresses and match
scores, never code bytes.

Three classes:
  * site table entries  {addr, expected_word} -> exact word match at a delta
  * code addresses      -> instruction-window match (US words around the site)
  * BSS variables       -> construction site match (lui/addiu pair) then rebuild

Usage:
    python tools/map_usa_to_de.py --us ../usa/SCUS_944.23 --de disc/SCES_020.29
"""
from __future__ import annotations

import argparse
import json
import struct
from collections import defaultdict

US_SITES = [
    0x8001E20C, 0x8001E408, 0x8001E5FC, 0x8001E7F4, 0x8001EE38,
    0x8001EFF0, 0x8001F1A8, 0x8001F368, 0x8001F434, 0x8001F4A8,
    0x8001F4B8, 0x80043A8C, 0x8004448C, 0x80044730, 0x80044E60,
    0x80044EF4, 0x80045BCC, 0x80046888, 0x80063984, 0x80071C28,
    0x800AF0A0,
]
US_BSS = [
    0x800BBC50, 0x800BBC54, 0x800BBCC4, 0x800BBD34, 0x800E78C0,
    0x800E7D00, 0x800EBFB4, 0x800EC350, 0x800F447C,
]


def load(path):
    d = open(path, "rb").read()
    assert d[:8] == b"PS-X EXE", path
    return (d[0x800:0x800 + struct.unpack_from("<I", d, 0x1C)[0]],
            struct.unpack_from("<I", d, 0x18)[0])


def words(text):
    return [struct.unpack_from("<I", text, o)[0] for o in range(0, len(text) - 3, 4)]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--us", default="../usa/SCUS_944.23")
    ap.add_argument("--de", default="disc/SCES_020.29")
    ap.add_argument("--out", default="aot/usa_address_map.json")
    args = ap.parse_args()

    us_text, us_load = load(args.us)
    de_text, de_load = load(args.de)
    us_w, de_w = words(us_text), words(de_text)

    de_index = defaultdict(list)
    for i, w in enumerate(de_w):
        de_index[w].append(i)

    def window_match(us_i, before=4, after=10):
        center = us_w[us_i]
        best = None
        for cand in de_index.get(center, []):
            if cand - before < 0 or cand + after >= len(de_w):
                continue
            score = sum(1 for k in range(-before, after) if us_w[us_i + k] == de_w[cand + k])
            if best is None or score > best[0]:
                best = (score, cand)
        return best

    code, bss = [], []
    total = 14
    for addr in US_SITES:
        i = (addr - us_load) // 4
        best = window_match(i) if 0 <= i < len(us_w) else None
        if best:
            score, cand = best
            de = de_load + cand * 4
            code.append({"us": f"0x{addr:08X}", "de": f"0x{de:08X}",
                         "delta": de - addr, "match": f"{score}/{total}"})
        else:
            code.append({"us": f"0x{addr:08X}", "de": None, "reason": "no window match"})

    def constructions(target):
        his = {(target >> 16) & 0xFFFF, ((target >> 16) + 1) & 0xFFFF}
        for i, w in enumerate(us_w[:-2]):
            if (w >> 26) != 0x0F or (w & 0xFFFF) not in his:
                continue
            rt = (w >> 16) & 0x1F
            for j in (1, 2):
                nxt = us_w[i + j]
                op = nxt >> 26
                if op in (0x09, 0x0D) and ((nxt >> 16) & 0x1F) == rt and ((nxt >> 21) & 0x1F) == rt:
                    hi, lo = w & 0xFFFF, nxt & 0xFFFF
                    value = ((hi << 16) | lo) if op == 0x0D else \
                            ((hi << 16) + (lo - 0x10000 if lo & 0x8000 else lo)) & 0xFFFFFFFF
                    if value == target:
                        yield i, j

    for addr in US_BSS:
        entry = None
        for i, j in constructions(addr):
            best = window_match(i, 4, 8)
            if not best:
                continue
            score, cand = best
            hi, lo = de_w[cand] & 0xFFFF, de_w[cand + j] & 0xFFFF
            value = ((hi << 16) | lo) if (de_w[cand + j] >> 26) == 0x0D else \
                    ((hi << 16) + (lo - 0x10000 if lo & 0x8000 else lo)) & 0xFFFFFFFF
            entry = {"us": f"0x{addr:08X}", "de": f"0x{value:08X}",
                     "match": f"{score}/12"}
            break
        bss.append(entry or {"us": f"0x{addr:08X}", "de": None,
                             "reason": "no construction/matched reference"})

    resolved_code = sum(1 for c in code if c["de"])
    resolved_bss = sum(1 for b in bss if b["de"])
    out = {
        "us_executable": args.us,
        "note": "derived by binary diff; addresses only, no code bytes",
        "code_sites": code,
        "bss_variables": bss,
        "summary": {"code": f"{resolved_code}/{len(code)}",
                    "bss": f"{resolved_bss}/{len(bss)}"},
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(out["summary"])
    for c in code:
        if not c["de"]:
            print("  unresolved code", c["us"], c.get("reason"))
    for b in bss:
        if not b["de"]:
            print("  unresolved bss ", b["us"], b.get("reason"))
    print("wrote", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
