// 结构体检工具的测试：node scripts/test_wincc_json_check.mjs
// 最要紧的一条：文件里的任何文字（包括字段名）都不能出现在报告里。
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const html = fs.readFileSync(new URL('./wincc-json-check.html', import.meta.url), 'utf8');
const core = /<script id="core">([\s\S]*?)<\/script>/.exec(html)[1];
const CHECK = vm.runInNewContext(core + ';CHECK', { atob });
const at = (s, re) => { const m = re.exec(s); assert.ok(m, `报告里没有 ${re}\n${s}`); return m.slice(1).map(Number); };

let n = 0; const secrets = [], S = tag => { const s = `Zq${tag}机密${++n}`; secrets.push(s); return s; };
const png = 'data:image/png;base64,' + Buffer.from([0x89, 0x50, 0x4e, 0x47, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, 0, 0, 0, 64, 0, 0, 0, 48, 8, 6, 0, 0, 0]).toString('base64');
const bmpBytes = Buffer.alloc(54); bmpBytes.write('BM'); bmpBytes.writeInt32LE(120, 18); bmpBytes.writeInt32LE(-90, 22); bmpBytes.writeInt16LE(24, 28);
const pump = S('pump') + '.png', valve = S('valve') + '.bmp', lost = S('lost') + '.emf', tag = S('Tag'), tag2 = S('Tag') + '.Run';
const box = (Type, Left, Top, Width, Height, more = {}) => ({ order: 1, ObjectName: S('Obj'), Type, Left, Top, Width, Height, Layer: 0, Visible: true, points: [], dynamics: [], ...more });
const page = {
  schema: 'pdl-static-1', exportVersion: 5, picture: { Name: S('Page'), PictureWidth: 1920, PictureHeight: 1080 }, [S('top')]: 1,
  objects: [
    box('HMIGraphicObject', 10, 10, 64, 48, { PictureName: pump, dynamics: [
      { index: 1, Name: 'BackColor', DisplayName: S('disp'), DynamicStateType: 2, kind: 'HMIDynamicDialog', data: { VarName: tag, SourceCode: `'${S('src')}' > 1\n${S('src')}`, AnalogResultInfos: { ElseCase: S('else'), items: [{ RangeTo: 1, Value: valve, VarName: tag2 }, { RangeTo: 2, Value: 255 }] } } },
      { index: 2, Name: S('prop'), kind: S('kind'), data: { [S('key')]: { VarName: tag } } }, { index: 3, Name: 'Visible', error: S('err') }] }),
    box('HMIGraphicObject', 90, 10, 64, 48, { PictureName: pump.toUpperCase() }), box('HMIGraphicObject', 90, 90, 64, 48, { PictureName: lost }),
    box('HMIStaticText', 0, 0, 90, 20, { Text: S('text'), FontName: S('font'), FontSize: 12, ForeColor: 0, [S('field')]: S('val') }),
    box('HMIPolyLine', 100, 100, 200, 100, { BorderWidth: 5, BorderColor: 255, points: [[100, 100], [300, 100], [300, 200]] }), box('polyline', 0, 0, 5, 5),
    box('HMIGroup', 500, 500, 100, 100, { children: [box('HMICircle', 510, 510, 20, 20), box(S('type'), 550, 550, 20, 20, { exportError: S('fail') })] }),
    box('HMIGroup', 700, 700, 100, 100, { children: [box('HMICircle', 10, 10, 20, 20)] }), box('HMIGroup', 1, 1, 9, 9, { children: [], exportError: 'Group members unavailable or empty' }),
    box('__proto__', 1, 1, 1, 1), box('HMIIOField', S('num'), 1, 1, 1, { TagPrefix: S('pre'), TagName: tag }), null, 7, S('str'),
  ],
  images: { [pump]: { path: S('path'), data: png }, [valve]: { path: S('path'), data: 'data:image/bmp;base64,' + bmpBytes.toString('base64') }, [lost]: { error: 'Missing or ambiguous file under GraCS' }, [S('img')]: { error: S('ierr') }, [S('img')]: { data: S('data') }, constructor: 5 },
  diagnostics: `nodes=15 VarName=2 issues=1 uncheckedProperties=0 embedded=2 missing=1 folderErrors=0 ${S('diag')}=3`,
};
const { text, unknown } = CHECK.report([{ data: page }, { bad: true }, { data: { a: S('other') } }, { data: null }, { data: { picture: {}, objects: [] } }], new Map([['emf', 2]]));

for (const s of secrets) assert.ok(!text.toLowerCase().includes(s.toLowerCase()), '报告泄露了：' + s);
assert.ok(!/Zq|机密/i.test(text));
assert.ok(unknown.length >= 4); // 不认识的只在本机列出来
assert.deepEqual(at(text, /画面 (\d+) 张；读不出来的 JSON (\d+) 个；不是画面格式的 JSON (\d+) 个/), [2, 1, 2]);
assert.deepEqual(at(text, /画布 (\d+) × (\d+)/), [1920, 1080]);
at(text, /HMIGraphicObject × 3\n/); at(text, /HMIPolyLine × 2\n/); at(text, /可见性带动态 1\n/); at(text, /未列入词表的类型 × 2\n/);
assert.deepEqual(at(text, /坐标像绝对 (\d+)，像相对 (\d+)，分不清 (\d+)，没有成员 (\d+)/), [1, 1, 0, 1]);
assert.deepEqual(at(text, /线和多边形 (\d+)：没有顶点 (\d+).*线段 (\d+)\/(\d+)/), [2, 1, 2, 2]);
at(text, /PNG 带透明 64×48，1 KB，用 2 次/); at(text, /BMP 24 位 120×90/); at(text, /缺图或重名，后缀 emf × 1/); at(text, /规则里的值是图片文件 1 处/);
assert.deepEqual(at(text, /不重复的变量 (\d+) 个/), [2]);
at(text, /AnalogResultInfos 2 条 × 1/); at(text, /nodes=15 VarName=2/); at(text, /BackColor ← HMIDynamicDialog × 1/); at(text, /目录里另外的图片文件：emf × 2/);
assert.match(html, /Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; form-action 'none'/);
assert.ok(!/https?:\/\//.test(html), '工具里不能有外部地址');
// 很深的组合不能卡死或报错
let deep = box('HMICircle', 0, 0, 1, 1); for (let i = 0; i < 300; i++) deep = box('HMIGroup', 0, 0, 9, 9, { children: [deep] });
CHECK.report([{ data: { picture: {}, objects: [deep] } }]);
console.log('结构体检工具：全部通过');
if (process.argv[2]) { fs.writeFileSync(process.argv[2], JSON.stringify(page)); console.log(text); }
