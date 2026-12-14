#include "mod_plugins.h"

/*
 * German port of the USA skip-FMVs plugin (ape.enhancement.skip-fmvs).
 *
 * Keep the host switch behind Ape Escape's trusted mod catalog. The game
 * still owns movie teardown; this enables the runtime's existing accelerated,
 * muted playback path without exposing a second Settings control.
 */
static void de_skip_fmvs_activate(void) {
    (void)psx_mod_set_auto_skip_fmv(1);
}

PSX_MOD_CONSTRUCTOR(de_register_skip_fmv_plugin) {
    (void)psx_mod_register_activation_plugin(
        "de.fmv.skip", de_skip_fmvs_activate);
}
