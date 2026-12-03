package smartedtv.full;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.os.Build;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.util.Arrays;

/** Only the Welcome Dropbox action; leaves native automatic/other updates intact. */
public final class DropboxUpdate {
    private static Signature[] signers(PackageInfo info) {
        return Build.VERSION.SDK_INT >= 28 && info.signingInfo != null
            ? info.signingInfo.getApkContentsSigners() : info.signatures;
    }
    private static long version(PackageInfo info) {
        return Build.VERSION.SDK_INT >= 28 ? info.getLongVersionCode() : info.versionCode;
    }
    static boolean compatible(String wanted,String actual,long installed,long downloaded,String[] a,String[] b) {
        return wanted != null && wanted.equals(actual) && downloaded >= installed
            && a != null && b != null && a.length > 0 && a.length == b.length
            && Arrays.asList(a).containsAll(Arrays.asList(b));
    }
    private static String[] encoded(Signature[] signatures) {
        if (signatures == null) return null;
        String[] values=new String[signatures.length];
        for (int i=0;i<values.length;i++) values[i]=signatures[i].toCharsString();
        return values;
    }
    private static String validate(Activity activity,File file) throws Exception {
        if (!file.isFile() || file.length() < 200L*1024*1024) return "APK incompleto.";
        int flags = Build.VERSION.SDK_INT >= 28 ? PackageManager.GET_SIGNING_CERTIFICATES : PackageManager.GET_SIGNATURES;
        PackageManager pm=activity.getPackageManager();
        PackageInfo archive=pm.getPackageArchiveInfo(file.getPath(),flags);
        PackageInfo installed=pm.getPackageInfo(activity.getPackageName(),flags);
        if (archive == null || !activity.getPackageName().equals(archive.packageName)) return "O arquivo não é deste aplicativo.";
        Signature[] a=signers(archive), b=signers(installed);
        if (a == null || b == null || a.length == 0 || a.length != b.length
                || !Arrays.asList(a).containsAll(Arrays.asList(b))) return "Assinatura diferente: atualização bloqueada.";
        if (version(archive) < version(installed)) return "O APK do Dropbox é mais antigo que o instalado. Nenhuma alteração foi feita.";
        if (!compatible(activity.getPackageName(),archive.packageName,version(installed),version(archive),encoded(a),encoded(b))) return "APK incompatível.";
        return null;
    }
    public static boolean handle(Activity activity) {
        if (!"smarted.dropbox.UPDATE".equals(activity.getIntent().getAction())) return false;
        try {
            File folder=Licenca.pastaAddon(activity);
            if (folder == null) throw new Exception("profile unavailable");
            File profile=folder.getParentFile().getParentFile();
            File source=new File(profile,"smartedtv-downloads/SMARTEDTV.apk");
            String problem=validate(activity,source);
            if (problem != null) { show(activity,problem); return true; }
            File target=new File(Atualizacao.pasta(activity),"smartedtv-atual.apk");
            File tmp=new File(target.getPath()+".dropbox.tmp");
            try (FileInputStream in=new FileInputStream(source); FileOutputStream out=new FileOutputStream(tmp)) {
                byte[] bytes=new byte[1024*1024]; int count;
                while ((count=in.read(bytes))!=-1) out.write(bytes,0,count);
                out.flush();out.getFD().sync();
            }
            problem=validate(activity,tmp);
            if (problem != null) { tmp.delete(); show(activity,problem); return true; }
            if (!tmp.renameTo(target)) { tmp.delete(); throw new Exception("publish failed"); }
            // Reuse existing provider URI, installer and unknown-sources handling.
            Atualizacao.instalar(activity,target);
            activity.finish();
        } catch (Exception error) {
            show(activity,"Não foi possível validar o APK do Dropbox. Nada foi instalado.");
        }
        return true;
    }
    private static void show(Activity activity,String message) {
        new AlertDialog.Builder(activity).setTitle("SMARTEDTV — Dropbox").setMessage(message)
            .setPositiveButton("OK",(dialog,which)->activity.finish())
            .setOnCancelListener(dialog->activity.finish()).show();
    }
}
