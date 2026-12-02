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
        DexBuilder dex = new DexBuilder(Opcodes.forApi(28));
        SmaliBuilder assembler = new SmaliBuilder(root.toFile(), 28);
        try (Stream<Path> paths = Files.walk(root)) {
            for (Path file : (Iterable<Path>) paths.filter(p -> p.toString().endsWith(".smali"))::iterator)
                assembler.buildFile(root.relativize(file).toString(), dex);
        }
        dex.writeTo(new FileDataStore(new File(args[1])));
    }
}
