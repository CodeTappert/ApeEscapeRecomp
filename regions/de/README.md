# Ape Escape (Germany) for PSXRecomp

A German-release (PAL, `SCES-02029`) port of *Ape Escape* built on
[PSXRecomp](https://github.com/RetroPortingToolKit/psxrecomp), bringing the
feature set of the USA project
[ApeEscapeRecomp](https://github.com/mstan/ApeEscapeRecomp) (`SCUS-94423`) to
this regional build.

The game's MIPS code is recompiled ahead of time into native C and compiled
into a real Windows program that runs the game's own logic on a simulated PS1
(GPU, SPU, GTE, CD, memory cards) with the recompiled OpenBIOS as the kernel.

## No game data in this repository

This repository contains configuration, tooling, ported mod sources and
documentation only. It does **not** contain, and must never contain:

- the disc image (`.bin` / `.cue` / `.iso` / `.chd`)
- the extracted boot executable or any overlay/minigame executable
- textures, audio, video, fonts or any other game asset
- generated/recompiled game C (`build/generated/**`) or overlay caches
- `.sbi` subchannel companions

You must supply your own lawfully obtained dump. [`DISC.md`](DISC.md) records the
exact identity this project is built and verified against. `.gitignore` enforces
the list above; keep it that way in any fork.

## Features

- **Widescreen** (16:9 / 21:9 / fit-to-screen) through the game's own projection,
  with the German cull/keep sites, a 4:3 native-menu predicate and the title sky
  dome.
- **Geometry interpolation** — extra in-between frames on top of the native
  50 Hz cadence, with PGXP source tracking. Works on both backends: the Vulkan
  sampler thread presents at the display rate (~165 fps on the test machine),
  OpenGL's render-thread path adds frames up to ~75 fps.
- **Quick gadget select** — double-tap the equipped face button to open the
  gadget row.
- **Skip FMVs** — mute and fast-forward full-motion videos; the game still
  reaches its normal end-of-movie path (on by default).
- **Prop visibility fix** — mailbox render distance follows the current
  resident-world far plane (on by default).
- **PGXP** — geometry correction and perspective texturing on by default.
- **AOT overlay cache** — 49 records, 46,796 audited static variants.
- **Controller** — Xbox pad via an XInput→SDL bridge; buttons, D-pad, sticks and
  L2/R2 rebind in the launcher; deadzone tuned to the game's own handling.
- **Memory cards, FMV/XA audio and boot** — working.
- **FPS overlay** — `F` shows `Game 50 FPS 1.00x | Present <rate> FPS`; the
  present rate includes interpolated frames.

## Download

This repository contains **no executable and no recompiled game code**. A
playable build is produced locally from your own lawfully obtained `SCES-02029`
dump with the steps under [Build from source](#build-from-source); the
recompiled code is a derivative of that disc and is not distributed here.

## Requirements

- Windows x64 (the port was developed there; the framework also supports
  Linux/macOS)
- A `SCES-02029` dump and, because the disc is LibCrypt-protected, a matching
  `.sbi` beside the cue
- To build: Git, Python 3.11+, the `cmake-clang-v1-windows-x64` toolchain pack
  from
  [RetroPorting-Toolchains](https://github.com/RetroPortingToolKit/RetroPorting-Toolchains/releases),
  the engine submodules (see [Build from source](#build-from-source)) and
  optionally the
  [Vulkan SDK](https://vulkan.lunarg.com/) for the Vulkan renderer (OpenGL works
  without it)
- Optional, for the porting tools: a `SCUS-94423` dump of your own if you want
  to re-derive or re-verify the USA→German address map

## Usage

1. Build the port for your own disc (see
   [Build from source](#build-from-source)) and start `ApeEscapeRecompDE.exe`;
   the launcher opens.
2. Select your `Ape Escape (Germany)` cue; the matching `.sbi` must sit beside
   it. Press **Play**.
3. On the launcher's **Mods** page, enable widescreen / geometry interpolation
   / quick gadget select as you like. Skip FMVs and the prop-visibility fix are
   on by default.
4. In game, press **F** to toggle the FPS overlay. The `Present` figure includes
   interpolated frames; the game itself stays at its PAL 50 Hz cadence.
5. Rebind the controller on the launcher's controller page.

If the game stops at the anti-piracy check, the `.sbi` is missing or does not
match the cue.

## Known limitations

- PAL 50 Hz timing is authentic; the game is ~17 % slower than the NTSC release
  by design.
- The port targets `SCES-02029` only; other regional builds need their own
  address map.
- On OpenGL the extra frames are limited by the render thread's throughput
  (~75 fps steady on the test machine, briefly dropping when the present slots
  are busy); Vulkan's sampler thread sustains the display rate.
- The FPS overlay reads a one-second rolling average, so startup/loading spikes
  and momentary slot drops show up briefly (e.g. 0 right after a load).
- Building and running need your own `SCES-02029` dump and `.sbi`. There is no
  one-click builder or installer — see [Build from source](#build-from-source).

## Build from source

This is the supported way to get a playable build: there is no one-click
builder or installer. A build needs the game's boot executable **and** the
disc's overlay archive, so the build script takes your full disc image (the
runtime needs it anyway for textures, audio and levels). The PSXRecomp
engine checkouts come as git submodules; the compiler toolchain is a separate
download, which is why this is a developer-side step.

### Steps

1. Install **Git**. Python 3.11+ is bundled in the toolchain below.
2. Download the toolchain pack
   [`cmake-clang-v1-windows-x64.zip`](https://github.com/RetroPortingToolKit/RetroPorting-Toolchains/releases/latest)
   and extract it, e.g. to `C:\retcomm-toolchain`. It must contain
   `bin\cmake.exe` and `python\python.exe`.
3. Clone this repository — the engine checkouts come with it as git submodules
   at the pinned commits:

   ```powershell
   git clone --recursive https://github.com/CodeTappert/ApeEscapeRecompDE
   cd ApeEscapeRecompDE
   ```

   If you cloned without `--recursive`, run
   `git submodule update --init --recursive`. The pins are recorded by the
   submodules and listed in [`framework_pins.txt`](framework_pins.txt) for
   reference.

4. Dump your `SCES-02029` disc to cue/bin and put the matching `.sbi` beside the
   cue. [`DISC.md`](DISC.md) lists the digests to check against. Without the
   `.sbi` the game can stop at the anti-piracy check.
5. Optional: install the [Vulkan SDK](https://vulkan.lunarg.com/) and set
   `$env:VULKAN_SDK = "C:\VulkanSDK\<version>"` to compile the Vulkan renderer;
   without it the build uses OpenGL only.
6. Build:

   ```powershell
   ./build.ps1 -Disc "D:\dumps\Ape Escape (Germany).cue" -Toolchain "C:\retcomm-toolchain"
   ./package.ps1    # optional: -> dist\ApeEscapeRecompDE-<version>-win64.zip
   ```

   This regenerates the game's recompiled C from your disc, compiles the static
   overlay shard, builds the runtime and stages the DLLs. On the development
   machine it takes roughly 5–10 minutes and produces a ~600 MB build tree
   (`build\opt`).
7. Start `build\opt\ApeEscapeRecompDE.exe`, select the cue in the launcher, pick
   your mods and press **Play**. See [Usage](#usage).

`build.ps1` applies the port's engine patches to the pinned submodules
(idempotently):
[`patches/psxrecomp-local.patch`](patches/psxrecomp-local.patch) carries the
XInput fallback bridge and the OSD present-rate handling;
[`patches/recomp-ui-local.patch`](patches/recomp-ui-local.patch) carries the
controller bind capture that works with a bridged pad. Keep the engine
checkouts as git submodules; a copied folder without `.git` does not get the
patches.

Linux: PSXRecomp itself supports Linux and a `cmake-clang-v1-linux-x64.zip`
toolchain pack exists, but this port's build script is Windows-only and the
Linux build has not been tested for this title. Use the framework's
`title.py build` command with that toolchain if you want to try it; reports of
success or failure are welcome.

### How it works

| File | Purpose |
| --- | --- |
| [`game.toml`](game.toml) | Disc identity and hashes, recompiler seeds/sites, video, controller, widescreen, timing and debug-port config. |
| [`title.toml`](title.toml) | Title declaration for the shared build entry: hook sources, PGXP build, static overlays, OpenBIOS. |
| [`src/mods/`](src/mods) | Host-side plugins: widescreen, presentation capture, gadget select, skip FMVs, prop visibility, unlocked defaults. |
| [`mods/preloaded/`](mods/preloaded) | Launcher mod packages: widescreen, geometry interpolation, quick gadget select, skip FMVs, prop visibility, diagnostics. |
| [`aot/`](aot) | Overlay recipes, hook-site table and the USA→German address map (metadata only). |
| [`seeds/`](seeds) | Function-start seeds for the recompiler. |
| [`tools/`](tools) | Disc parsing, overlay extraction, address mapping, verification and Ghidra scripts. |
| [`docs/`](docs) | Feature matrix, porting method and the [PAL porting guide](docs/PORTING_PAL.md); [`DISC.md`](DISC.md) records the disc identity. |
| `psxrecomp/`, `recomp-ui/` | Engine submodules pinned by the repository; `build.ps1` patches them. |
| [`patches/`](patches) | Engine-side patches applied on top of the pinned submodules. |
| [`VERSION`](VERSION) / [`CHANGELOG.md`](CHANGELOG.md) | Version (used by `package.ps1` and the build stamp) and the project changelog. |

### CI

[CI](.github/workflows/ci.yml) runs the disc-free self-test on pushes to
`develop` and `main` and on pull requests. The engine submodules are checked
out at their pins, so a broken pin fails the run as well. CI does not build or
publish anything: no binaries, no releases — the playable build is local (see
above).

## Contributing

Contributions of all kinds are welcome: bug reports, feature ideas and code.

- **Issues**: open an
  [issue](https://github.com/CodeTappert/ApeEscapeRecompDE/issues) for bugs or
  ideas. The disc serial, launcher settings (renderer, mods) and the build you
  used make it much easier to help.
- **Pull requests**: please target the **`develop`** branch (not `main`, that's
  the release branch).
- **Setup**: `git clone --recursive`, install the toolchain and run `build.ps1`;
  CI must be green.
- **Not sure?** Open a draft PR or an issue and ask, happy to help.

## License

PolyForm Noncommercial 1.0.0, see [LICENSE](LICENSE). The ported mod sources
derive from [mstan/ApeEscapeRecomp](https://github.com/mstan/ApeEscapeRecomp)
under the same licence; [`src/mods/NOTICE.md`](src/mods/NOTICE.md) records
provenance. *Ape Escape* is © Sony Interactive Entertainment; no game content,
game data or recompiled game code is distributed here.

## AI usage

This project was written with the help of AI coding assistants. All changes are reviewed and tested by the maintainer.
