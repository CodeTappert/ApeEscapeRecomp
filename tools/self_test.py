"""Unified self-test: configuration, mod wiring, overlay records and repository hygiene.

Runs without any disc image, so it is safe in CI and in a fresh clone. It checks
all six regions and the shared repository files.
"""
from __future__ import annotations

import json
import os
import re
import sys
import tomllib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
problems: list[str] = []
AI_DISCLAIMER = ("This project was written with the help of AI coding assistants. "
                 "All changes are reviewed and tested by the maintainer.")

REGIONS = {
    "de": dict(serial="SCES-02029", boot="SCES_020.29", entry="0x800A3730", text="0x000A5000",
               title_exe="ApeEscapeRecompDE", diag="sces-02029.diagnostics", prefix="de.",
               gate="0x800F4498", gate_value=11, idle=["0x8002E6E0", "0x8002E728"],
               quick=("0x80063BCC", "F2C24380", "948F0108"), aot=49,
               size=427320768, sha256="42c6f319030249a9eb06133aadb0daab2a8b1294d9db889b85edd5066b920ef6"),
    "eu": dict(serial="SCES-01564", boot="SCES_015.64", entry="0x800A3740", text="0x000A5000",
               title_exe="ApeEscapeRecompEU", diag="sces-01564.diagnostics", prefix="eu.",
               gate="0x800F4538", gate_value=11, idle=["0x8002E780", "0x8002E7C8"],
               quick=("0x80063BCC", "92C34380", "948F0108"), aot=50,
               size=427198464, sha256="53163e5a00ee0947c56e5b22d7c4e0bf564b459b791ce27603c61bf6e6a3df16"),
    "fr": dict(serial="SCES-02028", boot="SCES_020.28", entry="0x800A3750", text="0x000A5000",
               title_exe="ApeEscapeRecompFR", diag="sces-02028.diagnostics", prefix="fr.",
               gate="0x800F4558", gate_value=11, idle=["0x8002E7A0", "0x8002E7E8"],
               quick=("0x80063BCC", "B2C34380", "948F0108"), aot=49,
               size=426833904, sha256="b823ad888d3e623363cba2205850cba5ed7b6626058f6a008bcaff48eee5569e"),
    "es": dict(serial="SCES-02031", boot="SCES_020.31", entry="0x800A3750", text="0x000A5000",
               title_exe="ApeEscapeRecompES", diag="sces-02031.diagnostics", prefix="es.",
               gate="0x800F4548", gate_value=11, idle=["0x8002E790", "0x8002E7D8"],
               quick=("0x80063BCC", "A2C34380", "948F0108"), aot=50,
               size=427320768, sha256="789e98c2d0153feb0b58acce085fefb999705083494c4a109bf26f4e0b976847"),
    "it": dict(serial="SCES-02030", boot="SCES_020.30", entry="0x800A2DE0", text="0x000A4800",
               title_exe="ApeEscapeRecompIT", diag="sces-02030.diagnostics", prefix="it.",
               gate="0x800F3BB8", gate_value=11, idle=["0x8002DD90", "0x8002DDD8"],
               quick=("0x8006327C", "12BA4380", "408D0108"), aot=49,
               size=426791568, sha256="cd4cd892a90a08d5a126d0cdb35f486e12edde7bf91639d5ed02b07bede47981"),
    "us": dict(serial="SCUS-94423", boot="SCUS_944.23", entry="0x800A3660", text="0x000A5000",
               title_exe="ApeEscapeRecompUS", diag="ape.diagnostics", prefix="ape.",
               gate="0x800F447C", gate_value=3, idle=["0x8002E6C0", "0x8002E708"],
               quick=("0x80063B6C", "D2C24380", "7C8F0108"), aot=49,
               size=432238800, sha256="1ae17e78ebb8c782c7c1785b0a0bd7b0ee28235b8a0c83c8df887129899a852a"),
}


def check(cond: bool, message: str) -> None:
    if not cond:
        problems.append(message)


def as_hex(value) -> str:
    return "0x%08X" % value if isinstance(value, int) else str(value)


def region_path(key: str, *parts: str) -> str:
    return os.path.join(ROOT, "regions", key, *parts)


def load_toml(path: str) -> dict:
    with open(path, "rb") as f:
        return tomllib.load(f)


def manifest_path(pkg_root: str, pkg: str) -> str:
    versions = os.listdir(os.path.join(pkg_root, pkg))
    return os.path.join(pkg_root, pkg, versions[0], "manifest.toml")


def plugin_ids_in_sources(key: str) -> set[str]:
    ids: set[str] = set()
    mods_dir = region_path(key, "src", "mods")
    for name in os.listdir(mods_dir):
        if not name.endswith((".c", ".cpp", ".inc", ".h")):
            continue
        text = open(os.path.join(mods_dir, name), encoding="utf-8", errors="replace").read()
        for match in re.findall(r'"((?:de|eu|fr|es|it|ape)\.[a-z0-9][a-z0-9.\-]*)"', text):
            ids.add(match)
    return ids


def check_region(key: str, exp: dict) -> None:
    if not os.path.isdir(region_path(key)):
        check(False, f"{key}: region directory missing")
        return
    game = load_toml(region_path(key, "game.toml"))
    title = load_toml(region_path(key, "title.toml"))
    g = game.get("game", {})
    t = title.get("title", {})
    build = title.get("build", {})

    check(g.get("id") == exp["serial"], f"{key}: game.id is not {exp['serial']}")
    check(g.get("exe", "").lower() == ("disc/" + exp["boot"]).lower(), f"{key}: game.exe is not disc/{exp['boot']}")
    check(str(g.get("entry_pc", "")).lower() == exp["entry"].lower(), f"{key}: entry_pc mismatch")
    check(str(g.get("text_size", "")).lower() == exp["text"].lower(), f"{key}: text_size mismatch")
    check(bool(g.get("name")), f"{key}: game.name missing")

    prep = game.get("prepare_disc", {})
    check(prep.get("boot_exe") == exp["boot"], f"{key}: prepare_disc.boot_exe mismatch")
    check(exp["size"] in prep.get("known_sizes", []), f"{key}: prepare_disc known_sizes missing {exp['size']}")
    digests = list(prep.get("known_md5", [])) + list(prep.get("known_sha1", []))
    check(bool(digests), f"{key}: prepare_disc has no md5/sha1")
    disc = open(region_path(key, "DISC.md"), encoding="utf-8").read().lower()
    for digest in digests:
        check(str(digest).lower() in disc, f"{key}: DISC.md missing digest {digest}")
    check(exp["sha256"].lower() in disc, f"{key}: DISC.md missing SHA-256")
    check(exp["boot"].lower() in disc and exp["serial"].lower() in disc, f"{key}: DISC.md missing boot EXE/serial")

    gate = game.get("timing", {}).get("guest_cycle_scale_gate", {})
    check(as_hex(gate.get("addr", "")).lower() == exp["gate"].lower(), f"{key}: timing gate addr mismatch")
    check(gate.get("size") == 1 and gate.get("value") == exp["gate_value"], f"{key}: timing gate size/value mismatch")
    ws = game.get("widescreen", {})
    for entry in ws.get("cull", {}).get("keep", []):
        check(bool(re.fullmatch(r"0x[0-9A-Fa-f]{8}", entry.get("address", ""))), f"{key}: bad widescreen keep address")
        check(bool(re.fullmatch(r"0x[0-9A-Fa-f]{8}", entry.get("expected", ""))), f"{key}: bad widescreen keep expected")

    check(t.get("executable") == exp["title_exe"], f"{key}: title.executable mismatch")
    check(bool(t.get("name")), f"{key}: title.name missing")
    check(t.get("widescreen_mod") == exp["prefix"] + "enhancement.widescreen", f"{key}: widescreen_mod mismatch")
    diag = t.get("diagnostics_id") or (exp["serial"].lower() + ".diagnostics")
    check(diag == exp["diag"], f"{key}: diagnostics_id mismatch")
    check(build.get("static_overlays") is True, f"{key}: static_overlays is not true")
    check(build.get("bios_stems") == ["OpenBIOS"], f"{key}: bios_stems is not [OpenBIOS]")
    check(build.get("pgxp") is True, f"{key}: pgxp is not true")
    check(build.get("native_idle_wait_sites") == exp["idle"], f"{key}: native_idle_wait_sites {build.get('native_idle_wait_sites')} != {exp['idle']}")
    hooks = build.get("hook_sources", [])
    check(len(hooks) >= 5, f"{key}: too few hook_sources")
    for src in hooks:
        check(os.path.exists(region_path(key, src)), f"{key}: hook source missing: {src}")

    pkg_root = region_path(key, "mods", "preloaded", "packages")
    package_ids: set[str] = set()
    registered = plugin_ids_in_sources(key)
    quick_manifest = None
    for pkg in sorted(os.listdir(pkg_root)):
        manifest = load_toml(manifest_path(pkg_root, pkg))
        package_ids.add(manifest.get("id", ""))
        target = manifest.get("target", [{}])[0]
        check(target.get("game_id") == exp["serial"], f"{key}: {pkg}: target game_id is not {exp['serial']}")
        features = {f["id"] for f in manifest.get("feature", [])}
        for opt in manifest.get("option", []):
            check(opt["feature"] in features, f"{key}: {pkg}: option references unknown feature")
        for plugin in manifest.get("plugin", []):
            check(plugin["feature"] in features, f"{key}: {pkg}: plugin references unknown feature")
            pid = plugin["id"]
            if pid.startswith(exp["prefix"]) and not (pid == exp["diag"] or pid.startswith(exp["diag"] + ".")):
                check(pid in registered, f"{key}: {pkg}: plugin {pid} is not registered in src/mods")
        if manifest.get("id") == exp["prefix"] + "enhancement.quick-gadget-select":
            quick_manifest = manifest

    check(len(package_ids) == len(os.listdir(pkg_root)), f"{key}: duplicate package ids")
    check(exp["prefix"] + "enhancement.widescreen" in package_ids, f"{key}: widescreen package missing")
    check(exp["diag"] in package_ids, f"{key}: diagnostics package missing")
    check(quick_manifest is not None, f"{key}: quick-gadget package missing")
    if quick_manifest is not None:
        patches = [p for p in quick_manifest.get("patch", []) if p.get("target") == "main_exe"]
        check(len(patches) == 1, f"{key}: quick-gadget main_exe patch missing")
        if patches:
            p = patches[0]
            check(p.get("address") == int(exp["quick"][0], 16), f"{key}: quick-gadget patch address mismatch")
            check(str(p.get("expected", "")).upper() == exp["quick"][1], f"{key}: quick-gadget expected bytes mismatch")
            check(str(p.get("replace", "")).upper() == exp["quick"][2], f"{key}: quick-gadget replace bytes mismatch")

    aot = json.load(open(region_path(key, "aot", "overlays.json"), encoding="utf-8"))
    total = sum(len(img.get("files", [])) + len(img.get("members", [])) for img in aot.get("images", []))
    check(aot.get("game_id") == exp["serial"], f"{key}: overlay profile game_id mismatch")
    check(aot.get("expected_records") == exp["aot"], f"{key}: expected_records {aot.get('expected_records')} != {exp['aot']}")
    check(total == aot.get("expected_records"), f"{key}: {total} overlay records != expected_records")
    check(aot.get("bios_resident") is False, f"{key}: bios_resident must be false")
    check(str(aot.get("disc_hashes", {}).get("sha256", "")).lower() == exp["sha256"].lower(), f"{key}: overlay disc sha256 mismatch")
    check(os.path.exists(region_path(key, "seeds", "ghidra_funcs.txt")), f"{key}: seeds missing")
    version = open(region_path(key, "VERSION"), encoding="utf-8").read().strip()
    root_version = open(os.path.join(ROOT, "VERSION"), encoding="utf-8").read().strip()
    check(version == root_version, f"{key}: region VERSION {version} != root {root_version}")


def main() -> int:
    readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check(AI_DISCLAIMER in readme, "README.md: AI disclaimer missing")
    for name in ("LICENSE", "PERMISSIONS.md", ".gitmodules", "framework_pins.txt",
                 "patches/psxrecomp-local.patch", "patches/recomp-ui-local.patch",
                 "docs/UNIFIED.md"):
        check(os.path.exists(os.path.join(ROOT, name)), f"shared file missing: {name}")
    for line in ("psxrecomp", "recomp-ui"):
        check(line in open(os.path.join(ROOT, ".gitmodules"), encoding="utf-8").read(),
              f".gitmodules does not mention {line}")
    others = sorted(n for n in os.listdir(os.path.join(ROOT, "regions")) if os.path.isdir(os.path.join(ROOT, "regions", n)))
    check(others == sorted(REGIONS), f"regions directory is {others}, expected {sorted(REGIONS)}")
    for key, exp in REGIONS.items():
        check_region(key, exp)

    forbidden = {".bin", ".cue", ".iso", ".chd", ".sbi", ".mcd", ".mcr", ".exe", ".dll", ".psxmod"}
    skip = {".git", "psxrecomp", "recomp-ui", "_cache", "build", "disc", "__pycache__", ".venv"}
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in skip]
        for name in filenames:
            if os.path.splitext(name)[1].lower() in forbidden:
                problems.append("game data or binary in repository: " + os.path.relpath(os.path.join(dirpath, name), ROOT))

    if problems:
        print(f"FAIL: {len(problems)} problem(s)")
        for p in problems:
            print("  " + p)
        return 1
    print("PASS: six regions, mod wiring, overlay records, discard identities and repository hygiene are consistent")
    return 0


if __name__ == "__main__":
    sys.exit(main())