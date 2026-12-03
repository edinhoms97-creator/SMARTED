import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;
import brut.androlib.src.SmaliBuilder;
import com.android.tools.smali.dexlib2.Opcodes;
import com.android.tools.smali.dexlib2.writer.builder.DexBuilder;
import com.android.tools.smali.dexlib2.writer.io.FileDataStore;

/** Assemble only the existing ad-bridge DEX, never Android resources or SDK DEX files. */
public final class SmaliTool {
    public static void main(String[] args) throws Exception {
        Path root = new File(args[0]).toPath();
        // Apktool's pinned release is optimized: factory helpers are inlined.
        // Retain the upstream constructor semantics (API=28, ART unspecified).
        java.lang.reflect.Constructor<?> constructor = Opcodes.class.getDeclaredConstructors()[0];
        constructor.setAccessible(true);
        Class<?>[] types = constructor.getParameterTypes();
        Object[] parameters = new Object[types.length];
        int ints = 0;
        for (int i=0; i<types.length; i++) {
            if (types[i] == int.class) parameters[i] = ints++ == 0 ? 28 : -1;
            else if (types[i] == boolean.class) parameters[i] = false;
            else throw new IllegalStateException("Unexpected pinned Opcodes constructor");
        }
        Opcodes opcodes = (Opcodes) constructor.newInstance(parameters);
        if (Opcodes.class.getField("api").getInt(opcodes) != 28)
            throw new IllegalStateException("Assembler opcode API differs");
        DexBuilder dex = new DexBuilder(opcodes);
        SmaliBuilder assembler = new SmaliBuilder(root.toFile(), 28);
        try (Stream<Path> paths = Files.walk(root)) {
            for (Path file : (Iterable<Path>) paths.filter(p -> p.toString().endsWith(".smali"))::iterator)
                assembler.buildFile(root.relativize(file).toString(), dex);
        }
        dex.writeTo(new FileDataStore(new File(args[1])));
    }
}
