import java.io.File;
import com.android.tools.smali.dexlib2.DexFileFactory;
import com.android.tools.smali.dexlib2.Opcodes;
import com.android.tools.smali.baksmali.Baksmali;
import com.android.tools.smali.baksmali.BaksmaliOptions;
import com.android.tools.smali.smali.Smali;
import com.android.tools.smali.smali.SmaliOptions;

/** Invoke the pinned library API; no SDK, resources or app player rebuild. */
public final class SmaliTool {
    public static void main(String[] args) throws Exception {
        if (args[0].equals("d")) {
            BaksmaliOptions options = new BaksmaliOptions();
            options.apiLevel = 28;
            if (!Baksmali.disassembleDexFile(DexFileFactory.loadDexFile(new File(args[1]), Opcodes.getDefault()), new File(args[2]), 4, options))
                throw new IllegalStateException("disassemble failed");
        } else {
            SmaliOptions options = new SmaliOptions();
            options.apiLevel = 28;
            options.outputDexFile = args[2];
            if (!Smali.assemble(options, args[1])) throw new IllegalStateException("assemble failed");
        }
    }
}
