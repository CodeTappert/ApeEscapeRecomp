#include "cpu_state.h"
#include "mod_plugins.h"

/*
 * German port of the USA prop-visibility fix (ape.fix.prop-visibility).
 *
 * SCES-02029's mailbox renderer projects each placement before its fixed
 * 3936-unit distance test. The USA plugin hooks US 0x80071B80; the German
 * instruction is 0x80071BE0 (+0x60, identical 16-instruction window) and the
 * resident-world far plane is German 0x800EBFEC (USA 0x800EBFCC + 0x20).
 *
 * Only admit additional rendering inside the current resident-world far plane,
 * retaining its screen bounds. SZ3 still belongs to that placement's RTPS at
 * this instruction.
 */
static void de_prop_distance(CPUState* cpu, uint32_t address) {
    const uint32_t depth = cpu->gte_data[19] & 0xFFFFu;
    const uint32_t original = (depth - 1u) < 3936u;
    uint32_t far;
    if (address != 0x80071BE0u || cpu->gpr[2] != original || original)
        return;
    far = psx_mod_read_word(0x800EBFECu);
    /* Zero, negative and out-of-range values are not a resident-world bound.
     * A saturated GTE depth cannot establish that the prop is inside it. */
    if (far <= 3936u || far > 65535u || depth == 65535u)
        return;
    if ((depth - 1u) < far) {
        cpu->gpr[2] = 1;
        psx_mod_counter_add("de.prop-visibility.extended", 1);
    }
}

PSX_MOD_CONSTRUCTOR(de_register_prop_visibility) {
    (void)psx_mod_register_instruction_plugin("de.fix.prop-visibility",
        0x80071BE0u, 0x10400034u, de_prop_distance);
}
