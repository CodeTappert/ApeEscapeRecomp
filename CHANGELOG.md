## 0.6.0 — unified six-region launcher

- Added one launcher package covering Germany, Europe, France, Spain, Italy and the USA, with a `regional-launch.toml` catalog at the package root.
- Ported the USA release onto the shared framework (same engine, controller patches and launcher UI). The USA build is OpenBIOS-only and its static AOT shard uses 49 records (the upstream BIOS-resident recipe is excluded; it runs through the runtime fallback); no developer SCPH1001 image is required.
- Fixed the quick-gadget row drawing used by the USA source (the widescreen reveal pushed the row off the right edge; the German/PAL plugin already had the fix).
- Corrected the native idle-wait sites in the Europe/France/Spain/Italy region files to their own addresses.
- Added the region-aware `build.ps1`, `package-all.ps1` and the unified `tools/self_test.py`; the repository keeps no game data or binaries.
# Changelog

## [0.1.0] - 2026-12-14

Initial release.

- German (`SCES-02029`, PAL) port of *Ape Escape* on PSXRecomp, carrying the
  feature set of the USA `ApeEscapeRecomp` project.
- Widescreen 16:9 / 21:9 / adaptive with German cull/keep sites, a 4:3 native
  menu predicate and the title sky dome.
- Geometry interpolation with PGXP source tracking, presenting extra frames on
  Vulkan (display rate) and OpenGL (render-thread path).
- Quick gadget select, skip FMVs and the prop-visibility fix as mod packages.
- AOT overlay cache, gameplay-gated cycle scale, controller bridge and tuned
  input deadzone.
- Framework patch: XInput fallback bridge and an OSD that reports the real
  present rate while interpolation is active.
