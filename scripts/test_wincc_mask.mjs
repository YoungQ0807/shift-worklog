// 脱敏 / 还原工具的测试：node scripts/test_wincc_mask.mjs
// 最要紧的两条：真实文字不能进脱敏文件；还原后变量一个都不能错。
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = f => fs.readFileSync(new URL(f, import.meta.url), 'utf8'), html = read('./wincc-mask.html');
const MASK = vm.runInNewContext(/<script id="core">([\s\S]*?)<\/script>/.exec(html)[1] + ';MASK', {});
const plain = v => JSON.parse(JSON.stringify(v));
let n = 0; const secrets = [], S = (tag = '', tail = '') => { const s = `Zq${tag}机密${++n}`; secrets.push(s); return s + tail; };
const box = (Type, Left, Top, Width, Height, more = {}) => ({ order: 1, ObjectName: S('Obj'), Type, Left, Top, Width, Height, Layer: 0, Visible: true, points: [], dynamics: [], ...more });
const dev = S('M1'), run = dev + '.RUN', flt = dev + '.FLT', lvl = S('lvl', '_LEVEL'), quoted = S('q'), tagv = S('scr'), pump = S('p', '_pump.png'), redPump = S('r', '.png'), img = 'data:image/png;base64,iVBORw0KGgoAAAA' + 'QQ==';
const page = { schema: 'pdl-static-1', exportVersion: 5, picture: { Name: S('Page'), PictureWidth: 1920, PictureHeight: 1080, BackColor: 255 }, [S('top')]: S(), objects: [
  box('GraphicObject', 10, 20, 64, 48, { ObjectName: S('n', '_Pumpa'), PictureName: pump, dynamics: [
    { index: 1, Name: 'PictureName', DisplayName: S('dis'), kind: 'HMIDynamicDialog', data: { SourceCode: `'${run}'`, ResultType: 1, AnalogResultInfos: { ElseCase: S('e'), items: [{ RangeTo: 0, Value: pump }, { RangeTo: 77.5, Value: redPump, VarName: flt }] }, Trigger: { Name: S('tr'), VarName: run, CycleType: 3 }, VariableTriggers: { items: [{ VarName: flt }] }, [S('k')]: S() } },
    { index: 2, Name: 'BackColor', kind: 'HMIDynamicDialog', data: { SourceCode: `'${quoted}' > 42 && !('${flt}')`, BinaryResultInfo: { PositiveValue: 65280, NegativeValue: 255 } } },
    { index: 3, Name: S('prop'), kind: S('kind'), data: { SourceCode: `Dim ${S('vb')}\nx = HMIRuntime.Tags("${tagv}").Read ' ${S('cm')}` } }, { index: 4, Name: 'Visible', DynamicStateType: 3, error: S('er') }] }),
  box('HMIIOField', 100, 100, 80, 20, { OutputValue: 5678.9, ProcessValue: S(), OutputFormat: '999.99', TagName: lvl, TagPrefix: S('px'), MinimumValue: 0, MaximumValue: 4321 }),
  box('HMIStaticText', 0, 0, 90, 20, { Text: S('t', '渣浆泵\n第二行'), FontName: S('f') }), box('HMIStaticText', 0, 0, 90, 20, { Text: 'kPa' }), box('HMIPictureWindow', 0, 0, 9, 9, { PictureName: S('w', '.pdl') }),
  box('HMIPolyLine', 0, 0, 9, 9, { points: [[1, 2], [3.14159, 4], [S(), 2]] }), box('HMIGroup', 5, 5, 9, 9, { children: [box(S('ty'), 5, 5, 1, 1, { exportError: S('x') })] }), box('constructor', S(), 1, 1, 1), null, S(),
], images: { [pump]: { path: S(), data: img }, [redPump]: { error: S() }, [S()]: { data: S() } }, diagnostics: S('dg') };

const book = MASK.newBook('abcdefgh12'), r = MASK.mask([{ name: S('file', '.json'), data: page }, { name: 'x', data: { a: S() } }], book);
const G = r.pics.find(p => p.name === pump).code, text = MASK.text(r.masked, new Map([[G, { icon: 'pump', w: 64, h: 48 }]])), m = JSON.parse(text);
for (const s of secrets) assert.ok(!text.toLowerCase().includes(s.toLowerCase()), '脱敏文件泄露了：' + s);
assert.ok(!/Zq|机密|77\.5|4321|5678|\b42\b|data:image/i.test(text)); assert.equal(r.bad, 1);

const real = Object.fromEntries(book.json().vars.map(x => [x[0], x[1]])), V = Object.fromEntries(Object.entries(real).map(([k, v]) => [v, k])), o = m.pages[0].objects;
assert.deepEqual(Object.values(real).sort(), [run, flt, lvl, quoted, tagv].sort()); // 每个变量都收到了，没有重复
assert.equal(o[0].type, 'HMIGraphicObject'); assert.deepEqual(o[0].words, ['泵']); assert.equal(o[0].image, G); assert.equal(m.images[G].icon, 'pump');
assert.equal(o[0].dyn[0].expr, V[run]); assert.equal(o[0].dyn[0].ranges[1].var, V[flt]); assert.match(o[0].dyn[0].ranges[1].to, /^K\d{4}$/); assert.match(o[0].dyn[0].ranges[1].value, /^G\d{4}$/); assert.equal(o[0].dyn[0].ranges[0].to, 0);
assert.match(o[0].dyn[1].expr, new RegExp(`^${V[quoted]} > K\\d{4} && !\\(${V[flt]}\\)$`)); assert.deepEqual(o[0].dyn[1].binary, { yes: 65280, no: 255 });
assert.deepEqual(o[0].dyn[2], { prop: '其他', kind: '其他', script: true, scriptVars: [V[tagv]] }); assert.equal(o[0].dyn[3].unreadable, true); assert.equal(o[0].dyn[3].state, 3);
assert.deepEqual(m.vars[V[run]].words, ['运行']); assert.deepEqual(m.vars[V[flt]].words, ['故障']); assert.deepEqual(m.vars[V[lvl]].words, ['液位']); assert.equal(m.vars[V[run]].device, m.vars[V[flt]].device); assert.ok(m.vars[V[run]].device);
assert.equal(o[1].dec, 2); assert.equal(o[1].var, V[lvl]); assert.equal(o[1].min, 0); assert.match(o[1].max, /^K/); assert.deepEqual(o[3].words, ['kPa']); assert.equal(o[4].image, '子画面'); assert.deepEqual(o[5].points, [[1, 2], [3.1, 4]]); assert.equal(o[6].children[0].type, '其他');
// 安全检查自己也要管用
for (const bad of [{ text: '泵 1' }, { [S()]: 1 }, { expr: 'V0001 > abc' }, { words: ['x'] }, { expr: '42' }]) assert.throws(() => MASK.safe(bad, 'abcdefgh12'));

// 用以前的密码本再做一次，代号不变，新的接着编
const again = MASK.newBook('abcdefgh12', plain(book.json())), page2 = plain(page); page2.objects.unshift(box('HMIIOField', 1, 1, 1, 1, { TagName: S('new') }));
const r2 = MASK.mask([{ name: secrets.find(s => s.startsWith('Zqfile')) + '.json', data: page2 }], again), V2 = Object.fromEntries(again.json().vars.map(x => [x[1], x[0]]));
for (const k of Object.keys(V)) assert.equal(V2[k], V[k]); assert.equal(r2.masked.pages[0].objects[1].id, o[0].id); assert.equal(r2.masked.pages[0].objects[1].image, G);

// 还原
const it = (id, label, bind) => ({ id, type: 'pump', x: 0, y: 0, w: 90, h: 70, label_zh: label, label_sr: label, label_en: label, bind }), K = o[1].max;
const drawn = { wincc_screen: 1, book: 'abcdefgh12', name_zh: m.pages[0].id, name_sr: 'x', name_en: '', tags: { 1: V[run], 2: V[flt], 3: V[lvl], 4: 'V9999', 5: ['A', V[tagv]] },
  data: { w: 100, h: 100, items: [it('a', o[2].text, { run: 1, fault: 2, invF: true }), it('b', '泵 T9999', { level: 3, min: 0, max: K }), it('c', '', { run: 4 }), it('d', 'd', { value: 5, on: 'K9999' })], pipes: [{ id: 'p', pts: [[0, 0], [1, 1]], bind: { run: 1 } }] } };
const back = plain(MASK.restore(drawn, plain(book.json()), 'B', [run, 'ns=1;s=t|' + flt, 'x' + lvl, 'a:' + tagv, 'b:' + tagv]));
assert.deepEqual(back.screen.tags, { 1: ['B', run], 2: ['B', 'ns=1;s=t|' + flt], 3: ['B', lvl], 5: ['B', tagv] });
assert.match(back.screen.data.items[0].label_zh, /渣浆泵 第二行$/); assert.deepEqual(back.screen.data.items[1].bind, { level: 3, min: 0, max: 4321 }); assert.deepEqual(back.screen.data.items[2].bind, {}); assert.deepEqual(back.screen.data.items[3].bind, { value: 5 });
assert.equal(back.problems.length, 6, back.problems.join('\n')); // V9999、T9999、K9999、c 的运行、点表里没有的、分不清的
assert.deepEqual(back.rows[1].slice(1), ['故障（反向）', 'ns=1;s=t|' + flt, '有']); assert.equal(back.rows.length, 5); assert.ok(!('book' in back.screen));
assert.throws(() => MASK.restore({ ...drawn, book: 'other' }, plain(book.json()), 'A'), /不是一套/);
assert.deepEqual(plain(MASK.csvItems('\uFEFFItemID,Alias,Unit\r\n"A ""b"", c",x,\r\n"\'=x",,\r\nplain,1,2\r\n')), ['A "b", c', '=x', 'plain']);

// 状态字按位、数值换算
const wb = MASK.newBook('bbbbbbbb11'), wm = plain(MASK.mask([{ name: 'p', data: { picture: {}, objects: [{ ...it('q'), Type: 'HMIGraphicObject', dynamics: [{ Name: 'Visible', kind: 'HMIDynamicDialog', data: { Expression: "'M.STS'", ResultType: 2, BitResultInfo: { BitNumber: 3, BitSetValue: true, BitNotSetValue: false } } }, { Name: 'OutputValue', kind: 'HMIDynamicDialog', data: { Expression: "'M.F' / 100", ResultType: 0 } }] }] } }], wb).masked), wd = wm.pages[0].objects[0].dyn;
assert.deepEqual([wd[0].expr, wd[0].bit, wd[0].binary, wd[0].result], ['V0001', 3, { yes: true, no: false }, 2]); const wk = /K\d+/.exec(wd[1].expr)[0];
const wr = plain(MASK.restore({ wincc_screen: 1, book: 'bbbbbbbb11', name_zh: 'a', data: { w: 9, h: 9, items: [it('a', 'a', { run: 'V0001', runBit: 3 }), it('b', 'b', { value: 'V0002', div: wk }), it('c', 'c', { value: 'V0002', div: 0 }), it('d', 'd', { value: 'V0002', mul: 'K9999' })], pipes: [] } }, plain(wb.json()), 'A'));
assert.equal(wr.screen.data.items[0].bind.runBit, 3); assert.equal(wr.rows[0][1], '运行（第 3 位）'); assert.deepEqual(Object.entries(wr.screen.data.items[1].bind), [['value', 2], ['mul', .01]]); assert.deepEqual(wr.screen.data.items[2].bind, {}); assert.deepEqual(wr.screen.data.items[3].bind, {});

// 审查（Codex）查出的绑错情况：一律不绑并说明，不能悄悄换成默认值
const R1 = (bind, more = {}) => plain(MASK.restore({ wincc_screen: 1, book: 'bbbbbbbb11', name_zh: 'a', ...more, data: { w: 200, h: 200, items: [].concat(bind).map((b, i) => ({ ...it('i' + i, 'x' + i, b) })), pipes: [] } }, plain(wb.json()), 'A')), B1 = r => r.screen.data.items.map(i => i.bind);
for (const b of [{ run: 'V0001', runBit: 32 }, { run: 'V0001', runBit: '3' }, { run: 'V0001', runBit: -1 }, { fault: 'V0001', faultBit: 1.5 }, { run: 'V0001', on: 'K9999' }, { level: 'V0002', min: 0, max: 'K9999' }, { value: 'V0002', mul: false }, { value: 'V0002', div: true }, { value: 'V0002', div: 0 }]) { const r = R1(b); assert.deepEqual(['run', 'fault', 'value', 'level'].filter(k => k in B1(r)[0]), [], JSON.stringify(b)); assert.equal(r.rows.length, 0); assert.equal(r.unused.length, 2); assert.equal(r.problems.length, 1, r.problems.join()); }
const hitNo = R1([{ run: 1 }, { fault: 'V0002' }]); assert.deepEqual(B1(hitNo)[0], {}); assert.equal(hitNo.screen.tags[B1(hitNo)[1].fault][1], 'M.F'); // 没有对照的编号不能被占用
assert.deepEqual(R1({ run: 1 }, { tags: { '01': 'V0001' } }).screen.tags, { 1: ['A', 'M.STS'] }); assert.deepEqual(B1(R1({ run: 1 }, { tags: { '01': 'V0001', 1: 'V0002' } }))[0], {});
// 同一本旧密码本分头用两次：新代号会撞，不是那次的密码本不能用；更新的可以
const b0 = MASK.newBook('cccccccc11', null, 'rev00000'), bx = MASK.newBook('cccccccc11', plain(b0.json()), 'revxxxxx'), by = MASK.newBook('cccccccc11', plain(b0.json()), 'revyyyyy'); bx.code('V', 'X'); by.code('V', 'Y');
const sx = { wincc_screen: 1, book: 'cccccccc11', rev: 'revxxxxx', data: { w: 200, h: 200, items: [it('a', 'a', { run: 'V0001' })], pipes: [] } }, bz = MASK.newBook('cccccccc11', plain(bx.json()), 'revzzzzz');
assert.equal(MASK.restore(sx, plain(bz.json()), 'A').screen.tags[1][1], 'X'); assert.throws(() => MASK.restore(sx, plain(by.json()), 'A'), /不是这次导出/); assert.match(MASK.restore({ ...sx, rev: undefined }, plain(bx.json()), 'A').problems[0], /没写是哪一次/);
const rm = JSON.parse(MASK.text(MASK.mask([{ name: 'p', data: { picture: {}, objects: [] } }], bz).masked)); assert.equal(rm.rev, 'revzzzzz'); assert.equal(JSON.parse(MASK.plain(MASK.mask([{ name: 'p', data: { picture: {}, objects: [] } }], bz, new Map(), true).masked, bz)).rev, 'revzzzzz');

// 一个文件里多张画面
assert.equal(MASK.screens(drawn).length, 1); assert.equal(MASK.screens({ wincc_screens: 1, screens: [drawn, drawn] }).length, 2); assert.equal(MASK.fileName('a/b:c.PDL', 0), '01-a_b_c.wincc.json'); assert.equal(MASK.fileName('', 11), '12-screen.wincc.json');

// 不脱敏的版本：名称是真的，变量仍用代号；组合拆开成绝对坐标；AI 的回答逐项检查
const gp = { picture: { PictureWidth: 500, PictureHeight: 400 }, objects: [box('HMIGroup', 100, 100, 50, 50, { children: [box('HMICircle', 5, 5, 10, 10)] }), box('HMIGroup', 200, 200, 50, 50, { children: [box('HMICircle', 210, 210, 10, 10, { Text: 'P1001', dynamics: [{ Name: 'BackColor', kind: 'HMIDynamicDialog', data: { SourceCode: "'M.RUN' > 42" } }, { Name: 'Left', kind: 'HMIScriptInfo', data: { SourceCode: 'x = 1' } }] })] })] };
const b3 = MASK.newBook('zzzzzzzz11'), real3 = JSON.parse(MASK.plain(MASK.mask([{ name: 'p', data: gp }], b3, new Map(), true).masked, b3)), ob = real3.pages[0].objects;
assert.deepEqual([ob[1].x, ob[1].y, ob[3].x, ob[3].y], [105, 105, 210, 210]); assert.equal(ob[3].text, 'P1001'); assert.equal(ob[3].dyn[0].expr, 'V0001 > 42'); assert.equal(ob[3].dyn[1].source, 'x = 1'); assert.equal(real3.vars.V0001.name, 'M.RUN');
assert.ok(!MASK.text(MASK.mask([{ name: 'p', data: gp }], MASK.newBook('zzzzzzzz11')).masked).includes('x = 1'));
const ai = MASK.answer('好的：\n```json\n' + JSON.stringify({ wincc_screen: 1, book: 'zzzzzzzz11_real', name_zh: 'a', data: { w: 500, h: 400, items: [it('a', 'P1001', { run: 'V0001' }), { ...it('b', '怪', {}), type: 'robot' }, { ...it('c', '坏', {}), x: '5' }, { ...it('d', '外', { run: 'V7777' }), x: 9999 }], pipes: [{ pts: [[0, 0]] }] } }) + '\n```\n完成');
const b4 = plain(MASK.restore(ai, plain(b3.json()), 'A')); assert.equal(b4.screen.data.items[0].label_zh, 'P1001'); assert.deepEqual(b4.screen.tags, { 1: ['A', 'M.RUN'] }); assert.equal(b4.screen.data.items[0].bind.run, 1); assert.equal(b4.screen.data.items.length, 2); assert.equal(b4.screen.data.pipes.length, 0); assert.equal(b4.problems.length, 6, b4.problems.join('\n')); assert.throws(() => MASK.answer('{"a":'), /不完整|没有找到/);

// 猜设备类型：按文件名、对象名、旁边的文字；互相矛盾就不猜
const im = (name, pic, x, more = {}) => box('HMIGraphicObject', x, 0, 50, 50, { ObjectName: name, PictureName: pic, ...more }), tx = (Text, x) => box('HMIStaticText', x, 55, 50, 20, { Text });
const gm = MASK.mask([{ name: 'p', data: { picture: {}, objects: [im('a1', 'x1.png', 0), tx('1#渣浆泵', 0), im('a2', 'x1.png', 300), tx('2#渣浆泵', 300), im('b', 'VALVE_red.bmp', 600), im('c', 'pump_motor.png', 900), im('d', 'x9.png', 1200), im('e', 'FlowMeter1.png', 1500)] } }], MASK.newBook('gggggggg11'));
assert.deepEqual(plain(MASK.guess(gm.masked, gm.pics.map(p => [p.code]))).map((v, i) => gm.pics[i].name + ':' + v).sort(), ['FlowMeter1.png:flowmeter', 'VALVE_red.bmp:valve', 'pump_motor.png:', 'x1.png:pump', 'x9.png:']);
// 同一形状：整体变色、局部变色算一种；形状不同、比例不同不算
const look = (f, l, ratio = 1) => ({ ratio, fg: Array.from({ length: 100 }, (_, i) => f(i)), lum: Array.from({ length: 100 }, (_, i) => l(i)) }), half = i => i < 60, stripe = i => i % 10 * 20;
const base = look(half, stripe); assert.ok(MASK.sameShape(base, look(half, i => stripe(i) * .4 + 50))); assert.ok(MASK.sameShape(base, look(half, i => i < 20 ? 255 - stripe(i) : stripe(i))));
assert.ok(!MASK.sameShape(base, look(i => i >= 40, stripe))); assert.ok(!MASK.sameShape(base, look(half, stripe, 1.2))); assert.ok(!MASK.sameShape(base, look(half, i => (i * 7) % 13 * 15 + 30)));
// 选过的类型记在密码本里
const ib = MASK.newBook('gggggggg11'); ib.icons.set('G0001', 'valve'); assert.equal(MASK.newBook('gggggggg11', plain(ib.json())).icons.get('G0001'), 'valve'); assert.equal(MASK.newBook('gggggggg11', { icons: [['G0001', '<b>']] }).icons.size, 0);
MASK.text(gm.masked, new Map([[gm.pics[0].code, { icon: 'pump', color: '红', same: 'G0002' }]])); assert.throws(() => MASK.text(gm.masked, new Map([[gm.pics[0].code, { color: '机密' }]])));

// 数据面板：分组、表格位置原样留着；单位、说明文字也换回真名；没有名称的格子用行名和列名说明；参数按钮不能被去掉
const pbk = MASK.newBook('pppppppp11', null, 'revpanel1'); for (const [c, x] of [['T', '矿浆 T'], ['T', '铜'], ['T', 'g/t'], ['T', '长'.repeat(150)], ['V', 'X.CU']]) pbk.code(c, x);
const pf = (id, type, more) => ({ id, type, x: 0, y: 0, w: 50, h: 20, bind: {}, ...more });
const pr = plain(MASK.restore({ wincc_screen: 1, book: 'pppppppp11', rev: 'revpanel1', name_zh: 'a', data: { panel: 'assay', w: 500, h: 400, pipes: [], items: [pf('g', 'frame', { label_zh: '化验', tab: true }), pf('c', 'text', { g: 'g', row: 0, col: 1, label_zh: 'T0001' }), pf('r', 'text', { g: 'g', row: 1, col: 0, label_zh: 'T0002' }), pf('v', 'value', { g: 'g', row: 1, col: 1, unit: 'T0003', dec: 2, bind: { value: 'V0001' } }), pf('n', 'text', { g: 'g', label_zh: 'T0004' }), pf('b', 'button', { open: 'assay' })] } }, plain(pbk.json()), 'A'));
assert.deepEqual(pr.problems, []); assert.equal(pr.rows[0][0], '铜 · 矿浆 T'); assert.equal(pr.screen.data.panel, 'assay'); assert.deepEqual([pr.screen.data.items[3].unit, pr.screen.data.items[3].dec, pr.screen.data.items[3].g, pr.screen.data.items[4].label_zh.length, pr.screen.data.items[5].open], ['g/t', 2, 'g', 150, 'assay']);

// 文件自带的 wait 会绕过密码本直接绑信号；反向只认 true / false；面板可以不写坐标
const pw = plain(MASK.restore({ wincc_screen: 1, book: 'pppppppp11', rev: 'revpanel1', name_zh: 'a', data: { panel: 'x', w: 500, h: 400, pipes: [], items: [{ id: 'a', type: 'value', bind: { value: 'V0001', mul: 'K9999' }, wait: { value: ['B', 'T2'] } }, { id: 'b', type: 'lamp', bind: { run: 'V0001', inv: 1 } }] } }, plain(pbk.json()), 'A'));
assert.equal(pw.screen.data.items.length, 2); assert.deepEqual(pw.screen.data.items.map(i => [i.bind, i.wait]), [[{}, undefined], [{}, undefined]]); assert.equal(pw.rows.length, 0); assert.equal(pw.problems.length, 2);

// 图形类型：系统的 draw.js、这个工具、给 AI 的指令三处一致（漏了的，系统导入时会悄悄丢掉）
const DRAW = vm.runInNewContext(read('../frontend/public/wincc-app/draw.js') + ';DRAW', {}), prompt = read('./wincc-ai-prompt.md');
assert.deepEqual([...MASK.ICONS.map(i => i[0]).filter(k => k && !['pipe', 'background', 'other'].includes(k)), 'value', 'text', 'frame', 'button'].sort(), [...DRAW.TYPES].sort());
for (const k of DRAW.TYPES) { const [w, h] = DRAW.size(k); if (k !== 'frame' && k !== 'button' /* 参数按钮在系统里加，不让 AI 画 */) assert.ok(new RegExp(`${k} [^(]+\\(${w}×${h}\\)`).test(prompt), `指令里的 ${k} 应是 ${w}×${h}`); }

// 两个工具的词表要一致；不许联网
const chk = read('./wincc-json-check.html'), list = (h, k) => new RegExp(`const ${k} = words\\(([^)]*)\\)`).exec(h)[1]; for (const k of ['TYPES', 'PROPS', 'KINDS']) assert.equal(list(html, k), list(chk, k));
assert.match(html, /default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; form-action 'none'/); assert.ok(!/https?:\/\//.test(html));
console.log('脱敏和还原工具：全部通过');
if (process.argv[2]) { fs.writeFileSync(process.argv[2], JSON.stringify(page)); console.log(text); }
