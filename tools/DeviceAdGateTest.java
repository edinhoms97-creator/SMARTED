package smartedtv.full;

/** JVM-only policy tests. No SDK requests, Android runtime or physical devices. */
public final class DeviceAdGateTest {
    static int tests;
    static void check(boolean expected, boolean tv, String chars, String model) {
        boolean actual = DeviceAdGate.classifyMobile(tv, chars, model);
        if (actual != expected) throw new AssertionError(model + " expected mobile=" + expected);
        tests++;
    }
    public static void main(String[] args) {
        if (DeviceAdGate.allowed()) throw new AssertionError("SDK must start unauthorized");
        check(true, false, "phone", "Google Pixel 8 shiba tensor");
        check(true, false, "tablet", "Samsung SM-X610 Exynos");
        check(true, false, "tablet", "Lenovo TB128FU Mediatek");
        check(true, false, "phone", "Sony Xperia Qualcomm");
        check(true, false, "phone", "TCL 50 NXTPAPER Mediatek");
        check(true, false, "tablet", "unknown tablet");
        check(false, true, "tablet", "touchscreen television");
        check(false, false, "tv", "unknown brand");
        check(false, false, "tvbox", "touchscreen GMS WebView box");
        check(false, false, "tablet", "Amazon AFTSSS Fire TV Stick");
        check(false, false, "tablet", "X96Q H313 Allwinner");
        check(false, false, "tablet", "Amlogic S905X4");
        check(false, false, "tablet", "HY300 H713 projector");
        check(false, false, "tablet", "NVIDIA SHIELD Android TV");
        check(false, false, "leanback", "unknown touch device");
        check(false, false, "tablet", "Mecool KM2 Plus");
        check(false, true, "phone", "misdeclared TV ROM");
        System.out.println("PASS " + tests + " controlled native policy cases; default SDK authorization=false");
    }
}
