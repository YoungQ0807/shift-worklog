package rs.workrecord.app;

import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.provider.MediaStore;
import android.util.Base64;

import androidx.core.content.FileProvider;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * 把网页交来的文件（PDF、Excel……）存到手机上，再用手机里的应用打开。
 * 网页里的下载是 blob: 临时地址，只有网页自己读得到，手机浏览器打不开，所以由网页分段把内容传过来（frontend/src/saveFile.js）。
 * Android 10 起存进公共的「下载/MICA」，不用申请权限；更旧的手机存在 App 自己的下载目录（要读写存储权限才能放进公共目录）。
 * 旧手机先写成 .part，写完才改名；新手机没写完的别的应用看不到，系统几天后自己清掉。
 * 一次只存一个文件，最大 500 MB；只能新建文件，不能读、不能覆盖手机里已有的文件，也不接受安装包。
 */
final class FileSaver {
    private static final String FOLDER = "MICA";
    private static final long MAX = 500L * 1024 * 1024;
    private final List<Intent> saved = new ArrayList<>();
    private final Context context;
    private OutputStream out;
    private Uri uri;
    private File file;
    private String safe;
    private String mime;
    private long size;

    FileSaver(Context context) {
        this.context = context;
    }

    /** 开始存一个文件。上一个没存完的（网页中途刷新了）先丢掉。 */
    synchronized void begin(String name, String type) throws IOException {
        abort();
        safe = safeName(name);
        size = 0;
        mime = type == null || !type.matches("[\\w.+-]+/[\\w.+-]+") ? "application/octet-stream" : type.toLowerCase(Locale.ROOT);
        if (safe.toLowerCase(Locale.ROOT).endsWith(".apk") || mime.contains("android.package")) throw new IOException("not allowed");
        try {
            if (Build.VERSION.SDK_INT >= 29) {
                ContentValues v = new ContentValues();
                v.put(MediaStore.MediaColumns.DISPLAY_NAME, safe);
                v.put(MediaStore.MediaColumns.MIME_TYPE, mime);
                v.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/" + FOLDER);
                v.put(MediaStore.MediaColumns.IS_PENDING, 1);
                ContentResolver cr = context.getContentResolver();
                uri = cr.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
                if (uri == null) throw new IOException("cannot create file");
                out = cr.openOutputStream(uri);
                if (out == null) throw new IOException("cannot write file");
            } else {
                File dir = new File(context.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS), FOLDER);
                if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("cannot create folder");
                file = new File(dir, ".part"); // 上次中断留下的会被盖掉
                out = new FileOutputStream(file);
            }
        } catch (IOException | RuntimeException e) {
            abort();
            throw e;
        }
    }

    synchronized void write(String base64) throws IOException {
        if (out == null) throw new IOException("not started");
        byte[] part = Base64.decode(base64, Base64.DEFAULT);
        size += part.length;
        if (size > MAX) throw new IOException("file too large");
        out.write(part);
    }

    /** 存完。返回 {id: 打开时用, name: 实际文件名（重名时系统会加编号）, shared: 是不是在公共的下载目录}。 */
    synchronized JSONObject finish() throws IOException, JSONException {
        if (out == null) throw new IOException("not started");
        out.close();
        String name = safe;
        Uri done;
        if (Build.VERSION.SDK_INT >= 29) {
            ContentResolver cr = context.getContentResolver();
            ContentValues v = new ContentValues();
            v.put(MediaStore.MediaColumns.IS_PENDING, 0);
            if (cr.update(uri, v, null, null) != 1) throw new IOException("cannot finish file");
            done = uri;
            try (Cursor c = cr.query(uri, new String[] {MediaStore.MediaColumns.DISPLAY_NAME}, null, null, null)) {
                if (c != null && c.moveToFirst() && c.getString(0) != null) name = c.getString(0);
            }
        } else {
            int dot = safe.lastIndexOf('.');
            String stem = dot > 0 ? safe.substring(0, dot) : safe;
            String ext = dot > 0 ? safe.substring(dot) : "";
            File f = new File(file.getParentFile(), safe);
            for (int i = 1; f.exists(); i++) f = new File(file.getParentFile(), stem + " (" + i + ")" + ext);
            if (!file.renameTo(f)) throw new IOException("cannot finish file");
            name = f.getName();
            done = FileProvider.getUriForFile(context, context.getPackageName() + ".fileprovider", f);
        }
        out = null;
        uri = null;
        file = null;
        Intent view = new Intent(Intent.ACTION_VIEW);
        view.setDataAndType(done, mime);
        view.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
        saved.add(view);
        return new JSONObject().put("id", saved.size() - 1).put("name", name).put("shared", Build.VERSION.SDK_INT >= 29);
    }

    /** 没存完就删掉，不留半个文件；已经存好的不动。 */
    synchronized void abort() {
        try {
            if (out != null) out.close();
        } catch (IOException ignored) {
            // 反正要删
        }
        try {
            if (file != null) file.delete();
            else if (uri != null) context.getContentResolver().delete(uri, null, null);
        } catch (RuntimeException ignored) {
            // 删不掉也不影响下一次
        }
        out = null;
        uri = null;
        file = null;
    }

    /** 打开这次运行里存好的第 id 个文件用的 Intent；没有就是 null。 */
    synchronized Intent openIntent(int id) {
        return id >= 0 && id < saved.size() ? saved.get(id) : null;
    }

    private static String safeName(String name) {
        String s = name == null ? "" : name.replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}]", "_").trim();
        while (s.startsWith(".")) s = s.substring(1);
        if (s.isEmpty()) s = "file";
        if (s.length() > 120) { // 太长时截短，保留扩展名
            int dot = s.lastIndexOf('.');
            String ext = dot > 0 && s.length() - dot <= 10 ? s.substring(dot) : "";
            s = s.substring(0, 120 - ext.length()) + ext;
        }
        return s;
    }
}
