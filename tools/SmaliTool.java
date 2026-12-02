import java.io.File;
import brut.androlib.src.SmaliBuilder;
import brut.androlib.src.SmaliDecoder;

/** Invoke the pinned Apktool smali API only, without rebuilding Android resources/SDK. */
public final class SmaliTool {
    public static void main(String[] args) throws Exception {
        if (args[0].equals("d")) {
            new SmaliDecoder(new File(args[1]), "classes.dex", true, 28).decode(new File(args[2]));
        } else {
            new SmaliBuilder(new File(args[1]), 28).build(new File(args[2]));
        }
    }
}
