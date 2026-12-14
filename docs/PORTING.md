# Porting the USA feature set to another region

Notes from porting [ApeEscapeRecomp](https://github.com/mstan/ApeEscapeRecomp)
(`SCUS-94423`) to the German release (`SCES-02029`). The same method applies to
any other regional build of the same game.

For the other PAL **language** releases (English, French, Italian, Spanish),
see [`docs/PORTING_PAL.md`](PORTING_PAL.md) — it has the release list, the
fast-path check, the full mapping recipe and the address-class checklist.

## What transfers, and how

| Site class | Delta from USA | How to verify |
|---|---|---|
| Archive tables (`KKIIDDZZ.HED`, area/mode records) | **+0xD0** | `tools/parse_kkiddzz_hed.ps1`, `tools/extract_overlay_tables.py`; records are literal |
| Render cull functions (`cull.keep`, `slti_sites`) | **+0x20** | Every USA `expected` word matches at the shifted address (14/14 here) |
| Loader functions (CD queue, resolver) | **0x0** | Same addresses in both builds |
| Gadget-select block | **neither** | USA `lb v1,-0x3D2E(v0)` is `sll a0,a0,4` here |
| BSS variables | **must be re-derived** | USA constants read zero in the German build |

Rule of thumb: **data moves, code sometimes moves, BSS never transfers.** Never
assume a delta; check the instruction word, which is what the framework's
`expected` fields do at generation time.

## Finding a BSS variable by behaviour

The runtime can build with a TCP debug server (`-DPSX_DEBUG_TOOLS=ON`,
`[runtime] debug_port = 4370`). `read_ram` returns raw RAM as hex.

1. Snapshot a window (`0x800F4000-0x800F5300` covers this game's dispatcher).
2. Drive the game with `set_input` (`buttons` is the active-low PS1 mask,
   `pad_type = 1` for DualShock) and snapshot after each step.
3. Diff the snapshots and look for a halfword that walks the state machine.

That is how `0x800F4498` was found here: `0x1A` title → `0x03` menu → `0x0B`
in level. It feeds both the timing gate and the widescreen predicate.

## Finding a code site

`tools/ghidra/FindHookSites.java` reports functions referencing a constant
(screen extents, here `0x181`/`0xF1`). Import the EXE as raw MIPS32 LE — note
the PS-X 2 KiB header puts Ghidra's addresses `+0x800` off; subtract it.

## Widescreen structure

Three separate layers, all required:

1. **Projection** — `psx_mod_set_fixed_display_aspect(16, 9)` from a mod plugin.
2. **Cull participation** — `[[widescreen.cull.keep]]` entries so terrain and
   models stay alive outside the 4:3 cone (without these the ground vanishes at
   the edges).
3. **Native-scene predicate** — keep composed 4:3 for menu-like screens
   (`psx_mod_read_half(menu_state) == value`).

`docs/FEATURES.md` tracks which of these the German build has.

### Title sky dome (USA `[widescreen.dome]`)

USA `call_sites = ["0x8013660C"]` is a JAL in the title overlay at `0x80136000`
that projects the 16x16 sky mesh (`0x80136000 + 0x60C`). The German title overlay
is member `0x180` too, and the search for the same JAL by its surrounding instruction
window finds it at `0x80136604` (return `0x8013660C`) calling German `0x8002E7E0`
(USA `0x8002E7C0` +0x20). `game.toml` therefore uses:

```toml
[widescreen.dome]
call_sites = ["0x80136604"]
```

The JAL word itself cannot be matched directly (its immediate is relocated), so
the match uses the instructions around it. USA `offer_ultrawide` and
`adaptive_view` are also set in `[widescreen]`.