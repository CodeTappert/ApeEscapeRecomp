// Resolve USA function addresses against a Ghidra-analyzed German image.
//
// For each address passed on the command line, try the measured code deltas
// (+0x20 main render path, +0x60 effects routines) and report which candidate
// is an actual function entry in this program. Ghidra knows the function
// boundaries; a linear disassembly sweep does not.
//
//   analyzeHeadless <proj> <name> -process SCES_020.29 -noanalysis \
//     -scriptPath tools/ghidra -postScript ResolveTargets.java 0x8001E20C ...
//
// @category PSX

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;

public class ResolveTargets extends GhidraScript {

    private static final long[] DELTAS = { 0x20L, 0x60L, 0x0L, 0x40L, 0x80L, 0xA0L };

    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        int resolved = 0;
        for (String a : args) {
            long us = Long.decode(a);
            StringBuilder line = new StringBuilder(String.format("0x%08X", us));
            String picked = null;
            for (long d : DELTAS) {
                Address addr = toAddr(us + d);
                Function f = getFunctionAt(addr);
                if (f != null) {
                    line.append(String.format("  +0x%02X -> 0x%08X (%s)", d, us + d, f.getName()));
                    picked = String.format("0x%08X", us + d);
                    break;
                }
            }
            if (picked == null) {
                line.append("  UNRESOLVED");
            } else {
                resolved++;
            }
            println(line.toString());
        }
        println("resolved " + resolved + " / " + args.length);
    }
}
