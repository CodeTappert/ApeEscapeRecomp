# Ape Escape Recompiled — unified launcher for all six releases

A static recompilation of Ape Escape (PlayStation) on the PSXRecomp framework.
One launcher package covers the German, Europe, France, Spain, Italy and USA
releases: pick your disc in the launcher and it identifies the disc and hands
off to the matching backend. All six backends share the same engine, patches,
launcher UI and mod set.

This project was written with the help of AI coding assistants. All changes are reviewed and tested by the maintainer.

**The repository contains no game data.** No disc image, no extracted
executable, no BIOS dump, no compiled game code and no mod binary is included.
Build everything locally from your own legally obtained disc.

## Credits

- The USA port and its mod sources — the widescreen plugin, geometry
  interpolation, Quick Gadget Select by mthsk, skip FMVs, prop visibility and
  the BIOS/HLE work — originate in
  [ApeEscapeRecomp](https://github.com/mstan/ApeEscapeRecomp) by Matthew
  Stanley and contributors. Its PolyForm Noncommercial license and additional
  permissions are preserved in `LICENSE` and `PERMISSIONS.md`.
- The German, Europe, France, Spain and Italy ports, the unified launcher and
  the USA port onto this framework were built for this repository.
- [PSXRecomp](https://github.com/RetroPortingToolKit/psxrecomp) and recomp-ui by
  RetroPortingToolKit, and OpenBIOS (MIT).
- Ape Escape is © Sony Computer Entertainment Inc. and its regional publishers.
  This project is not affiliated with or endorsed by Sony.
- The mod packages carry their own notices (`regions/*/src/mods/NOTICE.md`,
  `regions/us/mods/preloaded/README.md`).

## Supported releases

| Region | Serial | Data track | SHA-256 | Backend |
|---|---|---|---|---|
| Germany | `SCES-02029` | 427,320,768 | `42c6f319030249a9eb06133aadb0daab2a8b1294d9db889b85edd5066b920ef6` | `ApeEscapeRecompDE.exe` |
| Europe | `SCES-01564` | 427,198,464 | `53163e5a00ee0947c56e5b22d7c4e0bf564b459b791ce27603c61bf6e6a3df16` | `europe/ApeEscapeRecompEU.exe` |
| France | `SCES-02028` | 426,833,904 | `b823ad888d3e623363cba2205850cba5ed7b6626058f6a008bcaff48eee5569e` | `france/ApeEscapeRecompFR.exe` |
| Spain | `SCES-02031` | 427,320,768 | `789e98c2d0153feb0b58acce085fefb999705083494c4a109bf26f4e0b976847` | `spain/ApeEscapeRecompES.exe` |
| Italy | `SCES-02030` | 426,791,568 | `cd4cd892a90a08d5a126d0cdb35f486e12edde7bf91639d5ed02b07bede47981` | `italy/ApeEscapeRecompIT.exe` |
| USA | `SCUS-94423` | 432,238,800 | `1ae17e78ebb8c782c7c1785b0a0bd7b0ee28235b8a0c83c8df887129899a852a` | `usa/ApeEscapeRecompUS.exe` |

Full disc identities (boot EXE, entry point, MD5/SHA-1/CRC32) are in
`regions/<region>/DISC.md`. The `.cue`+`.bin` dumps need the matching `.sbi`
for the PAL releases, placed next to the `.cue`; the `.sbi` files are not
distributed here.

## Mods

The launcher exposes the shared mod set in each backend:

- **Ape Escape Widescreen** — 16:9, 21:9 or Adaptive.
- **Geometry Interpolation** — intermediate camera/model/terrain frames
  (present at display rate or 60 FPS).
- **Quick Gadget Select** — the Ape Escape 2/3 style face-button gadget row.
- **Skip FMVs**, **Prop Visibility**, and optional **diagnostics** (OSD and
  recording).
- Settings for internal resolution, texture filtering, PGXP and the controller.
  The XInput fallback bridge lets USB pads that SDL does not enumerate work
  (including the bind capture in the launcher).

The USA region uses the upstream `ape.*` core packages (the same features) plus
the framework's built-in extras (8 MB RAM, HD textures, input recording /
playable replays, bezel). The USA build is OpenBIOS-only: no developer
SCPH1001 image is needed.

## The launcher

Build the package with `package-all.ps1`. The package root holds the entry
backend (Germany by default), the other backends under `europe/`, `france/`,
`spain/`, `italy/`, `usa/`, and `regional-launch.toml`. The entry launcher
reads the disc, checks serial + data-track size + SHA-256, and starts the
matching backend; the choice is remembered in `europe-selection.toml`. The
backend opens the same launcher UI with the disc preselected — press Launch to
play (or set `skip_launcher` in that backend's `settings.toml` to go straight
into the game). Any backend can also be started directly as a standalone app.

## Requirements

- Windows 10/11 x64. The regional handoff (the catalog's process spawn) is
  Windows-only in the current framework pin; each backend itself is built by
  PSXRecomp.
- Your own legally obtained disc as `.cue` + `.bin` (do not convert to a
  2048-byte ISO — that drops the XA sectors used for FMV/audio).
- PAL discs: the matching `.sbi` beside the `.cue`.
- OpenBIOS is built into the binary. A retail SCPH1001 BIOS can optionally be
  selected in the launcher.

## Build

Prerequisites: the PSXRecomp/RetroPorting toolchain (the LLVM-MinGW + CMake
distribution used for the other PSXRecomp titles) and Python 3.11+ in that
toolchain. No toolchain is downloaded by this repository.

```powershell
git clone --recursive https://github.com/CodeTappert/ApeEscapeRecomp.git
cd ApeEscapeRecomp

# one build per release you own (disc = your own legally dumped cue)
pwsh ./build.ps1 -Region de -Disc "D:\dumps\Ape Escape (Germany).cue" -Toolchain "C:\retcomm-toolchain"
pwsh ./build.ps1 -Region eu -Disc "D:\dumps\Ape Escape (Europe).cue"  -Toolchain "C:\retcomm-toolchain"
pwsh ./build.ps1 -Region fr -Disc "D:\dumps\Ape Escape (France).cue"  -Toolchain "C:\retcomm-toolchain"
pwsh ./build.ps1 -Region es -Disc "D:\dumps\Ape Escape (Spain).cue"   -Toolchain "C:\retcomm-toolchain"
pwsh ./build.ps1 -Region it -Disc "D:\dumps\Ape Escape (Italy).cue"   -Toolchain "C:\retcomm-toolchain"
pwsh ./build.ps1 -Region us -Disc "D:\dumps\Ape Escape (USA).cue"     -Toolchain "C:\retcomm-toolchain"

# assemble the unified launcher
pwsh ./package-all.ps1
```

`build.ps1` applies the repository's engine patches, generates the game code,
builds the static overlay shard from your disc and links the backend at
`regions/<region>/build/opt/`. Do not commit anything under `build/`, `disc/`
or `_cache/`. If you only own one disc, build that region and run its exe
directly (e.g. `regions/us/build/opt/ApeEscapeRecompUS.exe`); the unified
catalog is only needed to launch several regions from one package.

`package-all.ps1 -Regions de,us -Entry us` builds a subset; the entry backend is
the exe at the package root. The script refuses to include any disc data, save
file or `.sbi`.

## Self-test

```powershell
python tools/self_test.py
```

The test checks the six region configurations, mod wiring, quick-gadget
patch guards, overlay record counts, discard identities, the shared patches
and that no game data or binaries are present. CI runs only this self-test.

## Repository layout

```
regions/<de|eu|fr|es|it|us>/   title.toml, game.toml, mods, overlay profile, seeds, DISC.md
patches/                        local engine patches (applied by build.ps1)
tools/                          self-test and porting/analysis helpers
docs/                           unified launcher and porting notes
build.ps1                       region-aware build
package-all.ps1                 unified launcher package
```

## License

The code is licensed under the PolyForm Noncommercial License 1.0.0
(`LICENSE`). The additional permissions from the upstream ApeEscapeRecomp USA
project are preserved in `PERMISSIONS.md`. Ape Escape and its assets remain the
property of Sony Computer Entertainment Inc. and its regional publishers.