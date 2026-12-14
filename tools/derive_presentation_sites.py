import json
import re
import struct

src = open(r"../ape-us-ref/src/mods/ape_presentation_capture.cpp", encoding="utf-8", errors="replace").read()
pairs = re.findall(r"\{(0x[0-9A-Fa-f]{8})u,\s*(0x[0-9A-Fa-f]{8})u", src)

d = open(r"disc/SCES_020.29", "rb").read()
load = struct.unpack_from("<I", d, 0x18)[0]
size = struct.unpack_from("<I", d, 0x1C)[0]
text = d[0x800:0x800 + size]
words = [struct.unpack_from("<I", text, o)[0] for o in range(0, len(text) - 3, 4)]


def word_at(va):
    off = va - load
    return struct.unpack_from("<I", text, off)[0] if 0 <= off < len(text) - 3 else None


def nearest_hit(exp, us):
    hits = [load + i * 4 for i, w in enumerate(words) if w == exp]
    if not hits:
        return None
    return min(hits, key=lambda a: abs(a - us))


resolved, unresolved = [], []
for addr_s, exp_s in pairs:
    us, exp = int(addr_s, 16), int(exp_s, 16)
    de = None
    # preferred: the two measured deltas, then a unique nearby hit
    for delta in (0x20, 0x60, 0x40, 0x80, 0x00):
        if word_at(us + delta) == exp:
            de = us + delta
            break
    if de is None:
        de = nearest_hit(exp, us)
    if de is not None and abs(de - us) < 0x4000:
        resolved.append({"us": f"0x{us:08X}", "de": f"0x{de:08X}",
                         "delta": de - us, "expected": f"0x{exp:08X}"})
    else:
        unresolved.append({"us": f"0x{us:08X}", "expected": f"0x{exp:08X}"})

print(f"resolved: {len(resolved)}  unresolved: {len(unresolved)}")
from collections import Counter
print("delta histogram:", Counter(r["delta"] for r in resolved).most_common())
for r in unresolved[:6]:
    print("  unresolved", r)

with open(r"aot/presentation_sites.json", "w", encoding="utf-8") as f:
    json.dump({"source": "ape_presentation_capture.cpp site table", "sites": resolved,
               "unresolved": unresolved}, f, indent=2)
print("wrote aot/presentation_sites.json")
