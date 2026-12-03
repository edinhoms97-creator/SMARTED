package smartedtv.full;

import android.app.Activity;
import android.app.Application;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.lang.ref.WeakReference;
import java.util.WeakHashMap;
import org.json.JSONObject;

/** Live-only transport. No SDK, IDs, frequency, Main, VOD or VAST changes. */
public final class AdMobLiveResult {
    private static final WeakHashMap<Activity,Watch> watches = new WeakHashMap<>();
    private static String token(Activity activity) {
        try {
            Uri uri = activity.getIntent().getData();
            String value = uri == null ? null : uri.getQueryParameter("live_return");
            return value != null && value.matches("[0-9a-f]{32}") ? value : null;
        } catch (Exception ignored) { return null; }
    }
    private static File file(Activity activity) {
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
    private static boolean active(File file, String token) {
        JSONObject value = read(file);
        return token.equals(value.optString("token")) && !"cancelled".equals(value.optString("event"));
    }
    public static synchronized boolean allowShow(Activity activity) {
        String token = token(activity);
        if (token == null) return true; // Existing non-live paths unchanged.
        File file = file(activity);
        if (file == null || activity.isFinishing() || activity.isDestroyed() || !active(file,token)) return false;
        String event = read(file).optString("event");
        return event.equals("waiting") || event.equals("started");
    }
    public static synchronized void emit(Activity activity, String event) {
        String token = token(activity);
        if (token == null) return;
        try {
            Watch watch = watches.get(activity);
            if (watch == null) {
                if (!"started".equals(event)) return;
                File file = file(activity);
                if (file == null || !active(file,token)) return;
                watch = new Watch(activity,file,token);
                watches.put(activity,watch);
                watch.app.registerActivityLifecycleCallbacks(watch);
                watch.handler.postDelayed(watch,100);
            }
            if (watch.stopped) return;
            if (event.equals("released")) watch.released = true;
            // First actual terminal wins; onDestroy must not erase dismissal.
            else if (!watch.terminal()) watch.event = event;
            watch.write(false);
        } catch (Exception ignored) { /* Never crash the ad on transport failure. */ }
    }
    private static final class Watch implements Application.ActivityLifecycleCallbacks, Runnable {
        final Application app;
        final File file;
        final String token;
        final Handler handler = new Handler(Looper.getMainLooper());
        final long deadline = SystemClock.uptimeMillis() + 900000L;
        WeakReference<Activity> main = new WeakReference<>(null);
        String event = "started";
        boolean released, stopped;
        Watch(Activity host,File file,String token) {
            this.app=host.getApplication(); this.file=file; this.token=token;
        }
        boolean terminal() { return event.equals("dismissed") || event.equals("failed") || event.equals("closed"); }
        void write(boolean ready) throws Exception {
            if (!active(file,token)) return;
            JSONObject value = new JSONObject();
            value.put("token",token); value.put("event",event); value.put("ready",ready);
            File tmp = new File(file.getPath()+".native.tmp");
            try (FileOutputStream out = new FileOutputStream(tmp)) {
                out.write(value.toString().getBytes("UTF-8")); out.flush(); out.getFD().sync();
            }
            if (!tmp.renameTo(file)) tmp.delete();
        }
        void stop() {
            stopped=true; main.clear(); handler.removeCallbacks(this);
            app.unregisterActivityLifecycleCallbacks(this);
        }
        @Override public void run() {
            synchronized (AdMobLiveResult.class) {
                if (stopped) return;
                try {
                    if (!active(file,token) || SystemClock.uptimeMillis() >= deadline) { stop(); return; }
                    Activity kodi = main.get();
                    // Native Android focus, NOT Kodi's unsupported System.HasFocus.
                    if (released && terminal() && kodi != null && !kodi.isFinishing()
                            && !kodi.isDestroyed() && kodi.hasWindowFocus()) {
                        write(true); stop(); return;
                    }
                } catch (Exception ignored) { /* bounded retry, never fake completion */ }
                handler.postDelayed(this,100);
            }
        }
        @Override public void onActivityResumed(Activity activity) {
            if (activity.getClass().getName().equals("smartedtv.full.Main")) main=new WeakReference<>(activity);
        }
        @Override public void onActivityPaused(Activity activity) { if (main.get()==activity) main.clear(); }
        @Override public void onActivityDestroyed(Activity activity) { if (main.get()==activity) main.clear(); }
        @Override public void onActivityCreated(Activity activity,Bundle state) {}
        @Override public void onActivityStarted(Activity activity) {}
        @Override public void onActivityStopped(Activity activity) {}
        @Override public void onActivitySaveInstanceState(Activity activity,Bundle state) {}
    }
}
