#!/usr/bin/env python3
"""Run the real Java transport on JVM with explicit Android lifecycle test doubles.
Not an emulator/SDK ad test. JSON implementation is pinned upstream source.
"""
import os,subprocess,sys
from pathlib import Path

w=Path(sys.argv[1]);jsonsrc=Path(sys.argv[2]);src=w/'test-stubs';classes=w/'test-classes'
files={
'android/os/Bundle.java':'package android.os; public class Bundle {}',
'android/os/Looper.java':'package android.os; public class Looper { public static Looper getMainLooper(){return new Looper();} }',
'android/os/SystemClock.java':'package android.os; public class SystemClock { public static long now; public static long uptimeMillis(){return now;} }',
'android/os/Handler.java':'''package android.os;
import java.util.*;
public class Handler {
 public static final List<Runnable> queue=new ArrayList<>();
 public Handler(Looper l){}
 public boolean postDelayed(Runnable r,long delay){queue.add(r);return true;}
 public void removeCallbacks(Runnable r){queue.removeIf(x->x==r);}
 public static void tick(){SystemClock.now+=100;List<Runnable> next=new ArrayList<>(queue);queue.clear();for(Runnable r:next)r.run();}
}''',
'android/net/Uri.java':'''package android.net;
public class Uri { String text; private Uri(String s){text=s;} public static Uri parse(String s){return new Uri(s);}
 public String getQueryParameter(String key){String q=java.net.URI.create(text).getRawQuery();if(q!=null)for(String p:q.split("&")){String[] a=p.split("=",2);if(a[0].equals(key))return a.length==2?a[1]:"";}return null;}
}''',
'android/content/Intent.java':'''package android.content; import android.net.Uri;
public class Intent { private Uri uri; public Intent setData(Uri u){uri=u;return this;} public Uri getData(){return uri;} }''',
'android/app/Activity.java':'''package android.app; import android.content.Intent;
public class Activity {
 public Application app; public Intent intent=new Intent(); public boolean finishing,destroyed,focus;
 public Intent getIntent(){return intent;} public Application getApplication(){return app;}
 public boolean isFinishing(){return finishing;} public boolean isDestroyed(){return destroyed;} public boolean hasWindowFocus(){return focus;}
}''',
'android/app/Application.java':'''package android.app; import android.os.Bundle;import java.util.*;
public class Application {
 public final List<ActivityLifecycleCallbacks> callbacks=new ArrayList<>();
 public interface ActivityLifecycleCallbacks {
  void onActivityResumed(Activity a);void onActivityPaused(Activity a);void onActivityDestroyed(Activity a);
  void onActivityCreated(Activity a,Bundle b);void onActivityStarted(Activity a);void onActivityStopped(Activity a);void onActivitySaveInstanceState(Activity a,Bundle b);
 }
 public void registerActivityLifecycleCallbacks(ActivityLifecycleCallbacks c){callbacks.add(c);}
 public void unregisterActivityLifecycleCallbacks(ActivityLifecycleCallbacks c){callbacks.remove(c);}
 public void resume(Activity a){for(ActivityLifecycleCallbacks c:new ArrayList<>(callbacks))c.onActivityResumed(a);}
 public void pause(Activity a){for(ActivityLifecycleCallbacks c:new ArrayList<>(callbacks))c.onActivityPaused(a);}
}''',
'smartedtv/full/Main.java':'package smartedtv.full; public class Main extends android.app.Activity {}',
'smartedtv/full/Licenca.java':'package smartedtv.full; public class Licenca { public static java.io.File folder; public static java.io.File pastaAddon(android.app.Activity a){return folder;} }',
'smartedtv/full/LifecycleAdMobTest.java':'''package smartedtv.full;
import android.app.*;import android.content.*;import android.net.*;import android.os.*;import java.io.*;import java.nio.file.*;import org.json.*;
public class LifecycleAdMobTest {
 static int checks;static final String A="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",B="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
 static Application app=new Application();static File receipt;
 static void check(boolean b,String label){if(!b)throw new AssertionError(label);checks++;}
 static void write(String token,String event)throws Exception { JSONObject o=new JSONObject();o.put("token",token);o.put("event",event);Files.write(receipt.toPath(),o.toString().getBytes("UTF-8")); }
 static JSONObject read()throws Exception{return new JSONObject(new String(Files.readAllBytes(receipt.toPath()),"UTF-8"));}
 static Activity host(String token)throws Exception { Activity a=new Activity();a.app=app;a.intent.setData(Uri.parse("smarted://ads?live_return="+token));return a; }
 public static void main(String[] args)throws Exception {
  Licenca.folder=Files.createTempDirectory("live-dismiss-native").toFile();receipt=new File(Licenca.folder,"admob-live-result.json");
  Activity vod=new Activity();vod.app=app;AdMobLiveResult.emit(vod,"started");
  check(AdMobLiveResult.allowShow(vod)&&app.callbacks.isEmpty()&&!receipt.exists(),"VOD no-op");
  write(B,"waiting");Activity h=host(A);AdMobLiveResult.emit(h,"started");check(app.callbacks.isEmpty(),"wrong token cannot register");
  write(A,"waiting");AdMobLiveResult.emit(h,"started");check(app.callbacks.size()==1&&AdMobLiveResult.allowShow(h),"live registered");
  AdMobLiveResult.emit(h,"shown");Handler.tick();check(!read().optBoolean("ready")&&!AdMobLiveResult.allowShow(h),"shown is not completion or a second show");
  Main kodi=new Main();kodi.app=app;kodi.focus=true;app.resume(kodi);
  AdMobLiveResult.emit(h,"dismissed");Handler.tick();check(!read().optBoolean("ready"),"X before host release must not return");
  AdMobLiveResult.emit(h,"closed");check(read().optString("event").equals("dismissed"),"onDestroy must preserve dismissal");
  app.pause(kodi);AdMobLiveResult.emit(h,"released");Handler.tick();check(!read().optBoolean("ready"),"released but Kodi paused");
  kodi.focus=false;app.resume(kodi);Handler.tick();check(!read().optBoolean("ready"),"resumed but no window focus");
  kodi.focus=true;Handler.tick();check(read().optBoolean("ready")&&read().optString("event").equals("dismissed"),"X release + actual Main focus ready");
  check(app.callbacks.isEmpty()&&Handler.queue.isEmpty(),"observer cleanup");
  AdMobLiveResult.emit(h,"failed");check(read().optBoolean("ready")&&read().optString("event").equals("dismissed"),"late callback cannot overwrite ready");
  for(String event:new String[]{"failed","closed"}) {
   write(A,"waiting");Activity f=host(A);AdMobLiveResult.emit(f,"started");AdMobLiveResult.emit(f,event);AdMobLiveResult.emit(f,"released");app.resume(kodi);Handler.tick();
   check(read().optBoolean("ready")&&read().optString("event").equals(event),event+" recovers without fake dismissal");
  }
  write(A,"waiting");Activity stale=host(A);AdMobLiveResult.emit(stale,"started");write(B,"waiting");AdMobLiveResult.emit(stale,"dismissed");Handler.tick();
  check(read().optString("token").equals(B)&&read().optString("event").equals("waiting")&&app.callbacks.isEmpty(),"stale callback cannot overwrite new channel");
  write(A,"waiting");Activity cancel=host(A);AdMobLiveResult.emit(cancel,"started");write(A,"cancelled");AdMobLiveResult.emit(cancel,"dismissed");Handler.tick();
  check(read().optString("event").equals("cancelled")&&!AdMobLiveResult.allowShow(cancel)&&app.callbacks.isEmpty(),"cancelled cannot show or return");
  write(A,"waiting");Activity timeout=host(A);AdMobLiveResult.emit(timeout,"started");AdMobLiveResult.emit(timeout,"shown");SystemClock.now+=900001;Handler.tick();
  check(!read().optBoolean("ready")&&read().optString("event").equals("shown")&&app.callbacks.isEmpty()&&Handler.queue.isEmpty(),"timeout cleans up, never synthesizes dismissal");
  receipt.delete();Licenca.folder.delete();
  System.out.println("PASS "+checks+" actual Java transport lifecycle assertions; controlled Android doubles, not device/SDK proof");
 }
}'''
}
for name,text in files.items():
 path=src/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text)
classes.mkdir(parents=True,exist_ok=True)
java=[str(p) for p in src.rglob('*.java')]+[str(p) for p in jsonsrc.rglob('*.java')]+['android-build/live-admob-dismiss/AdMobLiveResult.java']
subprocess.run(['javac','-source','8','-target','8','-d',str(classes),*java],check=True)
subprocess.run(['java','-cp',str(classes),'smartedtv.full.LifecycleAdMobTest'],check=True)
