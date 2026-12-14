# Feature parity with the USA port

> This document is the chronological engineering log of the port. The table
> below is the current matrix; later sections record the history and may
> describe states that were superseded by later entries.

Reference: [ApeEscapeRecomp](https://github.com/mstan/ApeEscapeRecomp) (USA,
`SCUS-94423`). This port targets the German release `SCES-02029`.

| Feature | USA | Germany | Notes |
|---|---|---|---|
| Boot / BIOS handoff | yes | **yes** | recompiled OpenBIOS, ~5 s |
| Gameplay + saves | yes | **yes** | standard `.mcd` cards |
| FMV + XA audio | yes | **yes** | clean on the optimized build |
| Controller (incl. rebinding) | yes | **yes** | XInput bridge for SDL enumeration + poll-based bind capture |
| Precompiled overlay cache | 47 overlays + 2 minigame EXEs | **47 + 2** | 46,796 audited variants, `aot/overlays.json` |
| PGXP | optional | **on by default** | `geometry_correction`, `perspective_texturing` |
| Controller deadzone tuning | yes | **yes** | `deadzone 3277`, `anti_deadzone 5376` |
| Skip FMV | yes (mod) | **yes** | `de.enhancement.skip-fmvs` calls `psx_mod_set_auto_skip_fmv(1)`; defaults on |
| Prop visibility fix | yes (mod) | **yes** | `de.fix.prop-visibility`; German hook `0x80071BE0`, far plane `0x800EBFEC` |
| Release packaging | yes | **yes** | `package.ps1` stages exe + DLLs + OpenBIOS + assets, refuses disc data |
| Widescreen 16:9 / 21:9 | yes | **yes** | German projection/cull/keep sites, menu predicate, title sky dome; verified in game |
| 60 fps geometry interpolation | yes | **yes** | PGXP build + ported capture plugin; extras verified on Vulkan (~165 fps) and OpenGL (~75 fps) |
| Quick gadget select mod | yes | **yes** | double-tap the equipped face button; verified in game |
| Gameplay-gated cycle scale | yes | **yes** | German gate byte `0x800F4498` (US `0x800F447C`) |

## Porting notes

- **Address sites**: every site in the USA `game.toml` is an absolute address
  (`cull.keep`, `mod_instruction_sites`, GTE packet ends). All of them were
  located in `SCES_02029` by instruction-window matching; the recompiler's
  byte-guarded expectations make a wrong site fail closed rather than corrupt.
  `tools/verify_address_map.py` re-checks the map against both dumps.
- **Runtime observation channel**: the runtime compiles a TCP debug server when built with `-DPSX_DEBUG_TOOLS=ON`; it listens on `127.0.0.1:4370` and `read_ram` returns RAM as hex (use 64 KiB blocks, one connection per read — larger reads abort the socket). `game.toml` needs `[runtime] debug_port = 4370`.
- **Timing gate**: the German phase byte is `0x800F4498` (USA `0x800F447C`):
  `0x1A` title/attract, `0x03` title menu, `0x0E` memory-card menu,
  `0x08`/`0x0A` transitions, `0x0B` in level. It feeds both the
  `guest_cycle_scale` gate and the widescreen native-menu predicate.

## Build

`./build.ps1 -Disc <cue> -Toolchain <cmake-clang-v1>` reproduces everything:
emitters, game C, the audit-verified overlay shard, the runtime, and the
llvm-mingw DLL staging.

## Ghidra workflow (widescreen/hook sites)

A headless Ghidra 12.2 database of the German EXE is the working tool for the
remaining per-site features:

```sh
analyzeHeadless <proj> ApeDE -import disc/SCES_020.29 \
  -loader BinaryLoader -loader-baseAddr 0x80010000 \
  -processor "MIPS:LE:32:default"          # ~67 s analysis

analyzeHeadless <proj> ApeDE -process SCES_020.29 -noanalysis \
  -scriptPath tools/ghidra -postScript FindHookSites.java 0x181 0xF1
```

`FindHookSites.java` reports functions that reference the 385 (0x181) and 241
(0xF1) screen extents. On this build: **20 functions**, e.g.

```
FUN_800426e4  0xF1  site 80042764
FUN_80044f14  0x181 site 80045480
FUN_80045714  0x181 sites 80044b54, 80044df8
FUN_80067838  0xF1  sites 80067894, 800678a0
```

These are candidates for the USA port's cull/FOV hooks; each needs instruction-
level verification before it becomes a `game.toml` site. Note that Jython is not
bundled in Ghidra 12 — scripts must be Java (or PyGhidra).
### Widescreen (round 11)

The German build's render funnel tests screen X against 385 (`slti ...,0x181`) at
17 sites and Y against 241 (`lbu ...,0xf1`). `game.toml` now enables the
framework's generic widescreen path with:

```toml
[widescreen]
offer = true
gte_game_mode = true
native_wide = false
auto_ui_squash = true

[widescreen.cull]
auto_screen_x = true
screen_w_imms = ["0x181"]
screen_h_imms = ["0xF1"]
slti_sites = ["0x8004AB84"]
```

`0x8004AB84` is the site corresponding to the USA config's `0x8004AB64`
(+0x20). A full `generate` + rebuild accepts it (the framework validates that
each listed site really holds an `slti`), and 4:3 output is untouched by
construction. What is **not** established is how the widened view looks: the
USA port also carries 14 `cull.keep` entries and bias/range sites that this
build does not yet have, so distant geometry may pop at 16:9. Needs a visual
pass before it can be called done.

### Ghidra address caveat

Importing the PS-X EXE as a raw binary at `0x80010000` places the 2 KiB file
header at `0x80010000`, so Ghidra's addresses are `+0x800` relative to true
virtual addresses. Subtract `0x800` (or import at `0x8000F800`).
### Cull participation sites (round 14)

All **14** USA `cull.keep` entries transfer at **+0x20**, not the +0xD0 the data
tables use, and every instruction word matches byte-for-byte:

```
USA 0x80043D70 (0x0062102A) -> DE 0x80043D90   terrain grid
USA 0x80043D94 (0x28821001) -> DE 0x80043DB4   terrain grid
USA 0x80017228 (0x0082102A) -> DE 0x80017248   model funnel
... 11 more
```

They are declared as `[[widescreen.cull.keep]]` entries with the same
`result` values. Earlier shift tests only tried +0xD0 and +0x0, which is why
this looked non-transferable.

The remaining visible defect at 16:9 is the gadget-selection overlay drawing
through the widened path (green panel, duplicated icons, clipped text) — that
needs the USA presentation corpus and the menu predicate, not these keeps.
### Address-transfer rules (measured)

| Site class | Delta from USA | Evidence |
|---|---|---|
| Archive/loader data tables | **+0xD0** | HED/area/mode tables, 186 records |
| Render cull functions (`cull.keep`, `slti_sites`) | **+0x20** | 14/14 keep words match; `slti_sites` 0x8004AB64 -> 0x8004AB84 |
| Gadget-select block | **not +0x20** | USA `0x80063B6C` is `lb v1,-0x3D2E(v0)`; German `0x80063B8C` is `sll a0,a0,4` |
| BSS variables | **different or absent** | `0x800B87A0` (USA pad shadow) and `0x800F51A8` (gadget slots) read `00` in the German build |

So no single shift applies. Each code site has to be verified by its instruction
word (which the framework does at codegen), and each BSS variable has to be
located at runtime — the USA plugin constants cannot be reused.

### Menu-state predicate

The USA widescreen plugin keeps menus 4:3 with
`psx_mod_read_half(0x800F4470) == 0x0E`. In the German build `0x800F4470` reads
`0`, and a scan of `0x800F4000-0x800F5300` finds `0x0E` only at `0x800F47E4`,
`0x800F4884`, `0x800F4924` (three identical values, unchanged by input) — those
look like table entries, not a state variable. Locating the real one needs a
live sample while the card menu is open.
### Live state sampling (round 15)

Driving the title with the debug server (`set_input`, DualShock pad type) and
diffing `0x800F4000-0x800F5300` across transitions gave:

| Address | title | after Start | after Cross |
|---|---|---|---|
| `0x800F4498` | `0x1A` | `0x03` | `0x1A` |
| `0x800F4474` | `0x00` | `0x02` | — |
| `0x800F44B4` | `0x00` | `0x05` | — |
| `0x800F44CC` | `0x00` | `0x09` | — |
| `0x800F47E4` | `0x00` | `0x0E` | `0x0E` |
| `0x800F4884` | `0x00` | `0x0E` | `0x0E` |
| `0x800F4924` | `0x00` | `0x0E` | `0x0E` |

The three `0x0E` values sit 0xA0 apart and behave like three save-slot records,
not a single dispatcher state. `0x800F4498` is the best single-variable
candidate (`0x1A` at the title, `0x03` in the menu, back to `0x1A` after Cross),
but it matches neither the USA address (`0x800F4470`) nor its value (`0x0E`).

Confirmation needs one sample with the **load menu** open; the predicate should
not be guessed because a wrong halfword silently disables widescreen in
gameplay.
### Screen/phase variable found (round 16)

Driving a new game through the debug server (Start -> Down -> Cross -> skip
dialogue) walks one halfword through the whole state machine:

```
0x800F4498: 0x1A (title/attract) -> 0x03 (menus) -> 0x08 -> 0x0A -> 0x0B (in level)
```

That is the same role the USA build gives `0x800F447C`, and it is now used for
both features:

```toml
[timing]
guest_cycle_scale = 2
guest_cycle_scale_gate = { addr = 0x800F4498, size = 1, value = 0x0B }
```

and the widescreen plugin's native-scene predicate:

```c
static int de_native_menu(void) {
    return psx_mod_read_half(0x800F4498u) == 0x0003u;
}
```

Menus therefore render composed 4:3 while gameplay stays wide, and the cycle
scale only applies in level. Both are built in; the values were measured, not
guessed, though the gate still needs a play test to confirm 0x0B is the level
state and not the briefing.
### Quick gadget select — ported, not yet linkable (round 18)

The plugin source is ported with German addresses:

| Symbol | USA | Germany | Evidence |
|---|---|---|---|
| screen/phase | `0x800F447C` | `0x800F4498` | live state walk |
| pad shadow id | `0x800B87A0` | `0x800B87C0` | RAM scan for `73 5A`; reads `73 5A FF FF 80 80 80 80` |
| face buttons | `0x800B87A3` | `0x800B87C3` | pad shadow +3 |
| right stick X/Y | `0x800B87A4/A5` | `0x800B87C4/C5` | pad shadow +4/+5 |
| held gadget | `0x800EC2D2` | `0x800EC2F2` | code reads `lb v1,-0x3D0E(v0)` at `0x80063BCC` |
| gadget slots | `0x800F51A8` | `0x800F51C8` | +0x20 |
| unlocked mask | `0x800F51C4` | `0x800F51E4` | +0x20 |
| icon table | `0x800B2254` | `0x800B2274` | +0x20, holds plausible u/v/clut pairs |
| idle counter | `0x800EC328` | `0x800EC348` | +0x20 |

The slingshot-ammo patch is ported too: German site `0x80063BCC`, expected
`F2C24380`, replaced with `948F0108` (`j 0x80063E50`).

It does **not link yet**: the plugin writes `ape_interp_overlay_active` and the
`ape_overlay_gp0_*_ptr` globals, which belong to the presentation (interpolation)
plugin. The gadget row is drawn through that presentation layer, so this feature
depends on porting the presentation corpus first. The source is kept in
`src/mods/` and the package in `mods/preloaded/`, not built.
### Presentation corpus (round 19)

`ape_presentation_capture.cpp` declares its hooks as `{address, expected_word,
handler}` triples. All **45** resolve in the German image by matching that word:

| Delta | Sites | Area |
|---|---|---|
| `+0x20` | 39 | main render path (models, terrain, camera) |
| `+0x60` | 6 | effects routines (water ripple `0x8006FBxx`, sprites `0x80069920`, gadget FX `0x8006DFC4`, punch ribbon `0x8006F960`) |

`tools/derive_presentation_sites.py` produces `aot/presentation_sites.json` with
the full mapping, so the port is mechanical for the table. **30 further game
addresses in the plugin are not in that table** (function entry points such as
`0x8001E20C`, `0x8004448C`, `0x8005BDC0`-style call targets); they need their
own verification before the plugin can build.

This is also what quick gadget select depends on — it writes the presentation
plugin's `ape_interp_overlay_*` globals.
### Presentation corpus: remaining 30 addresses classified (round 20)

Resolving them against Ghidra's function table gives 3/30, and the failures are
informative:

- **9 are BSS/data**, not code: `0x800BBC50`, `0x800BBC54`, `0x800BBCC4`,
  `0x800BBD34`, `0x800E78C0`, `0x800E7D00`, `0x800EBFB4`, `0x800EC350`,
  `0x800F447C`. They need behavioural derivation, not function lookup.
- **21 are code-range**, but most are *call-site / return addresses* rather
  than function entries (the USA config's `geometry_control_frames` names
  callers returning at `0x8004448C`, `0x80044730`, `0x80044E60`). A function
  table cannot resolve those.
- Resolved by delta so far: `0x80043A8C -> 0x80043AAC` (+0x20),
  `0x80044EF4 -> 0x80044F14` (+0x20), `0x80045BCC -> 0x80045BCC` (+0x0).

So the presentation plugin needs call-graph work (find the `jal` that lands on
each return address) plus nine behavioural variable hunts — not a mechanical
shift. That is the honest remaining cost of interpolation and quick gadget
select.
### Why the corpus stalls without the USA binary (round 21)

The ten `0x8001Exxx` addresses are **program counters of packet-building sites**,
not function entries — they appear in a `switch (pc)` that describes packet
offsets (`case 0x8001E20C: a=8;b=16;out=88;`). Resolving one means identifying
the equivalent instruction inside the German sprite/terrain routine.

Attempts to locate them by context failed: at every measured delta
(+0x20/+0x60/+0x00/+0x40) the ±0x30-byte window around each candidate contains
**zero** GTE (`swc2`/`lwc2`/`mtc2`) instructions, while the USA sites are
described as RTPS/packet sites. So there is no local evidence to choose a
candidate.

Resolving these needs either the USA executable for a byte-level diff, or
per-site interactive disassembly. Neither is available in this session.
### USA binary diff mapping (round 22)

With the player's own USA dump supplied, the address map is derived by binary
diff instead of inference — `tools/map_usa_to_de.py`:

| Class | Resolved | Method |
|---|---|---|
| Code addresses | **20 / 21** | 14-instruction window match (12-14/14 words) |
| BSS variables | **8 / 9** | construction site (`lui`+`addiu`) match, then rebuild the constant |
| Hook table | 45 / 45 | exact `expected` word at the shifted address |

Result stored as metadata in `aot/usa_address_map.json` (addresses and match
scores only — no code bytes). Deltas observed: `+0x20` for most code,
`+0x60` for the effects routines, `+0xD0` for data tables, and `+0x1C` for
the phase byte (`0x800F447C` -> `0x800F4498`, confirmed by live sampling).

Still unresolved: `0x80063984` (no window match — likely in a region that
differs) and `0x800EBFB4` (no construction found). Both are single variables/
sites, not blockers for a first build attempt.
### Presentation corpus ported and building (round 22)

With the USA executable supplied, the whole plugin was re-addressed by
`tools/port_presentation.py` (147/147 address tokens rewritten):

| Result | Detail |
|---|---|
| Rewritten | 147 tokens across `de_presentation_capture.cpp` (116) and `de_presentation_sample.inc` (31) |
| Verified mappings | 45 hook sites, 34 code addresses, 8 BSS variables |
| Assumed (+0x20) | 7 addresses with no diff evidence, flagged in `aot/usa_address_map.json` |

It compiles and links into the runtime (`de_presentation_capture.cpp` builds as a
C++ hook source), which also satisfies quick gadget select's dependency on
`ape_interp_overlay_active` and the `ape_overlay_gp0_*_ptr` globals. All three
plugins now build in one executable.

Runtime behaviour (interpolation smoothness, gadget row rendering, the seven
assumed addresses) is **not yet verified**.
### Round 22 verification

- Headless smoke test of the combined build: boots to `bios phase: end=game_entry`
  with no crash and no plugin errors. Interpolation itself cannot engage headless —
  the runtime reports `render thread requested but not started (needs the OpenGL
  backend without netplay, frame interpolation or a 24-bit display)`, so smoothness
  must be judged on a real display.
- Release packaging regenerated: 25.1 MB zip, 54 files, all three German mod
  packages bundled (`de.enhancement.widescreen`, `de.enhancement.geometry-interpolation`,
  `de.enhancement.quick-gadget-select`).
- One assumed address corroborated: German `0x8001F978` builds `0x800B8AD0`,
  matching the USA `0x8001F954` / `0x800B8AB0` pair under `+0x20`. The other six
  assumed mappings remain unverified.
### Map verification tool (round 23)

`tools/verify_address_map.py` re-derives every map class from the two
executables and fails the build if a *verifiable* entry stops matching:

```
hook sites verified:   45
data/BSS entries:      6
assumed (unverified):  2
OK: every verifiable entry matches these binaries
```

The two assumed code addresses (`0x8001F954`, `0x80063984`) and the BSS
variables are reported separately rather than counted as verified, so a fork
can see exactly what rests on inference.
### Last two code assumptions resolved (round 24)

Best-run window alignment (count matching words over a 24-instruction run,
allowing a shift) settled both:

| USA | Germany | Delta | Alignment |
|---|---|---|---|
| `0x8001F954` | `0x8001F974` | `+0x20` | 21/24 |
| `0x80063984` | `0x800639E4` | **`+0x60`** | 18/24, unanimous across shifts |

`0x8001F954` is corroborated independently: its window contains
`ACA48AB0`/`8C648AB0` (the `0x800B8AB0` pair), and German `0x8001F978` builds
`0x800B8AD0` — the same structure shifted `+0x20`.

`tools/verify_address_map.py` now reports **0 assumed** entries: 45 hook sites,
6 data/BSS and every code address check out against both binaries.

`tools/port_presentation.py` also renames the upstream `ape_unlocked_defaults.h`
include, so regenerating from the USA sources reproduces this tree exactly.
### Reference-count symmetry as BSS evidence (round 25)

Data variables cannot be window-matched, so they are verified by a different
signal: the number of `lui`+`addiu` constructions of the variable must match
between builds. Struct fields that are only reached through a parent base count
zero on both sides.

```
hook sites verified:     45
code addresses verified: 35
data refs symmetric:     6
OK: every map entry verified against these binaries
```

The USA build shows exactly the same reference pattern as the German one for
every data variable (1/0/0/0/0/354/612 hits), including the reference-site shift
(`0x8001F958` -> `0x8001F978`), so the `+0x20` data delta rests on evidence
rather than assumption.
### Interpolation activation bug fixed (round 26)

The ported plugin looks its package up by id:

```cpp
constexpr const char* Package="ape.enhancement.geometry-interpolation";
```

Our package is `de.enhancement.geometry-interpolation`, so the lookup failed and
headless logged `Geometry Interpolation feature OFF: no Unlocked Frames switches
from the mod (0 from mod, env only)`. `tools/port_presentation.py` now rewrites
that id, and the same headless run reports:

```
[unlocked-mod] Geometry Interpolation feature ON, frame rate 60:
               36 switches from mod (25 set through live keys), 0 from env
```

That is activation proven from the log; rendering smoothness still needs a real
display (headless cannot start the render thread).
### Phase semantics and its three consumers (round 27)

The German dispatcher `0x800F4498` means something different from the USA
`0x800F447C`, so every ported constant had to be re-mapped:

| Value | Meaning (Germany) | USA meaning at `0x800F447C` |
|---|---|---|
| `0x1A` | title / attract | not used |
| `0x03` | menus | **play** |
| `0x08`, `0x0A` | load / transition | load, flyover |
| `0x0B` | **in level** | not used |

The gadget plugin originally gated on the USA range `3..5`, which in the German
build meant "menus are playable, level is not" — exactly inverted. It now gates
on `phase == 0x0B`. The other two consumers were already correct: the timing
gate uses `0x0B`, and the widescreen predicate treats `0x03` as the menu.
### Gadget icon table was +0xD0, not +0x20 (round 28)

Reference-count symmetry flagged it: the USA icon table `0x800B2254` has one
construction, the assumed German `0x800B2274` had none. Resolving that
construction site (`0x80081710`, 21/24 window match) instrumented
`0x800B2324` — and the image bytes prove it:

```
US 0x800B2254: e0603b72c0603b70c080fb728060fb71...
DE 0x800B2324: e0603b72c0603b70c080fb728060fb71...
DE 0x800B2274: e0ff6000e0ff000006000900e0ff6000...
```

So image data shifts `+0xD0` here while BSS shifts `+0x20` — the `+0x20` guess
would have indexed a different table and drawn garbage icon UVs/CLUTs. All six
gadget variables are now symmetric and registered in `aot/usa_address_map.json`
under `gadget_variables`:

```
hook sites verified:     45
code addresses verified: 35
data refs symmetric:     12
OK: every map entry verified against these binaries
```
### Interpolation phase gates re-mapped (round 30)

The plugin decides *when* to interpolate from numeric phase values, which the
address map cannot rewrite. The USA build treats phases `2..6` as play-like;
German level play is `0x0B` (11). Left unchanged, interpolation would never have
engaged during play.

`tools/port_presentation.py` now rewrites all four gates:

| Site | Before (USA) | After (Germany) |
|---|---|---|
| `interp_phase_allowed` (capture) | `phase==3\|\|2\|\|4\|\|5\|\|6` | `phase==11u` |
| `interpolated_phase` (capture) | same set | `phase==11u` |
| `shot_play_phase` (sample) | `phase==3\|\|4\|\|5` | `phase==11u` |
| scene-phase test (sample) | same set | `phase==11u` |

Load/flyover phases (`0x08`, `0x0A`) are deliberately excluded, matching the USA
choice to skip its flyover/warp phases. This rests on the measured `0x0B = in
level` observation; if interpolation still shows nothing during play, that
mapping is the first thing to revisit.
### Self-test without a disc (round 31)

`tools/self_test.py` validates the repository alone: config schemas, that every
`de.*` plugin id named in a manifest is actually registered by a source in
`src/mods`, that options reference existing features, that the overlay record
count still totals 49, and that the address-map entries are well formed.

It would have caught round 26's package-id bug directly (manifest named a
feature the plugin never registered). Current result:

```
PASS: configuration, mod wiring, overlay records and address map are consistent
```
### Phase 0x0B revisited: loaded, but not confirmed interactive (round 33)

Driving a new game with the debug server:

```
title 0x1A -> menu 0x03 -> 0x08 -> 0x0A -> 0x0B (stable for 30 s, 20 Cross taps)
overlay @0x80154000: populated from 0x08 onward
```

So `0x0B` is past level load and survives input, which is consistent with level
play. But two checks did **not** confirm interactivity:

- the candidate world-camera block (`0x8002FF70`, USA `0x8002FF50` +0x20) does not
  change under LEFT input, in the menu or at `0x0B`;
- 64 KiB at `0x80100000` changes by only 1-2 bytes per second at `0x0B`
  (idle and under input alike), which looks like a static screen rather than a
  running 3D scene.

Either the camera/state live elsewhere, or `0x0B` is a non-interactive screen
after load. Interpolation gating on `0x0B` therefore remains an inference that
needs one real play session to settle.
### mod_instruction_sites was the root cause (round 34)

The presentation plugin registers its hooks at runtime, but the recompiler also
has to be told to emit them: USA `game.toml` carries

```toml
[recompiler]
mod_instruction_sites = [ ... 46 addresses ... ]
```

The German config never had this list, so no hook (including the frame `finish`
hook) existed: `gpu_frame_ready` was never called and interpolation never ran, no
matter how correct the addresses were. `tools/map_mod_sites.py` maps all 46:
44 from the verified address map, 2 by 14/14 instruction-window match.

Two follow-up fixes in the same area:

- The camera hook tests a **21-bit masked** pointer, `(gpr[4]&0x1FFFFFFF)!=0xE78C0`.
  The address rewriter only sees full `0x800xxxxx` literals, so this stayed
  USA (`0xE78C0`); German is `0xE78E0`. `tools/port_presentation.py` now maps it.
  With that, the authored-camera handshake succeeds (`pose=1`, `tagged=1`).
- Widescreen menu predicate now covers `0x0E` (memory-card/load menu) as well as
  `0x03` (title menu).

Current interpolation state: frames are captured, generic camera compositions
are recorded (`comp=4450`, `rigid_world=1674`), but the interpolator still
reports `missing original world-camera composition binding` — camera_reference
finds no root-domain batch with a lifetime in the packet lineage. Next step is
that tail, not the address map.
### Packet sources are the last gap (round 36)

`tools/` diagnostics show at level: `packets=400..780` with `tokens=1600..3100`, but
**`nonzero=0`** — every `packet.source[]` is zero. `capture_list` fills them with
`pgxp_load_source(p.address + 4*offset, word)`, so the GTE→packet-word source
propagation is what fails; `camera_reference` then has no batch to bind.

Also ported from the USA `[recompiler]` this round:

```toml
geometry_control_frames = { "0x80044F14" = "ape_geometry_control_frame_allowed" }
geometry_scratch_frames = ["0x80044F14"]
```

(USA `0x80044EF4` +0x20). It did not change the token counts, so the remaining
suspect is the PGXP source-tracking propagation itself (tags written on GTE data
but never landing on the memory words the list builder reads back).
### Interpolation frames now render (round 38) — present rate still 50 (round 39)

Root cause of the zero packet sources: `title.toml` never set `[build] pgxp = true`
(the USA title does). Without it the framework compiles the generated `PGXP_*`
macros out, so GTE source tags never exist. With it:

```
packet sources nonzero: 0 -> 2342 of 2864
interpolation pairs prepared: 0 -> 2765   shown (provider accepted): 365
```

The German PAL host also presents 380 columns while the captured frame area is
384; the provider required exact equality. `live_present` now accepts any display
rectangle contained in the frame area and crops to it (`missed` 2100 -> 2 on
Vulkan).

Still open: the extra in-between presents are not being scheduled. Measured with
the `perf` command: game 50.3 fps, host swaps 50.00 fps (48.4 measured), on both
Vulkan (unlocked path) and OpenGL (render-thread display-rate path), with and
without widescreen. `gl_interp` reports `enabled:0` on both — that is the retired
legacy presenter, so the extra-rate path is elsewhere. Next suspect: the
display-rate timing block in main.cpp (gated on `g_render_thread &&
g_present_thread` and `(!wide_present || wide_display_rate_requested())`).
### Present-rate scheduler never arms (round 40)

Measured with `perf` deltas (not its cumulative average): **50.0 fps** present rate
in every configuration — Vulkan/OpenGL, widescreen on/off, 1x/2x internal
resolution. So the in-between images are used at the native deadlines only.

`render_thread` (TCP) shows the render and present threads are running
(`active:1`, `present_thread.active:1`, 5507 presents), but:

```json
"display_rate_armed":0, "display_rate_submitted":0,
"display_rate_drop":{ all zeros }
```

i.e. the display-rate scheduler (`presentation_display_arm`, called from the
timing block in main.cpp ~line 12047) is never even armed — it's not a drop.
The block requires, in order: `g_gl_active && g_gl_fbo_present && !di.depth24 &&
(!local_viewport_crop || local_viewport_wide) && !game_view`, then
`(!wide_present || wide_display_rate_requested)` (we tested with widescreen off so
this is true), then `(PSX_GEOMETRY_DISPLAY_RATE || display_rate_requested()) &&
g_render_thread && g_present_thread && ... && presentation_hz > game rate`.
`display_rate_requested()` is true when the plugin registered its prepare fn;
the remaining suspects are `g_gl_fbo_present` and `presentation_hz`
(`psx_presentation_gpu_target_fps()` / `g_host_refresh_hz` being 0).
### Why the extras never armed: the OSD overlay (round 41)

`presentation_display_unobstructed()` is false while the host OSD/diagnostics
overlay is drawn, and the display-rate arm is inside that check. The Diagnostics
package's `osd` ("Input Display"), enabled in the saved mod state, therefore
suppressed every extra present — this was the actual reason interpolation never
raised the rate.

With the OSD disabled:

| Renderer | Internal res | Present rate |
|---|---|---|
| OpenGL | 1x | **75 fps** (game 50) |
| OpenGL | 2x | 53 fps |
| Vulkan | 1x | not measurable via `perf` (swap counter frozen on VK) |

`render_thread` on OpenGL at 1x: `display_rate_armed=485`, `submitted=486`;
remaining drops are `room_no_free` (output pool busy) — the renderer is the limit,
not the scheduler. So the interpolation feature works; a 165 Hz target is bounded
by render throughput.

The playable build has been configured accordingly: OSD off, `present_thread` and
`render_thread` on, internal resolution 1x.
### Remaining USA title/config options (round 42)

Ported: `[build] pgxp`, `native_idle_wait_sites` (USA 0x8002E6C0/0x8002E708 -> German
0x8002E6E0/0x8002E728, +0x20, matched by instruction window), `widescreen_mod`,
`[widescreen] offer_ultrawide`, `adaptive_view`, and `[widescreen.dome] call_sites`
(USA 0x8013660C -> German 0x80136604 in title overlay member 0x180).

All temporary probe code was removed from the mods; the release was rebuilt and
`tools/self_test.py` passes. The repository tracks 46 files, none of them game
data.
### USA packages that were still missing (round 43)

The USA catalog also ships `ape.enhancement.skip-fmvs` and
`ape.fix.prop-visibility`; both are now ported:

- `de.enhancement.skip-fmvs` / `de.fmv.skip` — calls
  `psx_mod_set_auto_skip_fmv(1)` on activation (address-free plugin). Defaults on.
- `de.fix.prop-visibility` / `de.fix.prop-visibility` — instruction plugin at
  German `0x80071BE0` (USA `0x80071B80`, same 16-word window, expected word
  `0x10400034`) reading the resident-world far plane at German `0x800EBFEC`
  (USA `0x800EBFCC` + 0x20; 9024 in level, near plane 2000 at 0x800EBFE8).
  Defaults on, hidden in the menu, as in the USA manifest.

### Vulkan present rate is not from `vk_perf`

`vk_perf` lists the emulation-thread frames (~20 ms apart = 50 Hz) and the
present ring only records "canonical" presents, so neither proves the sampler
thread is idle. On Vulkan the unlocked sampler thread requires
`PSX_X_VK_FENCE_PACE=1` in addition to `UNLOCKED_THREAD` and `PRESENT_THREAD`
(gpu_vk_unlocked_thread.inc); the interpolation manifest's switch list does not
set it. Still open.
### Vulkan sampler thread confirmed (round 44)

Capturing the runtime's stderr with the cleaned build in level:

```
[x] PSX_X_VK_UNLOCKED_THREAD=ON (sampler thread; grid compositor vblank, div 1, cap 0.0 Hz, lead 2.5 ms; swapchain +3 images)
[interp] shown=1517 missed=2 prepared=5758
```

Measured over 8 s: `prepared` advanced 1139 times = ~142 samples/s (game 50)
while `shown` advanced ~37.5/s. On OpenGL `prepared == shown` exactly, because the
GL presenter calls the provider for every presented frame; on Vulkan the sampler
thread presents its own prepared images and the provider only sees the canonical
presentation. So `shown`/`vk_perf`/`present_ring` are not presentation-rate
counters on Vulkan — the sampler thread is running and preparing in-between
frames at near the 165 Hz grid. Interpolation works on both backends.
### OSD shows the real present rate (user request)

The framework was changed so the F overlay is not self-defeating:

- `main.cpp` OSD line: `Game 50 FPS 1.00x | Present <rate> FPS` (the present
  cadence is measured once per second and used by both the title and the OSD).
- `gpu_vk_unlocked_thread.inc`: the sampler thread draws the host OSD text on
  its interpolated frames, reports each sampler present to the present telemetry
  so the rate is counted, and OSD text no longer vetoes extras (volume, rewind
  and host-menu overlays still do).

Verified on Vulkan in level with `PSX_FPS_TELEMETRY=1`: the OSD shows
`Game 50 FPS 1.00x | Present 164.8 FPS` and the title reads
`[Present 164.8 fps, 0 hitch, max 7 ms]`; screenshot shows the OSD text on the
interpolated frame. The patch is `patches/psxrecomp-local.patch` and is applied
by `build.ps1`; it also contains the XInput controller bridge.

OpenGL was given the same treatment: the obstruction gate now ignores the OSD text (volume/rewind/menu still veto) and the display-rate tick draws the OSD text on its in-between frame. Verified in level: title [Game 50 fps 1.00x] [Present 75.1 fps], OSD Game 50 FPS 1.00x | Present 75.1 FPS.