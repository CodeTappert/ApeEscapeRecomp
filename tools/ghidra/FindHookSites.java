// Find widescreen/hook candidate sites in a Ghidra database.
//
// The USA port pins its cull sites by absolute address, which does not transfer
// to another regional build. This reports the functions that reference a
// screen-extent constant, so sites can be located by semantics and then
// verified against neighbouring instructions.
//
// Run with Ghidra headless:
//   analyzeHeadless <proj> <name> -process SCES_020.29 -noanalysis \
//     -scriptPath tools/ghidra -postScript FindHookSites.java 0x181 0xF1
//
// @category PSX

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionIterator;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.program.model.scalar.Scalar;

import java.util.ArrayList;
import java.util.List;
import java.util.TreeMap;

public class FindHookSites extends GhidraScript {

    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        List<Long> constants = new ArrayList<>();
        if (args != null && args.length > 0) {
            for (String a : args) {
                constants.add(Long.decode(a));
            }
        } else {
            constants.add(0x181L);
            constants.add(0xF1L);
        }

        int functions = 0;
        FunctionIterator fit = currentProgram.getFunctionManager().getFunctions(true);
        while (fit.hasNext() && !monitor.isCancelled()) {
            Function f = fit.next();
            InstructionIterator iit =
                currentProgram.getListing().getInstructions(f.getBody(), true);
            TreeMap<Long, Integer> counts = new TreeMap<>();
            List<String> addrs = new ArrayList<>();
            while (iit.hasNext()) {
                Instruction insn = iit.next();
                for (int op = 0; op < insn.getNumOperands(); op++) {
                    for (Object obj : insn.getOpObjects(op)) {
                        if (obj instanceof Scalar) {
                            long v = ((Scalar) obj).getUnsignedValue();
                            if (constants.contains(v)) {
                                counts.merge(v, 1, Integer::sum);
                                if (addrs.size() < 6) {
                                    addrs.add(insn.getAddress().toString());
                                }
                            }
                        }
                    }
                }
            }
            if (!counts.isEmpty()) {
                functions++;
                StringBuilder sb = new StringBuilder();
                sb.append(f.getName()).append(" @ ")
                  .append(f.getEntryPoint()).append(" : ");
                for (var e : counts.entrySet()) {
                    sb.append(String.format("0x%X x%d ", e.getKey(), e.getValue()));
                }
                sb.append(" sites=").append(addrs);
                println(sb.toString());
            }
        }
        println("functions referencing " + constants + ": " + functions);
    }
}
