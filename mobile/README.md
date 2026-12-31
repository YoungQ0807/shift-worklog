# 安卓 App（Capacitor 外壳）

App 第一次打开时会自动扫描手机所在的 Wi-Fi 网段，找到服务器后点一下即可连接。扫不到可以手动填地址。连接后显示服务器上的系统网页（和浏览器里是同一套）。
**网页功能更新不用重新装 App**，服务器 `update.ps1 -Online` 以后手机上下次打开就是新的。

## 为什么要 App
服务器用 Caddy 内部证书机构签 HTTPS 证书，浏览器要先装根证书；有人怕不安全不肯装。
App 把**这台服务器的根证书**打包在里面（`res/xml/network_security_config.xml` 信任 `@raw/workrecord_ca`），装了就能用。

## 目录
| 路径 | 内容 |
|---|---|
| `www/index.html` | 首次打开或修改地址时扫描 `https://IP/api/discover`（最多一个 /22，先扫同一 /24），也可手动填地址；地址存在 App 本地，下次直接打开 `https://地址/`。三语跟着手机语言 |
| `www/error.html` | 打不开服务器时显示（Capacitor `errorPath`）：重试 / 改地址 |
| `ca/workrecord-ca.crt` | **服务器的根证书**（`http://服务器/ca.crt` 下载的那个，公开的，不是秘密）。打包时复制到 `res/raw/workrecord_ca.crt` |
| `capacitor.config.json` | `allowNavigation: ["*"]`（地址是用户填的）；`appendUserAgent` 打包时改成 `WorkRecordApp/版本号` |
| `android/` | `npx cap add android` 生成后改过：图标、三语名称（`values-zh` / `values-sr` …）、证书配置、`MainActivity`（通过 `WorkRecordNative.wifiIpv4()` 给 localhost 页面提供手机 IPv4 和前缀长度供扫描使用；`WorkRecordNative.installUpdate()`（1.0.3 起）App 内更新：从当前服务器下载 `/app.apk` 到缓存、进度回调网页的 `window.__wrUpdate`、FileProvider 打开安装界面，需要 `REQUEST_INSTALL_PACKAGES` 权限和用户允许「安装未知应用」；下载交给手机浏览器，`/app.apk` 改走 HTTP；返回键：网页能后退就后退，退到头 2 秒内再按一次才退出）、版本号和签名（`app/build.gradle`） |
| 签名钥匙 | **不在仓库里**。GitHub 仓库 → Settings → Secrets and variables → Actions 里的 `ANDROID_KEYSTORE_BASE64`（钥匙文件的 base64）和 `KEYSTORE_PASSWORD`，打包时临时写成 `android/app/release.keystore`。**同一把钥匙签的新版本才能覆盖安装，钥匙文件要另外保存好，不要换**。没设这两个 Secret 时只做编译检查、不发布 |

## 打包和发布
`.github/workflows/android.yml`：PR 里改了 `mobile/` 会打包检查；合并到 master 后打包并发布到 Release **android-latest**（`workrecord.apk` + `version.txt`）。
服务器 `update.ps1 -Online` / `install.ps1` 调 `Update-MobileApk`（`deploy/windows/common.ps1`）下载到 `C:\WorkRecord\data\app\`，
手机浏览器打开 `http://服务器地址/app.apk` 下载（Caddy 80 端口转给程序，`backend/app/main.py` 的 `/app.apk`）。

**要让手机提示更新 App**：改了 `mobile/` 以后把 `package.json` 的 `version` 加一（例如 1.0.0 → 1.0.1）。
网页从 User-Agent 读 App 版本，和 `/api/app-info`（服务器上 `version.txt`）不一样就弹窗提示更新（`frontend/src/components/AppUpdate.vue`）；1.0.3 起在 App 里直接下载安装。

什么时候需要新 App：服务器根证书变了（重装服务器又没按备份恢复证书 → 把新的 `ca.crt` 放到 `ca/workrecord-ca.crt`）、
要加推送 / 扫码这类手机原生功能、改图标或名称。

## 已知限制
- 自动扫描通过 IP 访问 HTTPS。「访问地址」里要包含服务器 IP，证书才会匹配；只有电脑名时请手动填写电脑名。
- 只有安卓（iPhone 要苹果开发者账号签名）。
- 网页里的下载（PDF、导出的 Excel……）1.0.5 起由 App 存到手机：`frontend/src/saveFile.js` 分段交给 `FileSaver.java`。
  Android 10 起存进公共的「下载/MICA」；更旧的手机存在 App 自己的目录，卸载会一起删除。单个文件最大 500 MB。1.0.4 和更旧的 App 不能下载，网页会提示更新。
- 这个容器连不上 Google 的安卓 SDK 下载源，不能在本地打包，靠 GitHub Actions。
