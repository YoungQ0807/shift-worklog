'use strict';
/* 日间 / 黑夜：WinCC、网络拓扑、监控视频拓扑三个独立页面共用，给 <html> 加 data-theme。
   嵌在系统里：跟着外层页面的 class（src/theme.js），外层一换马上跟着变。单独打开：按本机记的选择，没选过 = 日间。
   打印永远日间。导出的离线 HTML 里没有这个文件，保持日间。 */
(() => {
  let host = null, printing = false;
  try { if (parent !== window) host = parent.document.getElementById('app') && parent.document.documentElement; } catch { /* 别的网站嵌的 */ }
  const dark = () => { if (host) return host.classList.contains('dark'); try { return localStorage.getItem('theme') === 'dark'; } catch { return false; } };
  const paint = () => {
    const m = !printing && dark() ? 'dark' : 'light', root = document.documentElement;
    if (root.dataset.theme === m) return;
    root.dataset.theme = m; dispatchEvent(new Event('themechange'));
  };
  paint();
  if (host) new MutationObserver(paint).observe(host, { attributes: true, attributeFilter: ['class'] });
  addEventListener('storage', paint);
  addEventListener('beforeprint', () => { printing = true; paint(); });
  addEventListener('afterprint', () => { printing = false; paint(); });
})();
