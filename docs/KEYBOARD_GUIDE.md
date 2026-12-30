# 新页面怎么适配键盘操作

给写页面的人看。规则本身在 [RULES.md](RULES.md)「键盘操作」，这里写怎么做、怎么查。只管电脑，手机和平板不装这一套。

## 1. 目标

拔掉鼠标，也能把页面上的事做完：

| 按键 | 作用 |
|---|---|
| 方向键 | 在列表、表格、按钮之间移动；没选中东西时按 ↓ 进入页面上的列表 |
| 回车 | 打开、按下选中的 |
| 空格 | 勾选 |
| Ctrl + 回车 | 保存大表单 |
| Esc | 关闭，一层层退回 |
| Tab | 到下一个控件；一整个列表只占一个 Tab 位 |

三条底线：

1. **方向键只移动，不改值。**
2. **危险的先停在「取消」**，不给快捷保存。
3. **焦点不能丢**：关了弹窗、重画了列表，焦点要回到原来的地方。

## 2. 主系统页面（`frontend/src`）

| 你写的东西 | 要加什么 |
|---|---|
| 一排按钮、链接、勾选框 | 外层加 `v-rove` |
| 整张卡片能点的列表 | 外层加 `v-rove="'.card'"`（写能点的那个 class） |
| 每格能点的表格 | `v-rove="{ item: 'td.c', start: '.today' }"`，start = 第一次进来停在哪 |
| 表格的「操作」列 | 用 `RowActions.vue`，不用另外写 |
| 单个能点、但不是按钮的（标签、图标） | `v-press`；能改成 `<button>` 更好 |
| 能放大的图片（`el-image` 带 `preview-src-list`） | `v-press` |
| 只有几个单行框的小弹窗 | `data-enter="save"`：回车就保存 |
| 大表单、有多行框的弹窗 | `data-enter="ctrl"`：Ctrl + 回车保存 |
| 完成、移交、合并、出入库、批量改这类弹窗 | `data-enter="cancel"`：先停在「取消」，没有快捷保存 |
| 主按钮不是保存，或保存按钮不在弹窗底部 | 保存按钮加 class `kb-main` |
| 确认框 | `confirmBox`，不直接用 `ElMessageBox.confirm` |
| 按钮点开的小浮层（`el-popover`） | `@after-enter` 时用 `byKeyboard()` 判断，是键盘打开的就把焦点放到第一项（照 `DutyLeftovers.vue`） |
| `el-tooltip` 包着按钮 | 加 `:trigger-keys="[]"`，不然它会吃掉回车 |
| 新的导航栏、按钮条 | 把它的 class 加进 `keyboard.js` 的 `GROUPS` |

**例子**

```html
<div v-rove="'.pcard'" class="list">
  <div v-for="p in rows" :key="p.id" class="pcard" @click="open(p)">…</div>
</div>

<el-dialog v-model="editing" data-enter="ctrl" title="…">
  <el-input v-model="form.note" type="textarea" />
  <template #footer>
    <el-button @click="editing = false">取消</el-button>
    <el-button type="primary" @click="save">保存</el-button>
  </template>
</el-dialog>
```

**不用管的**（`keyboard.js` 已经统一做了）：弹窗和抽屉底部按钮的左右键、单选和数字框的方向键不改值、密码框的眼睛图标、按住回车只算一次、输入法选字的回车不算、按钮消失后焦点放回去。

**不要做的**
- 不用 `<div @click>`、没有 `href` 的 `<a @click>` 当按钮。
- 不自己写一套「当前选中第几个」，只用浏览器自己的焦点。
- 不用正数的 `tabindex`，不去掉焦点框（`outline: none`），除非换成更明显的。
- 重要的操作和信息不能只有悬停、双击、右键、拖动才能用到，要另给一个按钮。

## 3. WinCC 监控页面（`frontend/public/wincc-app`）

它是单独的页面，用自己的 `keys.js`（`A.kb`），规则一样。

| 你写的东西 | 要做什么 |
|---|---|
| 一片能点的东西 | 画好后调一次 `A.kb.rove(容器, 选择器)`，方向键按位置走 |
| 会重画的表格 | 每行写 `data-k`（用编号，不用第几行），重画后焦点才找得回来 |
| 流程图、面板里的图形 | 写 `data-id` |
| 弹窗要快捷保存（批量改、导入、确认框不要） | 主按钮的 class 写 `primary kb-save`（回车）或 `primary kb-ctrl`（Ctrl + 回车）；不写就没有 |
| 一排里删掉一个 | `A.kb.after(容器, 删除的函数, 删光后停在哪)` |
| 页面自己的快捷键 | 先看 `e.defaultPrevented`，并排除 `input,select,dialog,.twin` |
| 打开新窗口 | `A.kb.on` 为真（键盘打开的）才把焦点放进去；关掉时还回来 |

读数每 2 秒刷新：只改文字，不要重建元素，不然焦点会丢。

## 4. 检查

**自动检查**（CI 也会跑）：

```bash
npm run check:keyboard
```

它查主系统的 `.vue`：能点但键盘停不到的、有双击、右键、拖起操作的（要另给按钮）、有输入框却没写 `data-enter` 的弹窗、不能用键盘放大的图片、直接用 `ElMessageBox.confirm` 的。确实不用管的，在那个标签前面写明原因：

```html
<!-- kb-ok: 点的是回答里的链接，链接自己能用键盘 -->
```

它看不出好不好用，也不查 WinCC 页面，所以还要**拔掉鼠标走一遍**：

- [ ] 打开页面按 ↓，能进到列表；方向键走得到每一项
- [ ] 回车打开，Esc 关闭后回到刚才那一项
- [ ] 新建、修改、保存、取消都能做完；保存后焦点没丢
- [ ] 删除、完成这类先停在「取消」
- [ ] 在单选、数字框、下拉框上按方向键，值没有变
- [ ] 随时看得出焦点在哪
- [ ] 窄窗口（宽度小于 768）再走一遍，布局不一样
- [ ] 鼠标点一遍，和原来一样

## 5. 现在还只能用鼠标的

新页面不要照着学：

- PDF / CAD 阅读器、网络拓扑图、摄像头拓扑图里面
- WinCC 修改画面时：画管线、拖拐点、框选、点选底图元素、拖小面板
- 表格拖动列宽；图片放大后的平移和旋转
- 一些补充说明只在鼠标悬停时显示（`title`），例如照片的完整时间、设备列表里放不下的备注
