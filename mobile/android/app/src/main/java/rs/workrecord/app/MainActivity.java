package rs.workrecord.app;

import android.content.Intent;
import android.net.ConnectivityManager;
import android.net.LinkAddress;
import android.net.LinkProperties;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import android.widget.Toast;

import androidx.activity.OnBackPressedCallback;
import androidx.core.content.FileProvider;

import com.getcapacitor.BridgeActivity;

import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InterfaceAddress;
import java.net.NetworkInterface;
import java.net.URL;
import java.util.Enumeration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * App 外壳：本地页面按手机网段扫描服务器，也可手动填地址，再打开系统网页（证书已打包）。
 * WorkRecordNative 只在 WebView 当前页面的主机名是 localhost 时返回 IPv4 和前缀长度。
 * WorkRecordNative.installUpdate()（1.0.3 起）：App 内更新。从当前系统网页的服务器下载 https://服务器/app.apk（走 App 自己的证书配置），
 * 进度用 window.__wrUpdate({state, pct, msg}) 告诉网页（frontend/src/components/AppUpdate.vue），下载完打开安卓的安装界面。
 * 第一次要用户允许「安装未知应用」：没允许时打开那个设置页，返回 need_permission。
 * 网页里的下载（例如新版本安装包 http://服务器/app.apk、导出的 Excel）交给手机浏览器 / 系统去下载，WebView 自己不会下载。
 * 返回键 / 返回手势：网页能后退就后退（网页里打开弹窗时压了一条历史，后退 = 关弹窗，见 frontend/src/backClose.js）；
 * 退到头了要 2 秒内再按一次才回桌面。没有装 @capacitor/app 时 Capacitor 不管返回键，Android 默认直接关掉 App。
 */
public class MainActivity extends BridgeActivity {
    private long lastBack = 0;
    private final AtomicBoolean updating = new AtomicBoolean(false);

    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getBridge().getWebView().addJavascriptInterface(new NativeBridge(), "WorkRecordNative");
        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                WebView web = getBridge() != null ? getBridge().getWebView() : null;
                if (web != null && web.canGoBack()) {
                    web.goBack();
                    return;
                }
                long now = System.currentTimeMillis();
                if (now - lastBack < 2000) {
                    finish();
                } else {
                    lastBack = now;
                    Toast.makeText(MainActivity.this, R.string.press_back_again, Toast.LENGTH_SHORT).show();
                }
            }
        });
        getBridge().getWebView().setDownloadListener((url, userAgent, contentDisposition, mimetype, contentLength) -> {
            try {
                // 新版本安装包：手机浏览器不认这个证书，改走 HTTP（服务器 80 端口提供 /app.apk）
                if (url.startsWith("https://") && Uri.parse(url).getPath() != null && Uri.parse(url).getPath().endsWith("/app.apk")) {
                    url = "http://" + url.substring("https://".length());
                }
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
            } catch (Exception ignored) {
                // 没有能打开链接的应用：什么都不做
            }
        });
    }

    /** WebView 现在打开的网址（JavascriptInterface 在后台线程，getUrl 要在 UI 线程取，最多等 1 秒）。 */
    private String currentUrl() {
        final String[] url = {null};
        CountDownLatch done = new CountDownLatch(1);
        runOnUiThread(() -> {
            try {
                url[0] = getBridge().getWebView().getUrl();
            } catch (Exception ignored) {
                // 取不到就是 null
            } finally {
                done.countDown();
            }
        });
        try {
            done.await(1, TimeUnit.SECONDS);
        } catch (InterruptedException ignored) {
            // 返回 null
        }
        return url[0];
    }

    /** 告诉网页更新进度：window.__wrUpdate({state: progress / done / error, pct, msg}) */
    private void reportUpdate(String state, int pct, String msg) {
        try {
            JSONObject o = new JSONObject();
            o.put("state", state);
            o.put("pct", pct);
            o.put("msg", msg == null ? "" : msg);
            String js = "window.__wrUpdate && window.__wrUpdate(" + o + ")";
            runOnUiThread(() -> {
                WebView w = getBridge() != null ? getBridge().getWebView() : null;
                if (w != null) w.evaluateJavascript(js, null);
            });
        } catch (Exception ignored) {
            // 网页收不到进度也不影响下载
        }
    }

    /** 后台线程：下载新版本安装包到缓存目录，下载完打开安卓的安装界面。 */
    private void downloadUpdate(String apkUrl) {
        HttpURLConnection conn = null;
        try {
            File dir = new File(getCacheDir(), "update");
            if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("cannot create cache dir");
            File apk = new File(dir, "workrecord.apk");
            conn = (HttpURLConnection) new URL(apkUrl).openConnection();
            conn.setConnectTimeout(15000);
            conn.setReadTimeout(30000);
            int code = conn.getResponseCode();
            if (code != 200) throw new IOException("HTTP " + code);
            long total = conn.getContentLengthLong();
            try (InputStream in = conn.getInputStream(); FileOutputStream out = new FileOutputStream(apk)) {
                byte[] buf = new byte[65536];
                long done = 0;
                int last = -1;
                int n;
                while ((n = in.read(buf)) > 0) {
                    out.write(buf, 0, n);
                    done += n;
                    if (total > 0) {
                        int pct = (int) (done * 100 / total);
                        if (pct != last) {
                            last = pct;
                            reportUpdate("progress", pct, "");
                        }
                    }
                }
            }
            Uri uri = FileProvider.getUriForFile(MainActivity.this, getPackageName() + ".fileprovider", apk);
            Intent install = new Intent(Intent.ACTION_VIEW);
            install.setDataAndType(uri, "application/vnd.android.package-archive");
            install.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
            runOnUiThread(() -> {
                try {
                    startActivity(install);
                    reportUpdate("done", 100, "");
                } catch (Exception e) {
                    reportUpdate("error", 0, String.valueOf(e.getMessage()));
                }
            });
        } catch (Exception e) {
            reportUpdate("error", 0, String.valueOf(e.getMessage()));
        } finally {
            if (conn != null) conn.disconnect();
            updating.set(false);
        }
    }

    public final class NativeBridge {
        /**
         * App 内更新：返回 started（开始下载，进度看 window.__wrUpdate）/ need_permission（打开了「安装未知应用」设置页）
         * / busy（正在下载）/ error。只从当前系统网页的服务器下载 /app.apk，不接受别的地址。
         */
        @JavascriptInterface
        public String installUpdate() {
            try {
                if (Build.VERSION.SDK_INT >= 26 && !getPackageManager().canRequestPackageInstalls()) {
                    runOnUiThread(() -> {
                        try {
                            startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                                    Uri.parse("package:" + getPackageName())));
                        } catch (Exception ignored) {
                            // 打不开设置页：网页上会提示怎么手动打开
                        }
                    });
                    return "need_permission";
                }
                String page = currentUrl();
                Uri u = page == null ? null : Uri.parse(page);
                if (u == null || !"https".equals(u.getScheme()) || u.getHost() == null || "localhost".equals(u.getHost())) {
                    return "error";
                }
                if (!updating.compareAndSet(false, true)) return "busy";
                String apkUrl = "https://" + u.getEncodedAuthority() + "/app.apk";
                new Thread(() -> downloadUpdate(apkUrl), "app-update").start();
                return "started";
            } catch (Exception e) {
                updating.set(false);
                return "error";
            }
        }

        @JavascriptInterface
        public String wifiIpv4() {
            try {
                AtomicBoolean local = new AtomicBoolean();
                CountDownLatch checked = new CountDownLatch(1);
                runOnUiThread(() -> {
                    try {
                        String url = getBridge().getWebView().getUrl();
                        local.set(url != null && "localhost".equals(Uri.parse(url).getHost()));
                    } catch (Exception ignored) {
                        // 取不到页面地址时保持禁用。
                    } finally {
                        checked.countDown();
                    }
                });
                if (!checked.await(1, TimeUnit.SECONDS) || !local.get()) return "";

                ConnectivityManager manager = getSystemService(ConnectivityManager.class);
                if (manager != null) {
                    Network[] networks = manager.getAllNetworks();
                    for (int transport : new int[] {NetworkCapabilities.TRANSPORT_WIFI,
                            NetworkCapabilities.TRANSPORT_ETHERNET}) {
                        for (Network network : networks) {
                            NetworkCapabilities caps = manager.getNetworkCapabilities(network);
                            if (caps == null || !caps.hasTransport(transport)) continue;
                            LinkProperties links = manager.getLinkProperties(network);
                            if (links == null) continue;
                            for (LinkAddress link : links.getLinkAddresses()) {
                                InetAddress ip = link.getAddress();
                                if (isLocalIpv4(ip)) return ip.getHostAddress() + "/" + link.getPrefixLength();
                            }
                        }
                    }
                }

                String fallback = "";
                Enumeration<NetworkInterface> interfaces = NetworkInterface.getNetworkInterfaces();
                while (interfaces != null && interfaces.hasMoreElements()) {
                    NetworkInterface iface = interfaces.nextElement();
                    if (!iface.isUp()) continue;
                    for (InterfaceAddress address : iface.getInterfaceAddresses()) {
                        InetAddress ip = address.getAddress();
                        if (!isLocalIpv4(ip)) continue;
                        String cidr = ip.getHostAddress() + "/" + address.getNetworkPrefixLength();
                        if (iface.getName().startsWith("wlan")) return cidr;
                        if (fallback.isEmpty()) fallback = cidr;
                    }
                }
                return fallback;
            } catch (Exception ignored) {
                return "";
            }
        }
    }

    private static boolean isLocalIpv4(InetAddress ip) {
        return ip instanceof Inet4Address && !ip.isLoopbackAddress() && ip.isSiteLocalAddress();
    }
}
