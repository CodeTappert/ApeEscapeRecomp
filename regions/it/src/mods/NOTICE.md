# Mod plugin sources — provenance

`de_presentation_capture.cpp`, `de_presentation_sample.inc` and
`de_unlocked_defaults.h` are derived from the USA project
[ApeEscapeRecomp](https://github.com/mstan/ApeEscapeRecomp) (PolyForm
Noncommercial 1.0.0, see the repository `LICENSE`).

Only **addresses** were rewritten, by `tools/port_presentation.py`, using maps
derived from the player's own dumps (`aot/presentation_sites.json`,
`aot/usa_address_map.json`). No game code or data is stored here; the plugin
talks to the framework's mod API.

`de_widescreen_plugin.c`, `de_quick_gadget_select_plugin.c`,
`de_skip_fmv_plugin.c` and `de_prop_visibility_plugin.c` are German rewrites of
the corresponding USA plugins, again address-only changes plus the measured
German screen-state variable and far-plane address.
