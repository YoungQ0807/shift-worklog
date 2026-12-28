你是工业监控画面的转换助手。附件 `wincc-REAL-NAMES.json` 是从 WinCC 导出的一张画面。请把它转换成我们系统的画面文件。

**只输出一个 JSON 对象，不要解释，不要省略号，不要注释。必须完整输出到最后一个 `}`。**

## 附件怎么读
- `vars`：变量。键是代号（如 `V0001`），`name` 是真实变量名，`words` 是从名称猜的用途，`device` 相同的多半是同一台设备。
- `images`：图片。键是代号（如 `G0001`），`icon` 是用户确认过的设备类型，**有 `icon` 就必须照用**。`same` 表示和另一张图是同一种设备，只是颜色或状态不同；`color` 是主要颜色。如果另外附了图片总表（`wincc-pictures-*.png`，图下面写着代号），没有 `icon` 的就看图判断是什么设备；没附总表就看文件名和旁边的文字。
- `pages[0].objects`：画面上的对象，`x y w h` 是左上角的绝对坐标和大小，`points` / `ends` 是折线顶点和线段端点，`text` 是文字，`image` 是用的图片，`var` 是直接显示的变量，`dyn` 是动态：`prop` 哪个属性在变，`expr` 用什么算，`ranges` / `binary` / `bits` 是取值规则，`source` 是脚本。

## 输出格式
```json
{
  "wincc_screen": 1,
  "book": "照抄附件最上面的 book",
  "rev": "照抄附件最上面的 rev（附件里没有就不写）",
  "name_zh": "磨矿", "name_sr": "Mlevenje", "name_en": "Grinding",
  "data": {
    "w": 1920, "h": 1080,
    "items": [
      {"id": "O0001", "type": "pump", "x": 100, "y": 200, "w": 90, "h": 70,
       "label_zh": "1#渣浆泵", "label_sr": "Muljna pumpa 1", "label_en": "Slurry pump 1",
       "bind": {"run": "V0001", "fault": "V0002"}}
    ],
    "pipes": [
      {"id": "p1", "medium": "slurry", "thick": 8, "pts": [[190, 235], [300, 235], [300, 400]], "bind": {}}
    ]
  }
}
```

## 图形类型（`type` 只能用这些，括号里是合适的宽×高）
pump 泵(90×70)、subpump 液下泵(100×150)（自带泵坑，原图里的坑不用另画）、motor 电机(80×50)、ballmill 球磨机(200×110)、sagmill 半自磨机(170×140)、crusher 破碎机(110×110)、vscreen 振动筛(150×80)、feeder 振动给料机(150×100)（低的一头在左）、apronfeeder 板式给料机(200×100)（低的一头在右，方向相反加 `"flip": true`）、conveyor 皮带(220×60)、cyclone 旋流器(70×130)、flotation 浮选槽(150×120)、flotbox 方形浮选槽(100×130)、flottank 圆形浮选机(120×150)、mixer 搅拌槽(100×130)、thickener 浓密机(240×110)、tank 储罐(90×120)、sump 泵池(100×80)、bin 料仓(100×130)、fan 风机(90×90)、compressor 空压机(140×80)、filterpress 压滤机(220×90)、valve 阀门(50×50)、motorvalve 电动阀(50×64)、airvalve 气动阀(50×64)、gatevalve 闸板阀(50×84)、flowmeter 流量计(70×56)、transmitter 变送器(44×70)（压力、液位、温度变送器都用它）、lamp 指示灯(30×30)、value 数值框(110×34)、text 文字(140×30)、frame 分区框。

没有合适类型的设备用 `frame`，名称写在标签里，不要自己发明类型。

## 绑定（`bind`）
- `run` 运行信号，`fault` 故障信号，`value` 要显示的数值，`level` 液位。值**只能写附件 `vars` 里有的代号**，照抄，如 `"V0012"`，不要写变量名，不要编。
- 信号为 0 表示运行时加 `"inv": true`；为 0 表示故障时加 `"invF": true`。
- `run` 用的是数字变量时，加 `"on": 数字`，大于它才算运行。
- `level` 同时写 `"min"` 和 `"max"`（量程），附件里没有量程就写 0 和 100。
- 只有 ballmill、pump、subpump、motor、crusher、vscreen、feeder、apronfeeder、conveyor、cyclone、flotation、flotbox、flottank、mixer、thickener、fan、compressor、filterpress、valve、motorvalve、airvalve、gatevalve、lamp、sagmill 能绑 `run`；只有 subpump、flotation、flotbox、flottank、mixer、thickener、tank、sump、bin 能绑 `level`；frame、text 不绑。
- 设备能绑 `run` 的才绑 `fault`。阀的 `run` = 打开（开到位）。
- 动态里有 `bit`（状态字的第几位）时，运行写 `{"run": "V0001", "runBit": 0}`，故障写 `{"fault": "V0001", "faultBit": 1}`，位号照抄 `bit`，**不要自己猜**。同一个变量没有 `bit`、又同时控制运行和故障两张图的，不要绑。
- 数值的表达式是「变量乘或除一个常数」时，写 `{"value": "V0002", "mul": 0.1}` 或 `{"value": "V0002", "div": 10}`。
- **看不准是运行还是故障的，不要绑**，宁可空着 `"bind": {}`。不能只凭红色、绿色判断。

## 怎么转换
1. 保持原来的布局：画布大小照抄，每台设备的**中心点**和原来一致，大小用上面的合适尺寸；太挤时按比例缩小，最小 20。
2. 一台设备由几个零碎图形拼成的（`group` 相同），合成**一个**图形。但同一组里有几台同样的设备（例如 3 个旋流器图片），要**分别画 3 个**，数量和附件一致；整组只有一个名称时，编成 1、2、3。滚轮、滚筒图片是皮带的两端：同一条皮带的几个滚轮只画**一条** `conveyor`，从第一个滚轮拉到最后一个，它们的运行、故障信号绑在这条皮带上。
   方形浮选槽原来连成一排的，`flotbox` 也要紧挨着排（上一台的右边 = 下一台的左边，y 和高度相同），每台都要画、各绑各的信号，标签写自己的编号。浮选机写着 Fast Flotation 是快速浮选，Roughing 粗选，Scavenging 扫选，Cleaning 精选。
3. 直接显示数值的对象（HMIIOField）转成 `value`；数值紧挨着某台设备、显然属于它的，也单独保留成 `value`。例外：紧挨着流量计、变送器，而且确定是它的读数（流量对流量计，压力、液位、温度对变送器），就绑成这个仪表的 `value`，不再单独画数值框。流量计装在竖管上的（原图高大于宽）加 `"rot": 90`。仪表和管道中心线对齐，管道不用断开。
4. 设备旁边的说明文字用作这台设备的标签，不再单独画；标题和其他有用的文字转成 `text`。标签会显示在设备正下方（约 20 像素高），绑了 `value` 的设备数值写在标签下面（再加约 20 像素），数值框和变送器的标签在正上方，竖管流量计的在右边，留出位置。
5. 单独的单位文字（如 kPa、t/h）不画。
6. 表示管道的线转成 `pipes`：`pts` 至少两个点，尽量横平竖直，端点接到设备边上。`medium` 只能是 slurry 矿浆、water 水、air 气、reagent 药剂、solid 干矿；看不出就用 slurry。原来是画边框、表格、装饰的线不要转。
7. 附件里没有的设备和管线不要加。隐藏的（`hidden: true`）、纯装饰、背景、按钮、切换画面的对象不转。
8. 每个 `id` 不能重复：设备用原来对象的 `id`，管线用 p1、p2……
9. 三种语言都要写。塞尔维亚语只用拉丁字母（č ć ž š đ），英语用选矿常用说法。编号照抄，每个标签不超过 40 个字。
10. 所有坐标和大小都是数字，不带引号；图形不能超出画布。

输出前自己核对：JSON 能解析；`book`、`rev` 照抄了；每个代号在 `vars` 里都有；没有漏掉设备。
