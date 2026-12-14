"""Rewrite the USA presentation plugin's addresses for the German build.

Sources come from the USA project (`../ape-us-ref/src/mods/`); the address map
comes from `tools/map_usa_to_de.py` and `tools/derive_presentation_sites.py`.
Only addresses are rewritten; no code bytes are copied from any disc.

Usage:
    python tools/port_presentation.py --us-ref ../ape-us-ref --out src/mods
"""
from __future__ import annotations

import argparse
import json
import os
import re

TOKEN = re.compile(r"0x(800[0-9A-Fa-f]{5})")


def load_map(path: str) -> dict[int, str]:
    data = json.load(open(path, encoding="utf-8"))
    mapping: dict[int, str] = {}
    for key in ("sites", "code_sites", "bss_variables", "other"):
        for entry in data.get(key, []):
            us, de = entry.get("us"), entry.get("de")
            if us and de:
                mapping[int(us, 16)] = de
    return mapping


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--us-ref", default="../ape-us-ref")
    ap.add_argument("--out", default="src/mods")
    ap.add_argument("--sites", default="aot/presentation_sites.json")
    ap.add_argument("--map", dest="map_path", default="aot/usa_address_map.json")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    mapping = load_map(args.sites)
    mapping.update(load_map(args.map_path))
    print(f"addresses in map: {len(mapping)}")
    for k, v in list(mapping.items())[:2]:
        print("sample:", hex(k), "->", v)

    src_dir = os.path.join(args.us_ref, "src", "mods")
    files = ["ape_presentation_capture.cpp", "ape_presentation_sample.inc"]
    os.makedirs(args.out, exist_ok=True)

    total_hits = missing = 0
    unresolved: set[str] = set()
    for name in files:
        text = open(os.path.join(src_dir, name), encoding="utf-8", errors="replace").read()

        def repl(m: re.Match[str]) -> str:
            nonlocal total_hits, missing
            value = int(m.group(1), 16)
            de = mapping.get(value)
            if de:
                total_hits += 1
                return de
            unresolved.add("0x%08X" % value)
            missing += 1
            return m.group(0)

        rewritten = TOKEN.sub(repl, text)
        # Phase numbers are semantic, not addresses: the USA build treats 2..6
        # as play-like, while the German dispatcher puts level play at 0x0B.
        rewritten = rewritten.replace(
            "phase==3 || phase==2 || phase==4 || phase==5 || phase==6",
            "phase==11u")
        rewritten = rewritten.replace(
            "phase==3 || phase==4 || phase==5",
            "phase==11u")
        rewritten = rewritten.replace('"ape.enhancement.geometry-interpolation"',
                                      '"de.enhancement.geometry-interpolation"')
        # 21-bit masked pointer constant (US 0x800E78C0) - the address rewriter
        # only sees full 0x800xxxxx literals.
        rewritten = rewritten.replace("0xE78C0u", "0xE78E0u")
        rewritten = rewritten.replace("ape_unlocked_defaults.h",
                                      "de_unlocked_defaults.h")
        if name.endswith(".cpp"):
            rewritten = rewritten.replace("ape_presentation_sample.inc",
                                          "de_presentation_sample.inc")
        out_name = name.replace("ape_presentation", "de_presentation")
        out_path = os.path.join(args.out, out_name)
        if not args.dry_run:
            with open(out_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(rewritten)
        print(f"{name} -> {out_path}: {len(TOKEN.findall(text))} tokens")

    print(f"rewritten: {total_hits}, unmapped: {missing}")
    for us in sorted(unresolved):
        print("  unmapped", us)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
