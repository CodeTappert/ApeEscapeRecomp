# Porting to another PAL language release

This repository is the **German** PAL port (`SCES-02029`). The other PAL language
builds of Ape Escape share the engine, the archive format and the overlay
loader, so the same porting pipeline applies. This document is the recipe for
those builds; [`docs/PORTING.md`](PORTING.md) has the shorter notes from the
original USA→German pass.

## The PAL language releases

From the [PSX PAL Database](https://www.psxpaldb.com/games/ape-escape/)
(checked 2026-12-14):

| Language | Serial | Notes |
| --- | --- | --- |
| English (UK / Netherlands) | `SCES-01564` | also the Dutch case (English disc) |
| French | `SCES-02028` | |
| German | `SCES-02029` | this repository (the `SCES-02029-P` Platinum pressing, see [`DISC.md`](../DISC.md)) |
| Italian | `SCES-02030` | |
| Spanish | `SCES-02031` | *Ape Escape: La Invasión de los Monos* |

Platinum, rental and special-bundle cases reuse their region's serial. If your
pressing has different digests or size, treat it as its own build. The boot EXE
name is whatever is on your disc (the German one is `SCES_020.29`); do not
assume it from the serial.

## What you need

- your own dump of the target and its matching `.sbi` (the disc is
  LibCrypt-protected);
- this repository cloned with its submodules and the toolchain — see
  [README → Build from source](../README.md#build-from-source);
- the USA reference the porting tools read:
  [mstan/ApeEscapeRecomp](https://github.com/mstan/ApeEscapeRecomp) cloned to
  `../ape-us-ref` with the extracted `SCUS_944_23` at
  `../_analysis/usa/SCUS_944_23` (the default paths in `tools/`), or adapt those
  paths in the scripts. Use a USA checkout matching the revision this port was
  derived from — the tools read its `game.toml` and
  `src/mods/ape_presentation_capture.cpp`;
- optionally your own German boot EXE for the fast-path comparison.

The German port was derived from the USA build with **non-uniform** deltas
(archive tables +0xD0, most render code +0x20, effect routines +0x60, BSS
+0x20, the gadget icon table +0xD0, some functions unchanged). Never copy a
delta to another build — match the instruction window, which is what the
`expected` words and the map tools do.

## Step 0 — does the target share the German layout?

```
python tools/compare_pal_build.py --ref <German boot EXE> --new <target boot EXE>
```

It prints the EXE headers, how many text words are identical at the same
address, and whether every configured site matches: the 46 recompiler hook
sites, the 45 presentation hook sites, the 14 widescreen `keep` sites, the
cull/bias/range sites, the idle-wait sites and the dome/gate addresses. Sites
outside the boot EXE (the title-overlay dome JAL and the phase byte in BSS) are
listed separately.

- All matching → the code layout is the same; use the [fast path](#fast-path-code-matches).
- Mismatches → use the [full path](#full-path-code-differs).

## Fast path (code matches)

If the comparison reports no mismatches, the German metadata transfers. Still do
these:

1. Fork/copy this repository.
2. Update the **disc identity**: `game.toml` `[game]` (name, id, exe, disc) and
   `[prepare_disc]` (names, sizes, MD5/SHA-1/CRC32), `DISC.md`,
   `[netplay] required_disc_fp` (or drop the netplay gate if unused), the title
   name/executable in `title.toml`, `window_title`, and the version file.
3. Update the **mod catalog**: every package's `[[target]] game_id` and
   `disc_sha256`; the diagnostics package id and the title's `diagnostics_id`
   if you rename the package prefix; the `de.*` feature/plugin ids can stay or
   be renamed consistently in the manifests, plugin sources and `title.toml`.
4. **Regenerate the overlay metadata** for the new disc (LBAs/sizes almost
   certainly differ) — see [Overlay archive and AOT profile](#overlay-archive-and-aot-profile).
5. Confirm the **phase byte** still walks the same values (`0x1A` title/attract,
   `0x03` title menu, `0x0E` card menu, `0x08`/`0x0A` transitions, `0x0B` level
   in the German build). Re-measure; see [Step 4](#step-4--runtime-checks).
6. Build, run the checks in [Step 4](#step-4--runtime-checks), then publish.

## Full path (code differs)

### 1. Prepare the target EXE and map the addresses

Run the build once (`./build.ps1 -Disc <cue> -Toolchain <toolchain> -SkipAot`);
its `generate` step prepares your disc and extracts the boot EXE to
`[prepare_disc] out_dir` (here `disc/`). Regenerate the function seeds for the
new EXE:

```
python tools/scan_jal_seeds.py disc/<target boot exe>
```

This reproduces `seeds/ghidra_funcs.txt` (entry + every JAL target in the boot
EXE; identical to the committed German file when run on the German EXE).
Overlay function starts are added by the overlay pipeline.

Then map the USA sites to the target. The tools below were written for the
German build: each has the USA and German paths at the top (or as arguments) —
point them at the target and keep the outputs in `aot/`.

| Tool | What it does | German output |
| --- | --- | --- |
| `tools/map_usa_to_de.py` | Instruction-window match of the USA hook/code sites and BSS construction sites (`US_SITES`, `US_BSS`) | `aot/usa_address_map.json` |
| `tools/derive_presentation_sites.py` | Derives the presentation hook table from the USA plugin source and the target EXE | `aot/presentation_sites.json` (45 sites) |
| `tools/port_hook_sites.py` | Finds the USA `mod_instruction_sites` in the target by instruction pattern | `aot/hook_sites.json` (some sites stay ambiguous/unresolved) |
| `tools/map_mod_sites.py` | Merges the presentation hook table and the address map into the patched `mod_instruction_sites` list | prints the list to paste into `game.toml` |
| `tools/port_presentation.py` | Rewrites the USA presentation plugin's addresses for the target (also package ids, phase gates, the masked camera constant) | `src/mods/de_presentation_capture.cpp` |
| `tools/verify_address_map.py` | Checks the map from the binaries: expected instruction words, code windows, `lui`+`addiu` reference-count symmetry | exit 0 = valid |
| `tools/dump_region.py`, `tools/scan_high_memory_refs.py`, `tools/ghidra/*` | Disassembly and BSS-construction aids | — |

After running them, review the results by hand: each `expected` word in
`game.toml` is a guard the recompiler checks at generation time, so a wrong
site fails closed rather than corrupting the game. Expect manual fixes in the
ported plugin — the German pass needed two:

- the **masked camera pointer** check `(gpr & 0x1FFFFFFF) == 0xE78E0` (the USA
  value was `0xE78C0`; the `port_presentation.py` mapping covers this one, but
  review any other masked/partial constants);
- the **phase gates** `interp_phase_allowed(phase) == 11` and the camera
  composition condition (`gpr[31] == 0x800468A8`, `gpr[4] == 0x800AF170`,
  `gpr[5] == gpr[6] == 0x800E78E0`, `gpr[19] == gpr[6]` — the German values),
  which were mapped from the USA build's rules (USA phases 2–6 / 24–25 map to
  the target's level phase).

### 2. Address classes to recreate

| What | Where | German example | How to derive |
| --- | --- | --- | --- |
| Boot image | `game.toml [game]` | load `0x80010000`, entry `0x800A3730`, text `0xA5000` | PS-X EXE header |
| Phase byte | `[timing] guest_cycle_scale_gate`, widescreen + gadget plugins | `0x800F4498` | Runtime diff (Step 4); values `0x1A`/`0x03`/`0x0E`/`0x08`/`0x0A`/`0x0B` |
| Recompiler hook sites | `[recompiler] mod_instruction_sites` | 46 addresses | `map_mod_sites.py`; verify each `expected` word |
| Geometry control/scratch frame | `[recompiler]` | `0x80044F14` (callback `ape_geometry_control_frame_allowed`) | USA `0x80044EF4` (+0x20); verify the window |
| Idle-wait sites | `title.toml [build] native_idle_wait_sites` | `0x8002E6E0`, `0x8002E728` | USA `0x8002E6C0`/`0x8002E708`, 16-word window match |
| Widescreen extents | `[widescreen.cull] screen_w_imms` / `screen_h_imms` | `0x181` / `0xF1` | Constant scan (`ghidra/FindHookSites.java`) |
| Widescreen cull sites | `slti_sites`, `bias_sites`, `range_sites` | `0x8004AB84`; 8 + 8 | USA config + window match |
| Widescreen keep sites | `[[widescreen.cull.keep]]` | 14 entries with `address`/`expected`/`result` | USA config + window match; keep the `expected` words |
| Title sky dome | `[widescreen.dome] call_sites` | `0x80136604` (title overlay member `0x180`, offset `0x604`) | Match the JAL's surrounding words (the JAL immediate relocates) |
| Gadget select | `de_quick_gadget_select_plugin.c` | pad shadow `0x800B87C0`–`0x800B87C5`, icon table `0x800B2324`, idle `0x800EC348`, slots `0x800F51C8`, held `0x800EC2F2`, unlocked `0x800F51E4` | USA analogues (pad `0x800B87A0`, icon table `0x800B2254`, idle `0x800EC328`, slots `0x800F51A8`, held `0x800EC2D2`, unlocked `0x800F51C4`); verify the addresses and the gadget block's code |
| Prop visibility | `de_prop_visibility_plugin.c` | hook `0x80071BE0` (`0x10400034`), far plane `0x800EBFEC` | USA `0x80071B80`/`0x800EBFCC`; far plane is the resident-world value (9024 at level, with the 3936 mailbox threshold in the hooked code) |
| Presentation hooks | `src/mods/de_presentation_capture.cpp` + `aot/presentation_sites.json` | 45 sites with `expected` words | `derive_presentation_sites.py` |
| Presentation constants | camera condition, scope event, water-bind | `0x800468A8`, `0x800AF170`, `0x800E78E0`, `0x80028CF0`; water-bind `0x8001F454`, `0x800639E4`, `0x800E7D20`, `0x800EC370`, `0x8001F4C8`, `0x8001F4D8` | USA plugin source + the address map; water-bind is off by default |
| Timing | `[timing] guest_cycle_scale = 2`, gate `{addr, size=1, value=0x0B}` | — | Match the phase byte and the level value |
| AOT profile | `aot/overlays.json` | 49 records (2 minigame EXEs + 47 members) | See below |

### 3. Overlay archive and AOT profile

The disc archive is `KKIIDDZZ.HED` (2048-byte descriptor table: high 12 bits =
sector count, low 20 bits = sector offset into the concatenated `DAT` + `BNS`
payload) with members `0x180`–`0x1B0`. The German layout is HED LBA 357, DAT
LBA 358 / 58,318,848 bytes, BNS LBA 28,834 / 890,880 bytes; the tool defaults
are those. Find your disc's LBAs/sizes (an ISO directory lister, or the
framework's disc prepare), then:

```
pwsh tools/parse_kkiddzz_hed.ps1 -Bin "<disc>.bin" -HedLba <lba> -DatLba <lba> -DatSize <bytes> -BnsLba <lba> -BnsSize <bytes>
python tools/extract_overlay_tables.py disc/<boot exe> --json aot/overlay_tables.json
python tools/gen_overlays_profile.py disc/<boot exe>
```

- `extract_overlay_tables.py` finds the area records `{member:u16,
  postprocess:i16, destination:u32}` (German: 186 records, destinations
  `0x8013D000` 101, `0x80154000` 57, `0x80146000` 23, `0x80136000` 5).
- `gen_overlays_profile.py` reads the mode table at `MODE_TABLE_VA`
  (`0x800AFB00` German; USA `0x800AFA30`) and writes `aot/overlays.json`.
  Update `MODE_TABLE_VA`/`MODE_BASE`/member range if the target's tables moved,
  and make sure `disc_hashes` matches the new disc. `expected_records` must
  count the two minigame PS-X EXEs too (49, not 47).
- The static shard is compiled by `./build.ps1` (without `-SkipAot`), which runs
  `psxrecomp/tools/aot_overlay_pipeline.py static` and copies
  `overlays_static*.c` into the generated tree. Without it, overlays use the
  runtime capture/fallback path — correct but slower.

`aot/` holds metadata only. Never commit payload bytes, extracted members or
generated C.

### 4. Runtime checks

Build the debug tools (`./build.ps1 -Disc ... -BuildDir build/dbg -DebugTools
-SkipAot`); the TCP server listens on `[runtime] debug_port` (4370). The wire
protocol is one JSON object per line per connection; the commands used for the
German port:

```json
{"cmd": "read_ram", "addr": "0x800F4498", "len": 2}
{"cmd": "set_input", "buttons": 49151, "frames": 5, "pad_type": 1}
{"cmd": "clear_input"}
```

`buttons` is the active-low PS1 mask (START `0xFFF7`, CROSS `0xBFFF`, DOWN
`0xFFBF` in the scripts used for this port). `read_ram` returns hex; use one
connection per read and small windows.

1. **Phase byte.** Snapshot a RAM window around the USA phase variable's mapped
   address (German `0x800F4498`, so start with `0x800F4000`–`0x800F5300`), drive
   the game through title → menu → card screen → level, and diff the snapshots.
   Look for the halfword that walks the state machine. Then update the gate in
   `game.toml`, the widescreen predicate and the gadget plugin, and set the
   presentation plugin's level phase.
2. **Widescreen**: screenshots of the title, the menu and the level; the menu
   predicate must return 4:3 for the menu phases; the dome call site and the
   keep sites control the wide corners.
3. **Interpolation**: the runtime prints `[interp]` counters (shown / prepared)
   and the window title / F overlay reports the presentation rate (`F`, or
   `PSX_FPS_TELEMETRY=1` for the title readout). Game stays at PAL 50 Hz; the
   Vulkan sampler runs near the display rate and OpenGL's render-thread path
   adds up to ~75 fps on the test machine. `render_thread` / `perf` /
   `present_ring` are useful runtime queries.
4. **Quick gadget select**: double-tap the equipped face button in level; the
   row must appear without touching the icon table or the slots.
5. **Skip FMVs** (on by default) and the **prop-visibility fix** (on by
   default): the intro FMV is muted/fast-forwarded; the far-plane read yields a
   sane value (> 3936) at level.
6. **Saves, memory card, controller rebinding** — the launcher's controller
   page must capture buttons and axes.
7. Final optimized build (`./build.ps1 -Disc ...` without `-DebugTools`), then
   `python tools/self_test.py` and
   `python tools/verify_address_map.py --us ../_analysis/usa/SCUS_944_23 --de disc/<boot exe>`
   must pass before you publish.

### 5. Publish

- Fork this repository; update `README.md`, `DISC.md`, `CHANGELOG.md`,
  `VERSION`, `title.toml` (name, executable, `widescreen_mod`), `game.toml`
  (`name`, `window_title`, ids) and the mod packages' `[[target]]` entries
  (`game_id`, `disc_sha256`, package ids/prefixes).
- Keep the engine patches (`patches/`); they are region-independent.
- Keep the no-game-data rule: no disc images, no extracted EXE/overlays, no
  generated C, no saves, no binaries. CI runs the disc-free self-test only.
- Credit [mstan/ApeEscapeRecomp](https://github.com/mstan/ApeEscapeRecomp) under
  its licence and keep [`src/mods/NOTICE.md`](../src/mods/NOTICE.md) accurate.

## Pitfalls and lessons

- **Deltas are not uniform.** Code and data move by different amounts; BSS never
  transfers. Instruction words (`expected`) are the guard — verify them.
- **JAL immediate relocation.** A call site's word changes with its target; match
  the surrounding instruction window (dome call site, idle-wait sites).
- **Masked/partial pointers.** The camera constant is checked as
  `gpr & 0x1FFFFFFF == 0xE78E0`; a plain address-replacement pass can miss it.
- **Phase gates.** USA phases 2–6 (and 24–25) became the German level value
  `0x0B`; re-measure the target's values instead of copying.
- **Tool defaults are German.** `map_mod_sites.py`, `derive_presentation_sites.py`,
  `gen_overlays_profile.py` and `parse_kkiddzz_hed.ps1` have German paths,
  LBAs, `MODE_TABLE_VA` or serials at the top. Adapt them; keep their outputs in
  `aot/`.
- **The overlay tables are literal data.** Update the archive LBAs/sizes, the
  mode table address, the profile's `disc_hashes` and the record count.
- **LibCrypt.** The `.sbi` must match the region's disc, beside the cue.
- **Overlay cache.** The German port's AOT profile was built for `SCES-02029`;
  re-run the pipeline for the target — a stale profile does not compile against
  a different disc.
- **New helpers.** `tools/scan_jal_seeds.py` and `tools/compare_pal_build.py`
  were added with this guide; the first regenerates the seed list, the second
  answers Step 0.

## What is region-independent

The plugin logic, the framework patch, `build.ps1`, `package.ps1`, the CI
workflow, `tools/self_test.py`, `tools/scan_jal_seeds.py` and
`tools/compare_pal_build.py`. The region-specific parts are the addresses,
disc identity, phase values, overlay tables and the package/title ids.
