#include "mod_plugins.h"
#include "gpu.h"

/*
 * German port of the USA widescreen activation plugin.
 *
 * The USA plugin pins the card-menu state with
 *     psx_mod_read_half(0x800F4470u) == 0x0Eu
 * so decorative menu projections keep the composed 4:3 layout. SCES-02029
 * uses a different dispatcher variable, measured live with the debug server:
 *
 *     0x800F4548: 0x1A title/attract, 0x03 title menu, 0x0E memory-card menu,
 *                 0x08/0x0A transitions, 0x0B in level
 *
 * Menus therefore report as native scenes (4:3) while gameplay stays wide.
 */
static const uint32_t DE_SCREEN_STATE = 0x800F4548u;
static const uint16_t DE_STATE_MENU = 0x0003u;  /* title menu */
static const uint16_t DE_STATE_CARD = 0x000Eu;  /* memory-card / load menu */

static int de_native_menu(void) {
    const uint16_t state = psx_mod_read_half(DE_SCREEN_STATE);
    return state == DE_STATE_MENU || state == DE_STATE_CARD;
}

static void de_widescreen_16_9_activate(void) {
    gpu_ws_set_native_scene_predicate(de_native_menu);
    (void)psx_mod_set_fixed_display_aspect(16u, 9u);
}

static void de_widescreen_21_9_activate(void) {
    gpu_ws_set_native_scene_predicate(de_native_menu);
    (void)psx_mod_set_fixed_display_aspect(21u, 9u);
}

static void de_widescreen_adaptive_activate(void) {
    gpu_ws_set_native_scene_predicate(de_native_menu);
    (void)psx_mod_set_fixed_display_aspect(16u, 9u);
    (void)psx_mod_set_adaptive_display_aspect(21u, 9u);
}

PSX_MOD_CONSTRUCTOR(de_register_widescreen_plugins) {
    (void)psx_mod_register_activation_plugin(
        "es.widescreen.16-9", de_widescreen_16_9_activate);
    (void)psx_mod_register_activation_plugin(
        "es.widescreen.21-9", de_widescreen_21_9_activate);
    (void)psx_mod_register_activation_plugin(
        "es.widescreen.adaptive", de_widescreen_adaptive_activate);
}
