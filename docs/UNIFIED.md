# Unified launcher — developer notes

This repository holds all six regions, one engine pin (the `psxrecomp` and
`recomp-ui` submodules) and one launcher toolchain. Each region is a complete
title project under `regions/<key>`; `build.ps1 -Region <key>` builds it into
`regions/<key>/build/opt`; `package-all.ps1` assembles the launcher.

## Region records

| key | serial | state base | BSS vs German | in-image | phase gate | native idle-wait sites | quick-gadget patch | AOT records |
|---|---|---|---|---|---|---|---|---|
| de | `SCES-02029` | `0x800EC200` | — | — | `0x800F4498 == 0x0B` | `0x8002E6E0` / `0x8002E728` | `0x80063BCC` `F2C24380`→`948F0108` | 49 |
| eu | `SCES-01564` | `0x800EC2A0` | +0xA0 | +0x10 | `0x800F4538 == 0x0B` | `0x8002E780` / `0x8002E7C8` | `0x80063BCC` `92C34380`→`948F0108` | 50 |
| fr | `SCES-02028` | `0x800EC2C0` | +0xC0 | +0x20 | `0x800F4558 == 0x0B` | `0x8002E7A0` / `0x8002E7E8` | `0x80063BCC` `B2C34380`→`948F0108` | 49 |
| es | `SCES-02031` | `0x800EC2B0` | +0xB0 | +0x20 | `0x800F4548 == 0x0B` | `0x8002E790` / `0x8002E7D8` | `0x80063BCC` `A2C34380`→`948F0108` | 50 |
| it | `SCES-02030` | `0x800EB920` | −0x8E0 | −0x950 | `0x800F3BB8 == 0x0B` | `0x8002DD90` / `0x8002DDD8` | `0x8006327C` `12BA4380`→`408D0108` | 49 |
| us | `SCUS-94423` | `0x800EC1E0` | −0x20 | −0xD0 | `0x800F447C == 0x03` | `0x8002E6C0` / `0x8002E708` | `0x80063B6C` `D2C24380`→`7C8F0108` | 49 |

The far plane is `state_base − 0x214`; the gadget variables are
`state_base + 0xF2` (held), `+0x148` (idle), `+0x8FC8` (slots),
`+0x8FE4` (unlocked). The USA's top-level state is the halfword at
`0x800F4470` (`0x1A` title/attract, `0x03` menu, `0x08`/`0x0A` transitions,
`0x0B` level, `0x0E` card); its transition phase byte is `0x800F447C`
(`3` playing, `4` nearby, `5` loaded) and gates the timing scale at `3`. The
PAL plugins gate on their state byte values.

## The catalog and the package

`package-all.ps1` writes `regional-launch.toml` at the package root with one
profile per region (`id` = serial, `sha256`/`size` = the data track, `backend`
= the relative backend exe). The entry launcher identifies the picked disc and
spawns the matching backend with `--disc`; the choice is remembered in
`europe-selection.toml`. Probes: `--regional-probe`, `--regional-exec-probe`,
`--regional-select-only`.

## The USA region on this framework

- The USA title/game config uses this repository's schema. The upstream
  `title.toml`'s netplay and geometry-control contract features
  (`generated_files`, `hash_headers`, `implementations`, the netplay profile)
  are not used; the netplay profile source is excluded and the presentation
  source compiles with the geometry-control macro undefined. The upstream
  `[audit]` section and the USA site/seeds/timing/widescreen values are kept.
- The USA mod sources are the upstream `ape_*` sources. The core packages
  (`ape.enhancement.*`, `ape.fix.prop-visibility`, `ape.diagnostics`) are the
  upstream's; the framework's built-in extras (8 MB RAM, HD textures, input
  recording/playable replays, bezel) are staged by the engine.
- The USA overlay profile is 49 records with `bios_resident = false`. The
  upstream 50-record profile included a BIOS-resident recipe that needs a
  developer `SCPH1001.BIN`; this build is OpenBIOS-only and the BIOS-resident
  overlay runs through the runtime fallback. No developer SCPH1001 image is
  required.
- The USA runtime window title is `Ape Escape (USA) Recompiled`; the executable
  is `ApeEscapeRecompUS.exe`; the diagnostics id is `ape.diagnostics`.
- **Quick-gadget row fix:** the upstream `ape_quick_gadget_select_plugin.c`
  added the widescreen reveal to the row's right edge
  (`display_width + reveal`), which pushed the row off the right edge in the
  384-wide mode. The German/PAL plugin had already removed it
  (`row_right = display_width − margin; row_left_limit = margin`); the USA
  region uses the same fix.

## Native idle-wait sites

The per-region EU/FR/ES/IT title files still carried the German
`native_idle_wait_sites` after the earlier port; the unified region folders use
the regions' own addresses (table above), and `tools/self_test.py` checks them.

## Verified

- All six debug builds boot to their own title screens and reach a level with
  the full mod set. At the level the far plane reads `0x2340`, gadget slots
  `0x00ffff0100ffff01`, unlocked `0x03`, pad `0x735affff8080`, icon
  `0xe0603b72` and lens `0x00100000` at each region's addresses.
- The USA quick-gadget patch instruction at `0x80063B6C` reads `7c8f0108`
  in RAM after the guarded patch.
- The catalog probes on the earlier combined package matched all six discs and
  the real handoff opened the Europe backend's launcher with the controller
  detected. `package-all.ps1` in this repository requires the per-region builds
  of this layout.
- `python tools/self_test.py` passes.

## Porting

The per-region disc identities are in `regions/<key>/DISC.md`; the earlier
single-title porting notes are in `docs/PORTING.md` and `docs/PORTING_PAL.md`
(their paths refer to the old single-title layout; the region files are the
same under `regions/<key>`). Use the addresses in the table above when adding or
verifying a region.