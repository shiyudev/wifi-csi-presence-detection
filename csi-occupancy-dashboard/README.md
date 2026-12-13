# CSI Occupancy Lab · 有效区域占据检测（v10 UI + 动作）

教室 6B514 的「有效检测区域内有没有人」二分类实验台，并在 v10 增加**有人后的动作细分**
（鼓掌 / 挥手 / 无目标手势 / 其他）与**在场计时 / 历史记录 / CSV 导出**。数据与二分类模型仍是 **v9**
（20 段录制、`occupancy_model_v9.joblib`），二分类模型仍为 **v9**；新增 29 段三类动作录制，浏览器内动作模型 `csi-action-rf-v1` 已接入。

纯静态页面，零外部依赖（无 CDN、无构建、无 npm），双击 `index.html` 即可离线打开。

> **口径提醒（先读这一条）**：v9 把全部 20 段录制都用于训练，没有独立留出集。
> 页面上所有指标都是**训练集拟合内**的诊断数字，不是泛化准确率，也不是盲测结果。
>
> **动作口径**：浏览器动作模型用 29 段鼓掌 / 挥手录制 + 打字对照训练，实时 / 回放输出 **鼓掌 / 挥手 / 无目标手势**，打字并入「无目标手势」；没有 `other` 样本，低置信度显示「动作未知」；模拟流里的动作只用于 UI 演示。
> 动作结果最多晚 4–6 s；group-CV 92.4% 是浏览器模型训练时的三分类指标（含打字类），不是独立盲测结果。

---

## 1. 快速开始

```
outputs/csi-occupancy-dashboard/
├─ index.html          页面骨架（数字全部由 id 锚点注入）
├─ assets/
│  ├─ app.css          样式（深色主题、手写）
│  ├─ singlefold.css   单屏适配层（≥1150×700 时四视图各占一屏，更小窗口回退滚动）
│  ├─ modes.css        模式层：启动页 / 极简监控 / 专业仪表盘（body[data-mode] 显隐）
│  ├─ app.js           逻辑（渲染 + 模拟流 + 动作/在场计时 + 对外 API）
│  ├─ infer.js         浏览器内推理引擎（256 维特征 + 森林遍历 + 窗口切分）
│  ├─ replay.js        真实回放（gzip 流式解析 jsonl → 逐帧喂入 → 出判定）
│  ├─ live.js          实时流（EventSource 接 SSE → 增量切窗 → 浏览器内推理）
│  ├─ model.js         生成物：window.CSI_MODEL（内嵌模型，供 file:// 直开）
│  ├─ model.json       同一份模型（csi-forest/v1，约 149 KB）
│  ├─ data.js          生成物：window.CSI_DATA（v9 数据，约 33 KB）
│  └─ data.json        同一份数据的 JSON 版本，供 ?data= 模式
│  ├─ action_model.js  动作森林内嵌版（window.CSI_ACTION_MODEL，约 329 KB）
│  ├─ action_model.json 同一模型 JSON 版（csi-action-forest/v1）
│  ├─ action_infer.js  动作推理 + 低置信度 unknown + selfTest
├─ data/               真实回放样本（gzip 压缩的原始 jsonl）
│  ├─ index.json       样本清单：文件名、场景、时长、真值
│  └─ *.jsonl.gz       7 段样本（4 段占据 + 3 段动作），合计约 16.4 MB
└─ _work/              构建与校验脚本（不属于交付产物）
   ├─ build_v9.py      v9 一键导出：模型 + 数据 + 样本（推荐入口）
   ├─ export_model.py  v2 旧脚本，保留作参考
   ├─ build_data.py    v2 旧脚本，保留作参考
   ├─ prepare_samples.py  v2 旧脚本，保留作参考
   ├─ live_bridge.py   SSE 桥（sample / udp / file 三种输入源，仅标准库）
   ├─ probe.py / probe_*.js  CDP 探针（headless 取样 + 截图）
   ├─ probe_reconnect.py 断流/重连时序探针
   ├─ train_action_model.py 三类动作模型训练 / 导出 / parity
   ├─ add_action_samples.py 动作回放样本 gzip + index 追加
   ├─ check_ids.py     静态检查 HTML/JS 的 id 一致性
   └─ inspect_dom.py   headless DOM 抓取关键区块
```

两种打开方式：

| 方式 | 命令 | 能力 |
| --- | --- | --- |
| 直接双击 | 打开 `index.html` | 四个视图可用（数据走内嵌 `data.js`，模型走 `model.js`）；**`?data=` 外链与内置回放样本不可用**（`file://` 下 fetch 被拦截），回放面板会提示「样本需通过 http 打开」，但**手动选择本地 `.jsonl.gz` 仍可回放** |
| 本地服务器 | `python -m http.server 5178` 后访问 `http://127.0.0.1:5178/index.html` | 全部可用，包含 `?data=` 外链、多数据集下拉、内置回放样本 |

---

## 2. 启动页与显示模式

进入页面先显示极简的「二选一」启动页，两条路径共用同一份判定状态：

| 模式 | 形态 | 进入方式 | 返回 |
| --- | --- | --- | --- |
| 极简监控（A） | 全屏超大「有人 / 无人」（`clamp(4.5rem,17vw,10rem)`），有人暖橙红、无人深蓝绿；保留在场计时、四色时间线与最近事件，无参数面板和滚动条 | 启动页左卡 / `#simple` / `?mode=simple` | 左上角「返回选择」或 `Esc` |
| 专业仪表盘（B） | 原有四视图完整保留（深色主题、参数面板、波形、日志） | 启动页右卡 / `#pro`、`?mode=pro`，或任一 `#live/#eval/#data/#setup` | 顶栏「切换模式」或 `Esc` |

模式由 `body[data-mode="launch|simple|pro"]` 一个属性切换，显隐全部交给 `assets/modes.css`，
不增删 DOM。极简模式的文字绑定仪表盘同一个 `state.occupied`，判定提交后两边同步；
极简模式下跳过画布与面板的 DOM 写入，回到仪表盘时再整体重绘一次。

### 2.1 四个视图

顶部导航按钮切换，同时写入 hash，可直接分享：

| Hash | 视图 | 内容 |
| --- | --- | --- |
| `#live` | 实时检测 | 占据判定大卡、包率/振幅/运动能量、动作识别、在场记录、四色状态时间线、事件日志、64 子载波热力图、单子载波时序、判定流 |
| `#eval` | 模型评估 | 准确率/平衡准确率/基线/样本规模四卡、混淆矩阵、阈值灵敏度曲线、逐窗口分数分布、分文件准确率 |
| `#data` | 数据与标签 | 汇总指标、20 个文件的标签/用途/帧数/时长/可用窗口/拟合内准确率/备注、标签口径、实验条件与局限 |
| `#setup` | 实验设置 | 判定参数表单、采集与模型只读信息、换模型/换数据集说明 |

侧栏常驻「判定阈值」「演示场景」「采集状态」；「演示场景」只影响实时页的模拟流。

**单屏布局**：窗口 ≥1150×700 时，四个视图各自压进一屏，整页不出现滚动条，画布随容器高度自适应重绘；更小的窗口自动回退为原来的可滚动布局，内容不被裁切。这套规则单独放在 `assets/singlefold.css`，不改动 `app.css`，删掉那行 `<link>` 即可完全还原。

侧栏「数据源」三选一，决定分数从哪来：

| 选项 | 数据来源 | 分数由谁算 | 用途 |
| --- | --- | --- | --- |
| 实时监控 | SSE 流（`http://127.0.0.1:9010/events`） | 浏览器内 RandomForest 实算 | 接设备 / 接第三方推送，见第 6 章 |
| 真实回放 | `data/*.jsonl.gz` 解码后逐帧 | 浏览器内 RandomForest 实算 | 复核模型、观察判决节奏 |
| 模拟流 | 合成信号 | 合成，仅做交互演示 | 看界面、验证交互，**数字不可引用** |

### 2.2 v10 动作与在场计时

- **动作只在“有人”后细分**：`clap` 鼓掌 / `wave` 挥手 / `no_gesture` 无目标手势（打字并入）/ `other` 其他；
  走动、静止、门外经过都归 `other`。时间线为双行：上排有人/无人，下排动作细条，四色不混淆。
- **动作确认**：连续 2 个窗口（约 4 s）一致才切换；概率低于 0.55 或第一名与第二名差小于 0.15
  时显示“动作未知”，不猜类别。因此动作结果最多可能晚 4–6 s。
- **未接入 / 低置信度时**：动作模型未加载时显示“动作未接入”；已加载但概率低时显示“动作未知”；
  时间线上的有人片段保持“有人/未细分”，占据判定不受影响。
- **模拟流动作**：`clap → 鼓掌`、`wave → 挥手`、`type → 无目标手势`、`other → 其他`；`vacant/door` 走“无人”判定；
  动作只用于演示 UI，UI 与 CSV 会标注“演示”，不是模型输出。
- **在场计时**：从“有人”提交时刻开始，到“无人”提交时刻结束；断开连接 / 切换数据源 / 关闭页面
  也会结束会话并记录原因，**不会把断线记成“无人”**。
- **历史与导出**：本机 `localStorage` key `csi.presence.v1`，最多 100 条；CSV 列包含
  `session_id, start, end, duration_s, dominant_action, action_breakdown, end_reason, source, model_version`。
  进行中的会话也会导出，`end_reason` 为“进行中”。


动作模型状态（2026-11-30）：`csi-action-rf-v1`，300 棵树、`max_depth=7`、`min_samples_leaf=3`，29 文件 / 343 个窗口；5-fold `GroupKFold` OOF 准确率 92.42%，混淆矩阵 `[[111,6,2],[3,99,10],[3,2,107]]`。演示样本来自训练录制，指标以 group-CV 为准。
---

## 3. 数据口径（v9，重要）

- **任务**：`effective_zone_occupancy`，二分类。`1` = 有效检测区域内有人（坐电脑前 / 屋内走动 / 进出场），`0` = 无人（空场 / 仅风扇运转 / 门外走廊经过）。
- **规模**

  | 项 | 数值 |
  | --- | --- |
  | 录制文件 | 20 段（无人 1–5、玩电脑 1–5、走动 1–5、门外走动 1–5） |
  | 原始帧 | 82,980 帧 / 约 830 s / 64 子载波 / 约 100 Hz |
  | 候选窗口（2 s） | 383 |
  | 计入训练 | 345（有人 203 / 无人 142） |
  | 丢弃 | 38（切换边界 37 + 序列缺口 1） |

- **窗口口径**：2.0 s 不重叠，开头丢弃 1.0 s；窗内 180–220 帧、跨度 ≥ 1.9 s、相邻帧间隔 ≤ 0.05 s。
- **丢弃原因**：进门/出门前后 2 秒处于状态切换，没有稳态真值，整段不参与训练与评估；`走动3.jsonl` 另有 1 个窗口因序列缺口（`sequence_gap`）被丢弃。
- **文件标签不是整段单一值**：10 段「无人」与「门外走动」录制里同时包含出门/进门过程（真值 1）和空场/门外经过（真值 0），数据页把它们标为「混合」；只有 10 段玩电脑/走动是整段有人。

- **拟合内指标（阈值 0.50）**

  | 指标 | 数值 |
  | --- | --- |
  | 准确率 | 98.55%（340 / 345 窗口） |
  | 平衡准确率 | 98.77% |
  | 灵敏度（有人召回） | 97.54% |
  | 特异度（无人排除） | 100% |
  | 多数类基线 | 58.84%（全判「有人」） |
  | 混淆矩阵 | `[[142, 0], [5, 198]]`（TN=142, FP=0, FN=5, TP=198） |

- **5 个错误全是漏检，没有误报**：4 个在「坐电脑前」的低动作段（玩电脑2 09–11 s 0.334；玩电脑3 15–17 s 0.470、29–31 s 0.345；玩电脑4 01–03 s 0.271），1 个在门外走动2 的进门段（43–45 s 0.309）。这类「人很安静」的窗口是当前主要失效模式。
- **阈值 0.50 是冻结模型的默认判决线。** 评估页拖到 0.70 之类会改变数字，那是在同一批训练窗口上事后调阈值，属于乐观估计，不能当作改进。界面上的「阈值灵敏度」就是用来暴露这件事的。
- **占据分数不是校准概率**，只是森林投票的预测正类概率；生产用法建议再叠加 1–2 秒驻留与冷却来压制单窗口抖动。
- 局限（数据页「实验条件与局限」直接读 `data.js` 的 `limits`）：单设备、单房间、单采集日；「无人」只有 5 段；有效区边界由人工画线近似，坐标未测；**无独立留出集**。

模型：RandomForest，200 棵树、`max_depth=5`、`min_samples_leaf=3`、`class_weight=balanced`、`random_state=42`，
特征 4×64 = 256 维（`relative_amplitude_v1`），窗口 2.0 s、修剪 1.0 s，合计 4190 个节点。
训练环境 Python 3.12.14 / scikit-learn 1.8.0 / numpy 2.3.5，模型冻结于 2026-11-03 11:18 UTC。

---

## 4. 换模型 / 换数据集

**不需要改页面代码**，重新生成 `assets/` 与 `data/` 即可。

### 4.1 v9 一键重建

在 `outputs/csi-occupancy-dashboard` 目录下（需要 numpy + joblib，Python 3.12）：

```bash
python _work/build_v9.py
```

脚本按工作区固定布局读取：

| 输入 | 用途 |
| --- | --- |
| `CSI_Training_v9_Train15/results/occupancy_model_v9.joblib` | 取 `models['dynamic']` 导出森林 |
| `CSI_Training_v9_Train15/results/training_verification.npz` | 345 个窗口的特征与 v6_rf 分数（数据页唯一数据源，不重跑推理） |
| `CSI_Training_v9_Train15/results/window_audit.csv` | 383 行窗口审计（活动、质量、丢弃原因） |
| `CSI_Training_v9_Train15/results/recording_audit.csv` | 每文件帧数、时长、采样率、sha256 |
| `CSI_Training_v9_Train15/results/training_report.json` | 版本、活动分布、模型哈希 |
| `CSI_Training_v9_Train15/labels_train.json` | 每文件的标签区间 |
| `uploads/ses_e310c4fd1ffeyseKAlL3RIHVRB/*.jsonl` | 4 段占据回放样本的原始帧 |
| `uploads/ses_e1be592c5ffeFE56Z5MDRrVEh2/*.jsonl` | 29 段动作训练/回放录制的原始帧 |

产物：`assets/model.json/.js`、`assets/data.js/.json`、`data/index.json`、`data/*.jsonl.gz`。
脚本会在写数据前先做一次模型自检：用导出的 JSON 重算 345 个窗口的分数，与 npz 里训练时落盘的分数比对，偏差超过 `1e-9` 直接中止。

### 4.2 不覆盖 data.js，改用外链 JSON

`build_v9.py` 同时写出 `assets/data.json`，可以直接这样打开（**必须走 http**）：

```
index.html?data=assets/data.json
```

如果要保留多份数据集，把 `data.json` 复制成别的名字再指过去即可。

### 4.3 多数据集下拉

在加载 `data.js` 之前声明候选列表，顶栏右侧就会出现下拉框（少于 2 项时自动隐藏）：

```html
<script>
  window.CSI_DATASETS = [
    { label: '6B514 · v9 训练集', src: 'assets/data.js' },
    { label: '6B514 · 新批次', src: 'assets/data_next.json' }
  ];
</script>
```

切换时跳转到 `?data=<src>`；`src` 为空表示用内嵌数据。

> `_work/build_data.py` 与 `_work/export_model.py` 是 v2 时期的脚本（读 `report.json` /
> `test_predictions.csv` / `audit.csv`、以及 `labels.json` 的 test 拆分），v9 请用 `build_v9.py`。

---

## 5. 真实回放与浏览器内推理

### 5.1 回放链路

1. `data/*.jsonl.gz` 是原始采集帧（`i`/`q` 实数对），`replay.js` 用 `DecompressionStream('gzip')` 流式解压，逐行 `JSON.parse`，不把整段读进内存。
2. 每帧振幅按 `sqrt(i² + q²)` **现算**（不读 jsonl 里的 `amplitude` 字段，与训练脚本同一算法）。
3. 全段帧交给 `infer.js` 切成 2.0 s 窗口，逐窗口抽 256 维特征、遍历 200 棵树的 JSON 结构。
4. 回放按 40 ms/帧把帧推给界面；**推理用完整 100 Hz 数据**，热力图为了可读性按 2:1 抽帧显示。
5. 窗口收满即调用 `pushPrediction`，大屏、判定流、状态时间线、事件日志全部走真实分数（不做平滑）。

内置样本（`data/index.json`）：

| # | 样本 | 时长 | 场景 | 整段真值 |
| --- | --- | --- | --- | --- |
| 0 | 玩电脑3 | 37.8 s | 坐电脑前 | 有人 |
| 1 | 走动2 | 23.8 s | 屋内走动 | 有人 |
| 2 | 门外走动2 | 46.6 s | 门外走廊经过（含进出场） | 混合（`label: null`） |
| 3 | 无人3 | 61.9 s | 出门 → 空场 → 进门 | 混合（`label: null`） |
| 4 | 鼓掌6 | 28.4 s | 鼓掌 | 有人 / `clap` |
| 5 | 挥手横（1） | 28.9 s | 横向挥手 | 有人 / `wave` |
| 6 | 打字9 | 28.2 s | 打字（无目标手势对照）| 有人 / `no_gesture` |

URL 参数：

```
index.html?src=replay&play=1&sample=0
```

| 参数 | 说明 |
| --- | --- |
| `src=replay` | 直接进入回放模式 |
| `sample=N` | 选第 N 个内置样本（0–6，见上表） |
| `play=1` | 加载完立刻播放，不用手点 |

也可以点「选择本地 .jsonl / .jsonl.gz」把任意原始文件喂进来，不依赖内置样本。

### 5.2 模型是怎么进浏览器的

`joblib`/pickle 浏览器执行不了，所以 `_work/build_v9.py` 把 `models['dynamic']` 导成纯 JSON：

- 每棵树存 `left`/`right`/`f`/`t`/`p`（左右子索引、分裂特征、阈值、叶子正类概率），`infer.js` 用循环遍历。
- 导出物 `meta.format = "csi-forest/v1"`、`n_features = 256`；`infer.js` 会校验格式与维度，不匹配直接报错。
- `model.json` 与 `model.js` 内容一致，后者是 `window.CSI_MODEL = {...}`，为的是双击 `file://` 也能跑。
- 本次导出：200 棵树、4190 节点、深度 ≤ 5、149 KB。

### 5.3 对拍状态

- **导出层已验证**：用导出的 JSON 在 Python 里重算 345 个窗口，与 `training_verification.npz`
  里训练时落盘的 `v6_rf_score` 比对，**最大偏差 1.11e-16**，判定翻转 0 —— 树结构与阈值无损。
- **移植层已做源码级核对**（不依赖浏览器）：`infer.js` 与 `CSI_Training_v9_Train15` 的常量逐项一致。

  | 项 | 训练侧（`data_v6.check_span` / `csi_io.features`） | 浏览器侧（`infer.js`） |
  | --- | --- | --- |
  | 窗口 / 步长 / 起止 | 2.0 s，从 1.0 s 起，末尾留 1.0 s | `WINDOW=2.0`、`TRIM=1.0`，同一网格 |
  | 帧数 | 90–110 帧/秒 → 180–220 | `MIN_FRAMES=180`、`MAX_FRAMES=220` |
  | 跨度 | ≥ 1.9 s | `MIN_SPAN=1.9` |
  | 最大帧间隔 | ≤ 0.05 s | `MAX_GAP=0.05` |
  | 特征 | `relative→delta→[std, mean(\|delta\|), ptp, std(delta)]`，ddof=0 | 同式同序，ddof=0 |

  唯一差异：训练侧另有 `sequence_gap`（帧序号连续性）与振幅有限性检查，浏览器没有序号字段，
  因此 `走动3` 中那个被训练拒绝的窗口在回放里仍会算出分数。这不影响已导出的 345 个窗口。
- **未做的**：没有在浏览器里用 v9 数据重跑 `_work/verify_parity.html`（相当于再验一遍 JS 运行时的浮点细节）。
  上面这层已经覆盖了「参数搬错」类风险；若报告里要写「端到端逐窗一致」，再补跑该页即可。
- 真实数据里 **0–3、32、61–63 是空载波**（直流与保护带，幅度恒为 0），子载波下拉框会把它们标成「空载」并禁用，默认自动切到方差最大的活载波。

### 5.4 其它接入方式

```js
window.CSIOcc.pushPrediction(0.87);    // 旧形态：只推二分类分数
window.CSIOcc.pushPrediction({         // 新形态：分数 + 动作
  score: 0.87,
  action: 'type',
  probs: { clap: 0.03, wave: 0.05, type: 0.88, other: 0.04 },
  confidence: 0.88,
  model: 'csi-action-rf-v1'
});
window.CSIOcc.pushFrame(amplitude64);  // 推单帧振幅
window.CSIOcc.pushFrames([a1, a2]);    // 批量推帧，只重绘一次
window.CSIOcc.setSource('replay');     // 切数据源（会结束当前在场会话并清空缓冲）
window.CSIOcc.setActionReady(true);    // 动作模型已加载/未加载
window.CSIOcc.endPresence('disconnect'); // 断线时结束在场会话，不记作无人
window.CSIOcc.setTruth(true);          // 设定真值，用于误报/漏报统计
window.CSIOcc.setThreshold(0.55);      // 0.05–0.95，同步侧栏滑块
window.CSIOcc.getState();              // 二分类 + action / presence / sessionCount
```

`getState()` 里与 v10 相关的字段：

```js
{
  action: 'type',            // clap | wave | type | other | unknown | null
  actionStatus: 'model',     // model | demo | unavailable
  actionModelReady: true,
  actionProbs: { clap: 0.03, wave: 0.05, type: 0.88, other: 0.04 },
  actionConfidence: 0.88,
  presence: { id: 'p-...', startAt: 1730000000000, durationMs: 192000,
              action: 'type', source: 'live' }, // 无会话时为 null
  sessionCount: 3
}
```

事件流约定：一次 `pushPrediction` 对应一个窗口（2.0 s），不要在动画帧里连续调用，否则时间线与事件日志会被灌爆。动作标签有 `probs` 时按阈值判定；只有标签、没有概率时才直接采用标签。

---

## 6. 实时监控（SSE 推流）

回放是把文件从头播一遍，实时连接是「有数据就进来」。二者共用同一个推理引擎 `infer.js`，区别只在帧从哪来、窗口什么时候切。

### 6.1 为什么需要一个桥

浏览器不能直接收 UDP，也不能监听端口——它只能是客户端。所以中间必须有一个能监听的进程：

```
  设备 / 采集脚本                 桥 (Python)                   浏览器
 ┌────────────────┐          ┌───────────────────┐        ┌───────────────┐
 │ jsonl 文件      │──读文件──▶│                   │        │               │
 │ 或 UDP 报文     │──UDP:9011▶│  live_bridge.py   │──SSE──▶│  live.js      │
 └────────────────┘          │  :9010            │ :9010  │  + infer.js   │
                             └───────────────────┘        └───────────────┘
                                                             增量切窗 → 推理 → 大屏
```

桥只做三件事：收帧、攒批、广播。**不做任何计算**——特征和推理都在浏览器里，与回放走完全同一条代码路径。

### 6.2 起服务

```bash
# 终端 1：静态页面
cd outputs/csi-occupancy-dashboard
python -m http.server 5178 --bind 127.0.0.1

# 终端 2：桥，用内置样本模拟 100 Hz 推流
python _work/live_bridge.py --source sample --sample 0 --loop
```

然后打开 `http://127.0.0.1:5178/index.html?src=live`。`?src=live` 会直接切到实时数据源并自动连接；也可以点侧栏「实时连接」→「连接」。

桥的参数：

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `--source` | `sample` | `sample` / `file` / `udp` |
| `--sample` | `0` | `sample` 模式下的样本序号（对应 `data/index.json`，本页 0–6） |
| `--file` | — | `file` 模式下的 jsonl / jsonl.gz 路径 |
| `--udp-port` | `9011` | `udp` 模式监听端口 |
| `--http-port` | `9010` | SSE 与 `/status` 端口 |
| `--loop` | 关 | 播完从头再来（`sample` / `file` 有效） |
| `--speed` | `1.0` | 时间倍率，`2.0` 为两倍速 |

输入源的区别要说清，容易用错：

| 场景 | 命令 | 节奏 |
| --- | --- | --- |
| 内置样本 | `--source sample --sample 0 --loop` | 按样本原始时间戳匀速，支持 `--speed` |
| 任意 jsonl 当流播 | `--source sample --file xxx.jsonl.gz --speed 1.0` | 同上（`sample` 也接受 `--file`，gzip 可以） |
| 采集端只写盘 | `--source file --file xxx.jsonl` | **tail 模式**，跟着文件增长读；不支持 `.gz` 与 `--speed` |
| 真实设备 | `--source udp` | 收 UDP 报文，见 §6.4 |

### 6.3 SSE 协议

为什么用 SSE 不用 WebSocket：标准库 `http.server` 就能实现，零依赖；浏览器原生自动重连；这里只需要单向推。

`GET /events`，响应头 `text/event-stream`、`chunked`、`Access-Control-Allow-Origin: *`：

```
: connected

event: hello
data: {"type":"hello","source":"sample:玩电脑3.jsonl.gz","rate":100}

event: frames
data: {"type":"frames","ts":1.28,"amp":[[...64...],[...64...],...]}
```

- `hello`：连上时发一次，带数据源名和标称帧率。
- `frames`：约每 100 ms 一批，`amp` 是 N×64 的振幅矩阵（保留 3 位小数）。
- 每 15 s 一个注释行心跳（`: ping`），防止中间代理掐断空闲连接。
- 服务端给每个订阅者一个 64 深度队列，慢客户端丢旧批次，而不是拖慢别人。

`GET /status` 返回桥自身状态，用来判断「页面没反应」是桥的问题还是页面的问题：

```json
{"source":"sample:玩电脑3.jsonl.gz","frames":170,"fps":104.6,
 "clients":1,"dropped":0,"lastT":1.699,"uptime":1.8}
```

`clients=0` 说明没有页面连上；`dropped>0` 说明消费端跟不上；`fps` 应接近 100。

### 6.4 接真实设备

`--source udp` 监听 `:9011`，每条报文一个 JSON 帧，支持两种写法：

```json
{"amp": [ ...64 个数... ]}
{"i": [...64...], "q": [...64...]}
```

第二种会在服务端算 `hypot(i,q)`，与设备原始输出一致。如果设备是二进制或自定义包头，改 `live_bridge.py` 里的 `amp_from_frame()` 一处即可，其余不用动。

设备侧只要满足两点：能以约 100 Hz 发出 64 维振幅；时间戳单调（桥按到达时间对齐，不依赖设备时钟）。

### 6.5 延迟预算

这是硬约束，不是可优化项：

| 环节 | 耗时 |
| --- | --- |
| 攒满一个窗口 | 2.0 s |
| 窗口尾部驻留（等 `trim_s`） | 1.0 s |
| 切窗 + 特征 + 森林遍历 | < 20 ms |
| **端到端** | **≈ 3 s** |

所以判定**每 2 秒更新一次**，反映的是 3 秒前的状态。适合「教室里有没有人」这类缓慢变化，**不适合**安防级即时告警，也不适合追踪走动轨迹。

### 6.6 与离线回放的差异

只有一处：回放会校验「窗口末尾还要留 1 s」（`trim_s`），实时不强制，只要窗口内部凑满 180–220 帧、跨度 ≥ 1.9 s、最大帧间隔 ≤ 0.05 s 就出分。

原因：实时流是持续的，没有「文件结束」这个概念，等到末尾再判会让延迟再涨 1 s。窗口内部的帧集合与离线完全相同。

其它行为一致：丢弃原因（`low` 帧数不足 / `span` 跨度不够 / `gap` 中间断档）、特征提取、森林遍历、阈值判定，都是同一份代码。

### 6.7 跨机器 / 跨网络

默认只绑 `127.0.0.1`，只能本机访问。要让同一局域网的设备连：

1. 桥默认已经绑 `0.0.0.0`（SSE 9010 和 UDP 9011 都可被局域网访问），不用改；照 §6.2 起的静态服务器是 `--bind 127.0.0.1`，要让**别的机器打开页面**才需要把它改成 `0.0.0.0`。
2. 页面里的地址从 `127.0.0.1:9010` 改成桥所在机器的局域网 IP，如 `http://192.168.1.20:9010/events`。
3. 防火墙放行 9010（SSE）和 9011（UDP）。

跨公网（设备在教室、看板在宿舍）需要把桥放到有公网 IP 的机器上，两端都主动往外连。此时**必须加鉴权**——桥目前没有 token 校验，直接暴露在公网等于谁都能读数据。另外注意混合内容限制：如果页面是 `https://`，浏览器会拒绝连接 `http://` 的 SSE，要么给桥配 TLS，要么页面也走 http。

---

## 7. 自检

### 7.1 本次已执行（v10）

```bash
# HTML 里定义、JS 里引用的 id 是否都对得上
python _work/check_ids.py
# → OK：JS 引用的 id 全部存在于 HTML（HTML 153 个 / JS 106 个）
# → JS 语法：esprima 解析通过

# 数据与模型能否被解析成 JSON，字段是否齐全
# → data.js：20 文件 / 345 窗口 / acc 0.9855 / {tn142, fp0, fn5, tp198}
# → model.js：csi-forest/v1 / 200 棵树 / 256 维 / csi-rf-v9
# → data/index.json：7 段，指向 玩电脑3 / 走动2 / 门外走动2 / 无人3 / 鼓掌6 / 挥手横（1） / 打字9
```

浏览器 CDP 回归（Chrome DevTools Protocol，近似真实点击）已确认：

- 模拟流 `clap → 鼓掌`、`wave → 挥手`、`type → 无目标手势`、`other → 其他`；时间线上排显示“有人”、下排出现对应动作细条与“有人开始”标记。
- 点击 `vacant` 后 1 s 驻留确认，会话结束并写入历史；列表显示时长与主要动作。
- 切换数据源时，进行中的会话以“数据源切换”结束，不会新增“无人”事件。
- 浏览器 360 / 760 视口检查：`documentElement.scrollWidth` 不超过视口，顶部 meta 自动换行。
- `pushPrediction({score, action, probs, confidence})`：连续 2 次确认动作；低置信度落到“动作未知”。
- CSV 导出包含进行中会话，`end_reason=进行中`，`source=演示流`。
- 刷新后从 `localStorage` 恢复历史记录。

**已执行**：动作模型 Python / 浏览器 `selfTest` 对拍通过（3 个窗口，`maxProbDiff=0`、`labelMismatches=0`）；回放与实时 SSE 均确认 `clap / wave / type` 标签及双行时间线；360 / 760 视口无横向溢出。**未执行**：动作盲测 / 端到端泛化准确率。

### 7.2 探针脚本（需要时再跑）

```bash
# headless 抓关键区块，确认数字真的被渲染进去（Windows + Edge）
msedge --headless=new --virtual-time-budget=6000 --dump-dom ^
       "http://127.0.0.1:5178/index.html#eval" > dom.html
python _work/inspect_dom.py dom.html
```

回放页不能用 `--virtual-time-budget`（虚拟时间会卡在 gzip 流式解压上），改用 CDP 探针：

```bash
# 参数：<url> <等待秒数> <JS 表达式或 @表达式文件> [截图路径]
python _work/probe.py "http://127.0.0.1:5178/index.html?src=replay&play=1&sample=0" 15 ^
       "@_work/probe_logs.js" ..\..\.deepworks\tmp\shot.png
```

实时链路探针：

```bash
python _work/probe.py "http://127.0.0.1:5178/index.html?src=live" 14 "@_work/probe_live.js"

python _work/probe_reconnect.py "http://127.0.0.1:5178/index.html?src=live" ^
       ..\..\.deepworks\tmp\reconnect.json 26
```

`probe_reconnect.py` 只负责采样，桥的启停要在外部按时间点操作（例如 t=9 杀进程、t=17 重启），产出是一份带 `at` 字段的 JSON 数组。

---

## 8. 边界

- 页面只呈现「已经算好的结果」，不做训练、不做交叉验证、不做阈值自动选择。
- **动作模型不是四分类**：`other` 没有正样本，`走动2` 作为 `other` 训练后 recall 为 0，最终只训练 `clap / wave / type` 三类；`other` 在 UI 中保留但概率为 0，低置信度窗口转 `unknown`。
  模拟流的动作只用于 UI 演示，不是模型输出。接入后动作结果最多晚 4–6 s。
- **没有独立留出集**。98.55% 是这 345 个训练窗口上的拟合结果，不能写进报告当作泛化性能；要泛化结论，需要另采一批新录制、冻结模型后一次性盲测。
- 5 个错误全是漏检，集中在低动作的「坐电脑前」窗口；换房间、换坐姿、换设备都可能改变这个分布。
- 实时判定有 **约 3 秒延迟**（2.0 s 窗口 + 1.0 s 驻留），且每 2 s 才更新一次；不要用它做即时告警或追踪轨迹。
- 实时分数会随窗口内实际帧数波动（原始时间戳有 0.5–20 ms 抖动，窗口 195–205 帧），同一动作的相邻窗口分数可能差 0.01–0.02，属正常。
- 桥目前**没有鉴权**，只适合本机或可信局域网；暴露到公网前必须加 token 或反向代理鉴权。
- 实时页的**模拟流**（动画、热力图、包率）是合成信号，**不要当作测量值引用**；要看真实数字请切到「真实回放」或「实时监控」，那里的分数由浏览器内模型对原始 CSI 实算得出。
- 原始帧在 `uploads/ses_e310c4fd1ffeyseKAlL3RIHVRB/`（20 个 jsonl，约 236 MB）与 `uploads/ses_e1be592c5ffeFE56Z5MDRrVEh2/`（29 个动作 jsonl）里；`data/` 只放 7 段压缩样本供回放，全量重放请参考 `_work/add_action_samples.py` 与 `build_v9.py` 的 `PICKS` 列表自行增删。
- 旧版七分类界面在 `outputs/csi-dashboard/`，与本目录互不影响。
