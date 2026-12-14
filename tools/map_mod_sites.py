import json
import re
import struct
import tomllib
from collections import defaultdict

US_CFG = r"../ape-us-ref/game.toml"
DE_CFG = r"game.toml"
US_BIN = r"../_analysis/usa/SCUS_944_23"
DE_BIN = r"disc/SCES_020.29"

cfg = tomllib.load(open(US_CFG, "rb"))
sites = cfg["recompiler"]["mod_instruction_sites"]
print("usa mod_instruction_sites:", len(sites))

# mapping from the presentation hook table + the derived address map
mapping = {}
for path, keys in ((r"aot/presentation_sites.json", ("sites",)),
                   (r"aot/usa_address_map.json", ("code_sites", "other"))):
    d = json.load(open(path, encoding="utf-8"))
    for key in keys:
        for e in d.get(key, []):
            if e.get("us") and e.get("de"):
                mapping[int(e["us"], 16)] = int(e["de"], 16)


def load(path):
    d = open(path, "rb").read()
    return d[0x800:0x800 + struct.unpack_from("<I", d, 0x1C)[0]], struct.unpack_from("<I", d, 0x18)[0]


us_text, us_load = load(US_BIN)
de_text, de_load = load(DE_BIN)
us_w = [struct.unpack_from("<I", us_text, o)[0] for o in range(0, len(us_text) - 3, 4)]
de_w = [struct.unpack_from("<I", de_text, o)[0] for o in range(0, len(de_text) - 3, 4)]
de_index = defaultdict(list)
for i, w in enumerate(de_w):
    de_index[w].append(i)

BEFORE, AFTER = 4, 10
out, missing = [], []
for s in sites:
    us = int(s, 16)
    if us in mapping:
        out.append((us, mapping[us], "map"))
        continue
    i = (us - us_load) // 4
    best = None
    for cand in de_index.get(us_w[i], []):
        if cand - BEFORE < 0 or cand + AFTER >= len(de_w):
            continue
        score = sum(1 for k in range(-BEFORE, AFTER) if us_w[i + k] == de_w[cand + k])
        if best is None or score > best[0]:
            best = (score, cand)
    if best and best[0] >= 10:
        out.append((us, de_load + best[1] * 4, f"window {best[0]}/14"))
    else:
        missing.append(us)

print("mapped:", len(out), "missing:", len(missing))
for us, de, how in out:
    print(f"  0x{us:08X} -> 0x{de:08X}  {how}")
for us in missing:
    print(f"  MISSING 0x{us:08X}")

# write the German list for the config patch
with open(r"../_analysis/mod_sites_de.txt", "w", encoding="utf-8") as f:
    for us, de, how in out:
        f.write(f'    "0x{de:08X}",\n')
print("wrote ../_analysis/mod_sites_de.txt")
