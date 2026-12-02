package smartedtv.full;

import android.app.UiModeManager;
import android.content.Context;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.os.Build;
import java.util.Locale;

/** No SDK reference. Default closed until the existing ad activity authorizes mobile. */
public final class DeviceAdGate {
    private static volatile boolean permitted;
    private DeviceAdGate() {}

    static String property(String key) {
        try {
            Class<?> properties = Class.forName("android.os.SystemProperties");
            return (String) properties.getMethod("get", String.class).invoke(null, key);
        } catch (Throwable ignored) { return ""; }
    }

    public static boolean classifyMobile(boolean television, String characteristics, String hardware) {
        if (television) return false;
        String chars = ("," + characteristics + ",").toLowerCase(Locale.US);
        for (String value : new String[]{"tv", "television", "tvbox", "mbox", "mbx", "stb", "leanback"})
            if (chars.contains("," + value + ",")) return false;
        String model = hardware.toLowerCase(Locale.US);
        // Generated from the production Kodi classifier's TV-specific tokens.
        for (String value : TV_MARKERS) {
            String pattern = "(^|[^a-z0-9])" + java.util.regex.Pattern.quote(value) + "([^a-z0-9]|$)";
            if (model.matches("(?s).*" + pattern + ".*")) return false;
        }
        if (model.matches("(?s).*(^|[^a-z0-9])(aft[a-z0-9]+|x96[a-z0-9]*|h96[a-z0-9]*|s905[a-z0-9]*|s922[a-z0-9]*|rk3318|rk3328|rk322[a-z0-9]*|sun50iw12|h713)([^a-z0-9]|$).*")) return false;
        return true; // Phone/tablet selection was already made by Kodi, not touchscreen alone.
    }

    public static boolean authorize(Context context) {
        permitted = false;
        try {
            PackageManager pm = context.getPackageManager();
            UiModeManager ui = (UiModeManager) context.getSystemService(Context.UI_MODE_SERVICE);
            boolean television = (ui != null && ui.getCurrentModeType() == Configuration.UI_MODE_TYPE_TELEVISION)
                || pm.hasSystemFeature("android.software.leanback")
                || pm.hasSystemFeature("android.software.leanback_only")
                || pm.hasSystemFeature("android.hardware.type.television")
                || pm.hasSystemFeature("amazon.hardware.fire_tv")
                || pm.hasSystemFeature("com.amazon.feature.television");
            String hardware = Build.MODEL + " " + Build.DEVICE + " " + Build.PRODUCT + " "
                + Build.HARDWARE + " " + Build.BOARD + " " + Build.MANUFACTURER + " "
                + property("ro.board.platform") + " " + property("ro.soc.model");
            permitted = classifyMobile(television, property("ro.build.characteristics"), hardware);
        } catch (Throwable ignored) { permitted = false; }
        return permitted;
    }

    public static boolean allowed() { return permitted; }
    private static final String[] TV_MARKERS = {/* TV_MARKERS */};
}
