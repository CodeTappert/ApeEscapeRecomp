"""Locate USA-port hook sites in another regional build by instruction pattern.

The USA `game.toml` pins widescreen cull sites with an `expected` 32-bit
instruction plus an address. The address does not transfer to another region,
but the instruction often does. For each expected word this counts occurrences
in the target image and reports a candidate when the match is unique.

Sites without an `expected` word (bias/range lists) cannot be resolved this way
and are reported as unresolved.

Usage:
    python tools/port_hook_sites.py ../ape-us-ref/game.toml disc/SCES_020.29 \
        --json aot/hook_sites.json
"""
from __future__ import annotations

import argparse
import json
import struct
import tomllib
from collections import Counter

PSX_EXE_MAGIC = b"PS-X EXE"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("us_config")
    ap.add_argument("exe")
    ap.add_argument("--json", default="aot/hook_sites.json")
    args = ap.parse_args()

    cfg = tomllib.load(open(args.us_config, "rb"))
    data = open(args.exe, "rb").read()
    if data[:8] != PSX_EXE_MAGIC:
        raise SystemExit("not a PS-X EXE")
    load = struct.unpack_from("<I", data, 0x18)[0]
    size = struct.unpack_from("<I", data, 0x1C)[0]
    text = data[0x800:0x800 + size]

    words = [struct.unpack_from("<I", text, off)[0] for off in range(0, len(text) - 3, 4)]
    counts = Counter(words)
    index = {}
    for i, w in enumerate(words):
        index.setdefault(w, []).append(load + i * 4)

    resolved, ambiguous, unresolved = [], [], []

    def consider(kind: str, us_addr: str, expected: str):
        word = int(expected, 16) & 0xFFFFFFFF
        hits = index.get(word, [])
        if len(hits) == 1:
            resolved.append({"kind": kind, "us_address": us_addr,
                             "expected": f"0x{word:08X}",
                             "german_address": f"0x{hits[0]:08X}"})
        elif not hits:
            unresolved.append({"kind": kind, "us_address": us_addr,
                               "expected": f"0x{word:08X}", "reason": "word absent"})
        else:
            ambiguous.append({"kind": kind, "us_address": us_addr,
                              "expected": f"0x{word:08X}",
                              "candidates": [f"0x{h:08X}" for h in hits[:8]],
                              "count": len(hits)})

    ws = cfg.get("widescreen", {})
    cull = ws.get("cull", {})
    for entry in cull.get("keep", []):
        consider("cull.keep", entry.get("address", "?"), entry["expected"])
    for key in ("slti_sites", "bias_sites", "range_sites", "masked_reject"):
        values = cull.get(key, [])
        for entry in values if isinstance(values, list) else []:
            if isinstance(entry, dict):
                continue
            unresolved.append({"kind": key, "us_address": entry, "reason": "address-only site"})

    print(f"resolved: {len(resolved)}  ambiguous: {len(ambiguous)}  unresolved: {len(unresolved)}")
    for item in resolved[:6]:
        print(f"  {item['kind']}  US {item['us_address']} -> DE {item['german_address']}")

    out = {"us_config": args.us_config, "exe": args.exe.split("/")[-1].split("\\")[-1],
           "resolved": resolved, "ambiguous": ambiguous, "unresolved": unresolved}
    with open(args.json, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"wrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
