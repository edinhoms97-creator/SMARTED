package smartedtv.full;

import android.app.Activity;
import android.net.Uri;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.util.WeakHashMap;
import org.json.JSONObject;

/** Transport only: no SDK init, IDs, player, selection, VIP or frequency changes. */
public final class AdMobLiveResult {
    private static final WeakHashMap<Activity,String> terminal = new WeakHashMap<>();
    private static String token(Activity activity) {
        try {
            Uri uri = activity.getIntent().getData();
            String value = uri == null ? null : uri.getQueryParameter("live_return");
            return value != null && value.matches("[0-9a-f]{32}") ? value : null;
        } catch (Exception ignored) { return null; }
    }
    private static File file(Activity activity, String token) {
        File folder = Licenca.pastaAddon(activity);
        return folder == null ? null : new File(folder, "admob-live-result.json");
    }
    private static JSONObject read(File file) {
        try (FileInputStream in = new FileInputStream(file)) {
            byte[] bytes = new byte[4096];
            int count = in.read(bytes);
            return count > 0 ? new JSONObject(new String(bytes,0,count,"UTF-8")) : new JSONObject();
        } catch (Exception ignored) { return new JSONObject(); }
    }
    public static synchronized boolean allowShow(Activity activity) {
        String token = token(activity);
        if (token == null) return true; // VOD and other existing paths untouched.
        File file = file(activity,token);
        return file != null && !activity.isFinishing() && !activity.isDestroyed()
            && token.equals(read(file).optString("token"))
            && !"cancelled".equals(read(file).optString("event"));
    }
    public static synchronized void emit(Activity activity, String event) {
        String token = token(activity);
        if (token == null) return;
        try {
            File file = file(activity,token);
            if (file == null || !token.equals(read(file).optString("token"))
                || "cancelled".equals(read(file).optString("event")) || terminal.containsKey(activity)) return;
            boolean done = event.equals("dismissed") || event.equals("failed") || event.equals("closed");
            JSONObject value = new JSONObject();
            value.put("token",token); value.put("event",event);
            File tmp = new File(file.getPath()+".native.tmp");
            try (FileOutputStream out = new FileOutputStream(tmp)) {
                out.write(value.toString().getBytes("UTF-8")); out.flush(); out.getFD().sync();
            }
            if (!tmp.renameTo(file)) { tmp.delete(); return; }
            if (done) terminal.put(activity,event);
        } catch (Exception ignored) { /* Never let diagnostic transport crash an ad. */ }
    }
}
