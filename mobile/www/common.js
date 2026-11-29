// App 外壳的两个本地页面共用：三语文字（跟着手机语言）、保存的服务器地址
var L = (navigator.language || 'en').toLowerCase();
var LANG = L.indexOf('zh') === 0 ? 'zh' : (L.indexOf('sr') === 0 || L.indexOf('hr') === 0 || L.indexOf('bs') === 0) ? 'sr' : 'en';
var TXT = {
  zh: { title: '工作记录系统', addr: '服务器地址', hint: '就是电脑浏览器里打开系统用的地址，例如 192.168.1.60', go: '连接',
        bad: '地址不对：只填 IP 或电脑名，例如 192.168.1.60', fail: '连不上服务器', failHint: '请确认手机连着厂里的 Wi-Fi，服务器地址没有变。',
        retry: '重试', change: '修改服务器地址', now: '现在的地址：',
        scanning: function (net, done, total) { return '正在扫描 ' + net + '… ' + done + '/' + total; },
        found: function (count) { return '找到 ' + count + ' 个服务器'; },
        noWifi: '没取到手机的 Wi-Fi 地址，请连上厂里的 Wi-Fi 后点重新扫描，或手动填写。',
        noServers: '没有找到服务器。手机和服务器可能不在同一网段，请手动填写地址。',
        rescan: '重新扫描', manual: '或者手动填写地址' },
  sr: { title: 'Radni dnevnik', addr: 'Adresa servera', hint: 'Ista adresa kao u pregledaču na računaru, npr. 192.168.1.60', go: 'Poveži',
        bad: 'Pogrešna adresa: samo IP ili ime računara, npr. 192.168.1.60', fail: 'Nema veze sa serverom', failHint: 'Proverite da je telefon na fabričkom Wi-Fi-ju i da se adresa servera nije promenila.',
        retry: 'Pokušaj ponovo', change: 'Promeni adresu servera', now: 'Sadašnja adresa: ',
        scanning: function (net, done, total) { return 'Traženje servera na mreži ' + net + '… ' + done + '/' + total; },
        found: function (count) { return 'Pronađeno servera: ' + count; },
        noWifi: 'Nema Wi-Fi adrese. Povežite se na fabrički Wi-Fi pa skenirajte ponovo ili unesite adresu ručno.',
        noServers: 'Nema pronađenih servera. Telefon i server možda nisu na istoj mreži. Unesite adresu ručno.',
        rescan: 'Skeniraj ponovo', manual: 'Ili unesite adresu ručno' },
  en: { title: 'Work Log', addr: 'Server address', hint: 'The same address you open the system with on a computer, e.g. 192.168.1.60', go: 'Connect',
        bad: 'Invalid address: just an IP or computer name, e.g. 192.168.1.60', fail: 'Cannot reach the server', failHint: 'Make sure the phone is on the factory Wi-Fi and the server address has not changed.',
        retry: 'Retry', change: 'Change server address', now: 'Current address: ',
        scanning: function (net, done, total) { return 'Scanning ' + net + '… ' + done + '/' + total; },
        found: function (count) { return 'Servers found: ' + count; },
        noWifi: 'No Wi-Fi address. Connect to the plant Wi-Fi and scan again, or enter the address manually.',
        noServers: 'No servers found. Your phone and the server may be on different networks. Enter the address manually.',
        rescan: 'Scan again', manual: 'Or enter the address manually' },
}[LANG];
function getServer() { try { return localStorage.getItem('server') || ''; } catch (e) { return ''; } }
function setServer(v) { try { localStorage.setItem('server', v); } catch (e) { /* 忽略 */ } }
// 「192.168.1.60」「https://192.168.1.60/」「worklog」都认，只留主机名（可带端口）
function cleanAddr(v) {
  v = (v || '').trim().replace(/^[a-z]+:\/\//i, '').replace(/\/.*$/, '');
  return /^[A-Za-z0-9]([A-Za-z0-9.\-]*[A-Za-z0-9])?(:\d{1,5})?$/.test(v) ? v : '';
}
function openServer(addr) { location.replace('https://' + addr + '/'); }

// 返回网段和探测顺序。同一 /24 优先，每次最多探测手机所在的一个 /22。
function scanTargets(ip, prefix) {
  if (!/^\d{1,3}(\.\d{1,3}){3}$/.test(ip)) return null;
  var octets = ip.split('.').map(Number);
  if (octets.some(function (octet) { return octet > 255; })) return null;
  if (prefix === undefined) prefix = 24;
  if (!/^\d+$/.test(prefix)) return null;
  prefix = Math.max(22, Math.min(30, Number(prefix)));

  function dotted(value) {
    return [value >>> 24, (value >>> 16) & 255, (value >>> 8) & 255, value & 255].join('.');
  }
  var phone = octets.reduce(function (value, octet) { return value * 256 + octet; }, 0);
  var size = Math.pow(2, 32 - prefix);
  var base = Math.floor(phone / size) * size;
  var same24 = [];
  var others = [];
  for (var addr = base + 1; addr < base + size - 1; addr++) {
    if (addr === phone) continue;
    var group = (addr >>> 8) === (phone >>> 8) ? same24 : others;
    group.push(dotted(addr));
  }
  return { network: dotted(base) + '/' + prefix, targets: same24.concat(others) };
}

function fill() {
  document.querySelectorAll('[data-t]').forEach(function (el) { el.textContent = TXT[el.getAttribute('data-t')]; });
  document.title = TXT.title;
}
