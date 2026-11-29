package rs.workrecord.app;

import android.content.ClipData;
import android.content.Intent;
import android.net.ConnectivityManager;
import android.net.LinkAddress;
import android.net.LinkProperties;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.Uri;
import android.os.Bundle;
import android.util.Base64;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import android.widget.Toast;

import androidx.activity.OnBackPressedCallback;
import androidx.core.content.FileProvider;

import com.getcapacitor.BridgeActivity;

import java.io.File;
import java.io.FileOutputStream;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InterfaceAddress;
import java.net.NetworkInterface;
import java.util.Enumeration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * App 外壳：本地页面按手机网段扫描服务器，也可手动填地址，再打开系统网页（证书已打包）。
 * WorkRecordNative 只在 WebView 当前页面的主机名是 localhost 时返回 IPv4 和前缀长度。
 * WorkRecordNative.shareImage（App 1.0.3 起）：系统网页把一条任务画成的图片（JPEG，base64）交给手机的分享菜单，用来发到微信群
 * （WebView 不支持网页的 navigator.share；见 frontend/src/shareCard.js）。图片写在 App 的缓存目录，用 FileProvider 给微信读。
 * 网页里的下载（例如新版本安装包 http://服务器/app.apk、导出的 Excel）交给手机浏览器 / 系统去下载，WebView 自己不会下载。
 * 返回键 / 返回手势：网页能后退就后退（网页里打开弹窗时压了一条历史，后退 = 关弹窗，见 frontend/src/backClose.js）；
 * 退到头了要 2 秒内再按一次才回桌面。没有装 @capacitor/app 时 Capacitor 不管返回键，Android 默认直接关掉 App。
 */
public class MainActivity extends BridgeActivity {
    private long lastBack = 0;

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

    public final class NativeBridge {
        /** 打开分享菜单分享一张 JPEG（base64，不带 data: 前缀）。成功打开菜单返回 true。 */
        @JavascriptInterface
        public boolean shareImage(String base64, String title) {
            try {
                byte[] data = Base64.decode(base64, Base64.DEFAULT);
                if (data.length == 0 || data.length > 20 * 1024 * 1024) return false;
                File dir = new File(getCacheDir(), "share");
                if (!dir.isDirectory() && !dir.mkdirs()) return false;
                File[] old = dir.listFiles();
                if (old != null) {
                    for (File f : old) f.delete(); // 上一次分享的图片（微信已经读完了）
                }
                File file = new File(dir, "task-" + System.currentTimeMillis() + ".jpg");
                try (FileOutputStream out = new FileOutputStream(file)) {
                    out.write(data);
                }
                Uri uri = FileProvider.getUriForFile(MainActivity.this, getPackageName() + ".fileprovider", file);
                Intent send = new Intent(Intent.ACTION_SEND);
                send.setType("image/jpeg");
                send.putExtra(Intent.EXTRA_STREAM, uri);
                send.setClipData(ClipData.newRawUri("", uri)); // 让分享菜单里选中的应用（微信）有权限读这张图
                send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                Intent chooser = Intent.createChooser(send, title == null ? "" : title);
                chooser.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                runOnUiThread(() -> {
                    try {
                        startActivity(chooser);
                    } catch (Exception ignored) {
                        // 没有能分享的应用：什么都不做
                    }
                });
                return true;
            } catch (Exception ignored) {
                return false;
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
