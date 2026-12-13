/* =========================================================
   CSI Occupancy Lab — 二分类实验台
   ---------------------------------------------------------
   两条数据线：
   1) 评估线：使用 results/ 下的 345 个训练窗口（v9 无独立留出集），
      交互式重算混淆矩阵与指标；
   2) 实时线：前端模拟 CSI 流，仅用于验证交互与展示形态。
   两条线在界面上明确区分，避免把模拟结果当模型效果。
   ========================================================= */
(function () {
  'use strict';

  // 数据集在 initData() 中装载：默认取内嵌 data.js，也可用 ?data=xxx.json 覆盖
  let DATA = null;
  let WINDOWS = [];      // 评估窗口 [{f, s, e, y, sc}]（v9 为训练窗口）
  let META = null;       // 数据集 / 模型 / 指标元信息
  let CURVE = [];        // 阈值曲线缓存
  let proTitle = 'CSI 占据检测 · v10 动作与在场计时实验台';

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const nowMs = () => performance.now();
  const wallNow = () => Date.now();
  const pct = (v, d = 1) => (v * 100).toFixed(d) + '%';
  const pad2 = (n) => String(n).padStart(2, '0');

  // v10：门控通过后细分动作；没有动作模型时保持 null，绝不伪造分类结果
  const ACTION_IDS = ['clap', 'wave', 'no_gesture', 'other'];
  const ACTION_META = {
    clap: { cn: '鼓掌', en: 'CLAPPING' },
    wave: { cn: '挥手', en: 'WAVING' },
    no_gesture: { cn: '无目标手势', en: 'NO GESTURE' },
    other: { cn: '其他', en: 'OTHER' },
    unknown: { cn: '动作未知', en: 'UNKNOWN' },
    unavailable: { cn: '动作未接入', en: 'N/A' }
  };
  const ACTION_CONFIRM = 2;     // 连续 2 个窗口一致才切换，约 4 s
  const SESSION_KEY = 'csi.presence.v1';
  const SESSION_MAX = 100;
  const END_REASON_CN = {
    vacant: '无人', disconnect: '连接断开', source: '数据源切换',
    unload: '页面关闭', reset: '重置', active: '进行中'
  };

  // report.json 里的英文局限 → 中文（前缀命中则替换，未命中保留原文）
  const LIMIT_ZH = [
    ['Labels assigned from user-confirmed filenames',
      '标签来自用户确认的文件名与场景上下文，状态切换时刻未经同步视频核验。'],
    ['Only one device, room and collection day',
      '只有一台设备、一个房间、一个采集日；空场录制仅 2 段。'],
    ['Target is occupancy within the designated effective zone',
      '目标是「有效检测区域」内是否有人，不是整间教室。门外走廊经过不算占据；尚无经过验证的长时静止/睡眠人员样本。'],
    ['This batch was previously inspected',
      '该批次此前已被查看与评估，留出集结果属于开发证据，不是新的盲测；有效区边界坐标仍未测定。'],
    ['Occupancy score is not a calibrated probability',
      '占据分数不是校准概率。架构与超参数沿用上一版，未在该评估集上调参。']
  ];

  /* =========================================================
     一、状态
     ========================================================= */
  const DEFAULT = {
    threshold: 0.5,
    minDwell: 1.0,
    smoothAlpha: 0.35,
    autoInterval: 12
  };

  const state = {
    // 界面模式：launch = 启动页；simple = 极简监控；pro = 专业仪表盘
    mode: 'launch',
    // 运行参数
    threshold: DEFAULT.threshold,
    minDwell: DEFAULT.minDwell,
    smoothAlpha: DEFAULT.smoothAlpha,
    autoInterval: DEFAULT.autoInterval,
    auto: true,
    scene: 'vacant',
    source: 'demo',       // 'demo' = 前端模拟流；'replay' = 采集原始帧 + 浏览器内模型推理
    deadSc: [],           // 空载波（直流/保护带）：真实采集中幅度恒为 0
    scUser: false,        // 用户是否手动选过子载波
    scSig: '',            // 空载波集合签名，用于避免重复重建下拉框

    // 分数与判定
    rawScore: 0.14,
    score: 0.14,
    truth: false,
    occupied: false,
    candidate: false,
    candidateSince: nowMs(),
    lastSwitch: nowMs(),
    runStart: nowMs(),
    switches: 0,
    miss: 0,
    fp: 0,

    // 数据缓冲
    frames: [],
    history: [],
    timeline: [],
    lastSecond: -1,
    lastScoreAt: 0,
    lastEventKey: '',
    lastEventAt: 0,
    events: [],
    subcarrier: 32,
    external: false,
    externalScore: 0,
    externalAt: 0,
    liveScored: false,    // 实时源是否已经产出过至少一个窗口分数

    // v10：动作细分 / 在场计时
    action: null,              // null | clap | wave | type | other | unknown
    actionStatus: 'unavailable', // unavailable | unknown | model | demo
    actionSince: 0,
    actionProbs: null,
    actionConfidence: null,
    actionCandidate: null,
    actionCandidateCount: 0,
    actionModelReady: false,
    session: null,             // 当前在场会话（未结束时）
    sessions: [],              // 已结束会话，最多 SESSION_MAX 条

    // 评估
    evalThreshold: 0.5
  };

  const MAX_FRAMES = 100;      // 5 s @ 50 ms
  const TICK_MS = 50;

  /* =========================================================
     二、真实评估数据与指标
     ========================================================= */
  // WINDOWS / META 由 normalizeMeta() 与 initData() 赋值，见「十四、数据装载」

  function metricsAt(th) {
    let tp = 0, tn = 0, fp = 0, fn = 0;
    for (let i = 0; i < WINDOWS.length; i++) {
      const w = WINDOWS[i];
      const p = w.sc >= th ? 1 : 0;
      if (w.y === 1 && p === 1) tp++;
      else if (w.y === 0 && p === 0) tn++;
      else if (w.y === 0 && p === 1) fp++;
      else fn++;
    }
    const n = WINDOWS.length;
    const acc = (tp + tn) / n;
    const sens = tp + fn ? tp / (tp + fn) : 0;
    const spec = tn + fp ? tn / (tn + fp) : 0;
    const prec = tp + fp ? tp / (tp + fp) : 0;
    const f1 = prec + sens ? (2 * prec * sens) / (prec + sens) : 0;
    return {
      tp, tn, fp, fn, acc,
      bal: (sens + spec) / 2,
      sens, spec, prec, f1,
      n
    };
  }

  // 阈值曲线缓存（5% → 95%），数据装载后重建
  function buildCurve() {
    CURVE = [];
    for (let v = 5; v <= 95; v++) {
      const th = v / 100;
      CURVE.push({ th, ...metricsAt(th) });
    }
  }

  /* =========================================================
     三、模拟 CSI 流
     ========================================================= */

  // 每个场景对应：真值、振幅形态、分数基线
  const SCENES = {
    vacant: { cn: '无人房间', truth: 0, noise: 0.13, lowHz: 0.0, lowAmp: 0.0, hiHz: 0.0, hiAmp: 0.0, spike: 0, base: 0.15, jitter: 0.045 },
    door: { cn: '门口经过', truth: 0, noise: 0.16, lowHz: 0.55, lowAmp: 0.7, hiHz: 0.0, hiAmp: 0.0, spike: 0, base: 0.33, jitter: 0.09 },
    clap: { cn: '有人 · 鼓掌', truth: 1, noise: 0.17, lowHz: 0.0, lowAmp: 0.0, hiHz: 0.0, hiAmp: 0.0, spike: 1, base: 0.86, jitter: 0.06 },
    wave: { cn: '有人 · 挥手', truth: 1, noise: 0.18, lowHz: 0.22, lowAmp: 0.38, hiHz: 0.0, hiAmp: 0.0, spike: 1, base: 0.83, jitter: 0.07 },
    other: { cn: '有人 · 其他', truth: 1, noise: 0.18, lowHz: 0.47, lowAmp: 1.22, hiHz: 0.0, hiAmp: 0.0, spike: 0, base: 0.87, jitter: 0.04 }
  };

  let SC = 64;                 // 子载波数，随数据集元信息变化
  const BASE_AMP = 22;
  let SC_PROFILE = [];

  function buildProfile() {
    SC_PROFILE = Array.from({ length: SC }, (_, i) =>
      1.7 * Math.sin((i / SC) * Math.PI * 2) + 0.75 * Math.sin((i / SC) * Math.PI * 4.4 + 1.1)
    );
  }

  let clockT = 0;

  function genFrame(scene, t) {
    const p = SCENES[scene] || SCENES.vacant;
    const arr = new Float32Array(SC);
    const phase = Math.random() * Math.PI * 2;
    const isClap = scene === 'clap' && (t % 3.6) < 0.28;
    const isWave = scene === 'wave' && (t % 4.0) < 0.42;

    for (let i = 0; i < SC; i++) {
      let v = BASE_AMP + SC_PROFILE[i] * 0.5;
      v += Math.sin(i * 0.7 + t * 0.08) * 0.16;

      if (p.lowAmp > 0) v += Math.sin(2 * Math.PI * p.lowHz * t + i * 0.13 + phase) * p.lowAmp;
      if (p.hiAmp > 0) {
        v += (Math.random() * 2 - 1) * p.hiAmp;
        v += Math.sin(2 * Math.PI * p.hiHz * t + i * 0.05) * p.hiAmp * 0.6;
      }
      if (isClap) v += (Math.random() * 2 - 1) * 3.2 * Math.exp(-Math.pow((i - 32) / 7, 2));
      if (isWave) v += (Math.random() * 2 - 1) * 2.3 * Math.exp(-Math.pow((i - 32) / 13, 2));
      v += (Math.random() * 2 - 1) * p.noise;
      arr[i] = Math.max(0, v);
    }
    return arr;
  }

  // 从窗口帧里算三个可展示的特征，保证界面数字不是凭空写的
  function windowFeatures(frames) {
    const n = frames.length;
    if (!n) return { std: 0, diff: 0, jump: 0, amp: 0 };
    let stdSum = 0, ampSum = 0;
    for (let i = 0; i < SC; i++) {
      let m = 0;
      for (let k = 0; k < n; k++) m += frames[k][i];
      m /= n;
      let v = 0;
      for (let k = 0; k < n; k++) v += (frames[k][i] - m) ** 2;
      stdSum += Math.sqrt(v / n);
      ampSum += m;
    }
    let diffE = 0, maxJump = 0;
    for (let k = 1; k < n; k++) {
      let s = 0;
      for (let i = 0; i < SC; i++) s += Math.abs(frames[k][i] - frames[k - 1][i]);
      s /= SC;
      diffE += s;
      if (s > maxJump) maxJump = s;
    }
    diffE = n > 1 ? diffE / (n - 1) : 0;
    return { std: stdSum / SC, diff: diffE, jump: maxJump, amp: ampSum / SC };
  }

  // 场景 → 原始分数。加入极低频漂移，避免分数是一条死直线。
  function sceneScore(scene, t) {
    const p = SCENES[scene] || SCENES.vacant;
    const drift = Math.sin(2 * Math.PI * 0.11 * t) * 0.035;
    const gauss = (Math.random() + Math.random() + Math.random() - 1.5) * p.jitter;
    let s = p.base + drift + gauss;
    if (scene === 'vacant' && Math.random() < 0.012) s += 0.16; // 偶发空场噪声
    return clamp(s, 0.02, 0.985);
  }

  /* =========================================================
     四、Canvas 基础
     ========================================================= */
  function fit(cv) {
    const dpr = window.devicePixelRatio || 1;
    const r = cv.getBoundingClientRect();
    const w = r.width, h = r.height;
    if (w < 2 || h < 2) return null;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
      cv.width = Math.round(w * dpr);
      cv.height = Math.round(h * dpr);
    }
    const ctx = cv.getContext('2d');
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    return { ctx, w, h };
  }

  // 强度色阶（与 CSS 中的 ramp-legend 一致）
  const RAMPS = [
    [7, 10, 24], [30, 58, 138], [14, 165, 233],
    [34, 211, 238], [163, 230, 53], [251, 191, 36], [251, 113, 133]
  ];
  const LUT = (() => {
    const out = [];
    const n = 256;
    for (let i = 0; i < n; i++) {
      const t = (i / (n - 1)) * (RAMPS.length - 1);
      const a = Math.min(Math.floor(t), RAMPS.length - 2);
      const f = t - a;
      out.push([
        Math.round(RAMPS[a][0] + (RAMPS[a + 1][0] - RAMPS[a][0]) * f),
        Math.round(RAMPS[a][1] + (RAMPS[a + 1][1] - RAMPS[a][1]) * f),
        Math.round(RAMPS[a][2] + (RAMPS[a + 1][2] - RAMPS[a][2]) * f)
      ]);
    }
    return out;
  })();

  const heatBuf = document.createElement('canvas');
  heatBuf.width = MAX_FRAMES;
  heatBuf.height = SC;
  const heatBufCtx = heatBuf.getContext('2d');
  const heatImg = heatBufCtx.createImageData(MAX_FRAMES, SC);

  /* =========================================================
     五、绘制：热力图 / 子载波 / 判定流
     ========================================================= */
  function drawHeat() {
    const cv = $('#heatCanvas');
    if (!cv) return;
    const box = fit(cv);
    if (!box) return;
    const { ctx, w, h } = box;

    const n = state.frames.length;
    if (!n) return;

    // 全窗口自适应的显示范围
    let lo = Infinity, hi = -Infinity;
    for (let k = 0; k < n; k++) {
      const f = state.frames[k];
      for (let i = 0; i < SC; i++) {
        const v = f[i];
        if (v < lo) lo = v;
        if (v > hi) hi = v;
      }
    }
    if (hi - lo < 0.6) { hi = lo + 0.6; }

    const d = heatImg.data;
    for (let k = 0; k < n; k++) {
      const f = state.frames[k];
      for (let i = 0; i < SC; i++) {
        let t = (f[i] - lo) / (hi - lo);
        t = clamp(t, 0, 1);
        const c = LUT[(t * 255) | 0];
        const idx = (i * MAX_FRAMES + k) * 4;
        d[idx] = c[0];
        d[idx + 1] = c[1];
        d[idx + 2] = c[2];
        d[idx + 3] = 255;
      }
    }
    // 未使用的列填成底色
    for (let k = n; k < MAX_FRAMES; k++) {
      for (let i = 0; i < SC; i++) {
        const idx = (i * MAX_FRAMES + k) * 4;
        d[idx] = 7; d[idx + 1] = 10; d[idx + 2] = 24; d[idx + 3] = 255;
      }
    }
    heatBufCtx.putImageData(heatImg, 0, 0);

    ctx.imageSmoothingEnabled = false;
    const targetW = w * (n / MAX_FRAMES);
    ctx.drawImage(heatBuf, 0, 0, n, SC, w - targetW, 0, targetW, h);

    // 轻微顶/底暗角，压住边缘
    const g = ctx.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, 'rgba(5,7,14,.35)');
    g.addColorStop(.16, 'rgba(5,7,14,0)');
    g.addColorStop(.84, 'rgba(5,7,14,0)');
    g.addColorStop(1, 'rgba(5,7,14,.35)');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, w, h);
  }

  function drawLine() {
    const cv = $('#lineCanvas');
    if (!cv) return;
    const box = fit(cv);
    if (!box) return;
    const { ctx, w, h } = box;

    const n = state.frames.length;
    if (n < 2) return;

    const sc = state.subcarrier;
    const vals = new Array(n);
    let lo = Infinity, hi = -Infinity;
    for (let k = 0; k < n; k++) {
      const v = state.frames[k][sc];
      vals[k] = v;
      if (v < lo) lo = v;
      if (v > hi) hi = v;
    }
    if (hi - lo < 0.4) { hi += 0.2; lo -= 0.2; }
    if (!(hi - lo > 0)) { hi = lo + 1; lo -= 1; }   // 空载波/常量段兜底，避免除零
    const pad = (hi - lo) * 0.14;
    lo -= pad; hi += pad;

    // 网格
    ctx.strokeStyle = 'rgba(126,156,210,.1)';
    ctx.lineWidth = 1;
    for (let i = 1; i < 3; i++) {
      const y = (h / 3) * i;
      ctx.beginPath();
      ctx.moveTo(0, y + .5);
      ctx.lineTo(w, y + .5);
      ctx.stroke();
    }

    const xOf = (k) => (k / (MAX_FRAMES - 1)) * w;
    const yOf = (v) => h - ((v - lo) / (hi - lo)) * h;

    // 面积
    const grad = ctx.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, 'rgba(34,211,238,.22)');
    grad.addColorStop(1, 'rgba(34,211,238,0)');
    ctx.beginPath();
    ctx.moveTo(xOf(0), yOf(vals[0]));
    for (let k = 1; k < n; k++) ctx.lineTo(xOf(k), yOf(vals[k]));
    ctx.lineTo(xOf(n - 1), h);
    ctx.lineTo(xOf(0), h);
    ctx.closePath();
    ctx.fillStyle = grad;
    ctx.fill();

    // 折线
    ctx.beginPath();
    ctx.moveTo(xOf(0), yOf(vals[0]));
    for (let k = 1; k < n; k++) ctx.lineTo(xOf(k), yOf(vals[k]));
    ctx.strokeStyle = '#22d3ee';
    ctx.lineWidth = 1.4;
    ctx.lineJoin = 'round';
    ctx.stroke();

    // 最新值
    const lx = xOf(n - 1), ly = yOf(vals[n - 1]);
    ctx.beginPath();
    ctx.arc(lx, ly, 2.6, 0, Math.PI * 2);
    ctx.fillStyle = '#a5f3fc';
    ctx.fill();
    ctx.beginPath();
    ctx.arc(lx, ly, 6, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(34,211,238,.16)';
    ctx.fill();
  }

  // 真实 CSI 里直流/保护子载波幅度恒为 0（本数据是 0-3、32、61-63），
  // 选中它们时波曲线是一条死线，所以下拉框里标「空载」并禁用，默认挑方差最大的活载波
  function refreshScPicker(force) {
    const sel = $('#scPick');
    if (!sel) return;
    const n = state.frames.length;
    if (n < 20) return;

    const dead = [];
    const live = [];
    for (let i = 0; i < SC; i++) {
      let lo = Infinity, hi = -Infinity;
      for (let k = 0; k < n; k++) {
        const v = state.frames[k][i];
        if (v < lo) lo = v;
        if (v > hi) hi = v;
      }
      (hi - lo > 1e-6 ? live : dead).push(i);
    }
    const sig = dead.join(',');
    if (!force && sig === state.scSig) return;
    state.scSig = sig;
    state.deadSc = dead;

    // 方差最大的活载波作为默认观测对象
    let best = live.length ? live[0] : 0;
    let bestVar = -1;
    for (let li = 0; li < live.length; li++) {
      const c = live[li];
      let m = 0;
      for (let k = 0; k < n; k++) m += state.frames[k][c];
      m /= n;
      let s = 0;
      for (let k = 0; k < n; k++) { const d = state.frames[k][c] - m; s += d * d; }
      if (s > bestVar) { bestVar = s; best = c; }
    }
    if (!state.scUser && dead.indexOf(state.subcarrier) >= 0) state.subcarrier = best;

    sel.innerHTML = Array.from({ length: SC }, (_, i) => {
      const isDead = dead.indexOf(i) >= 0;
      return '<option value="' + i + '"' + (i === state.subcarrier ? ' selected' : '') +
        (isDead ? ' disabled' : '') + '>' + i + (isDead ? ' (空载)' : '') + '</option>';
    }).join('');
    if (sel.value !== String(state.subcarrier)) sel.value = String(state.subcarrier);
  }

  function drawDecision() {
    const cv = $('#decisionCanvas');
    if (!cv) return;
    const box = fit(cv);
    if (!box) return;
    const { ctx, w, h } = box;

    const th = state.threshold;
    const yOf = (v) => h - v * h;
    const yTh = yOf(th);

    // 网格 + 刻度
    ctx.font = '12px ui-monospace, Consolas, monospace';
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    for (let v = 0; v <= 1; v += 0.25) {
      const y = yOf(v);
      ctx.strokeStyle = 'rgba(126,156,210,.08)';
      ctx.beginPath();
      ctx.moveTo(0, y + .5);
      ctx.lineTo(w, y + .5);
      ctx.stroke();
      ctx.fillStyle = 'rgba(176,194,224,.92)';
      ctx.fillText(v.toFixed(2), w - 2, clamp(y, 6, h - 6));
    }

    const hist = state.history;
    if (!hist.length) return;
    const tEnd = nowMs();
    const SPAN = 30000;
    const xOf = (t) => w - ((tEnd - t) / SPAN) * w;

    // 有人区底色
    ctx.fillStyle = 'rgba(46,230,168,.055)';
    ctx.fillRect(0, 0, w, yTh);

    // 阈值线
    ctx.save();
    ctx.setLineDash([4, 4]);
    ctx.strokeStyle = 'rgba(232,238,251,.78)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(0, yTh + .5);
    ctx.lineTo(w, yTh + .5);
    ctx.stroke();
    ctx.restore();

    // 阈值标签
    ctx.textAlign = 'left';
    ctx.fillStyle = 'rgba(232,238,251,.86)';
    ctx.fillText('阈值 ' + th.toFixed(2), 4, clamp(yTh - 8, 8, h - 8));

    // 面积 + 折线
    ctx.beginPath();
    let started = false;
    for (let i = 0; i < hist.length; i++) {
      const x = xOf(hist[i].t);
      if (x < -2) { started = false; continue; }
      const y = yOf(hist[i].s);
      if (!started) { ctx.moveTo(x, y); started = true; }
      else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = state.occupied ? '#2ee6a8' : '#6f9ad9';
    ctx.lineWidth = 1.6;
    ctx.lineJoin = 'round';
    ctx.stroke();

    // 最新点
    const last = hist[hist.length - 1];
    const lx = xOf(last.t), ly = yOf(last.s);
    ctx.beginPath();
    ctx.arc(lx, ly, 3, 0, Math.PI * 2);
    ctx.fillStyle = state.occupied ? '#2ee6a8' : '#8bb1e6';
    ctx.fill();
    ctx.beginPath();
    ctx.arc(lx, ly, 8, 0, Math.PI * 2);
    ctx.fillStyle = state.occupied ? 'rgba(46,230,168,.14)' : 'rgba(139,177,230,.14)';
    ctx.fill();
  }

  /* =========================================================
     六、实时主循环
     ========================================================= */
  let autoTimer = 0;
  const AUTO_SEQ = ['vacant', 'clap', 'wave', 'other', 'door'];
  let autoIdx = 0;

  function setScene(key, opt) {
    if (!SCENES[key]) return;
    const prev = state.scene;
    state.scene = key;
    state.truth = !!SCENES[key].truth;
    autoTimer = 0;
    $$('#sceneGrid .scene').forEach(b => b.classList.toggle('active', b.dataset.scene === key));
    $('#heroTruth').textContent = '演示真值 · ' + (state.truth ? '有人' : '无人');
    if (prev !== key) {
      addEvent((SCENES[key].truth ? 'occ' : ''), '场景切换为 ' + SCENES[key].cn + '，真值 ' + (state.truth ? '有人' : '无人'));
    }
    if (!opt || !opt.silent) {
      // 用户手动点击时接管自动演示
      if (opt && opt.manual) {
        state.auto = false;
        $('#autoDemo').checked = false;
      }
    }
  }

  // 主词 / 判定徽标：之前只靠 CSS 换色，文字是写死的，会一直停在 VACANT
function renderVerdict(next) {
  const badge = $('#decisionBadge');
  renderHeadlines();
  if (badge){
  badge.textContent = next? '有人' : '无人';
  badge.classList.toggle('on',!!next);
  }
// 极简模式与仪表盘共用同一个 state.occupied，判定一提交就同步
  renderSimple(next);
  renderAction();
  renderPresence();
  }

  // 极简页只认「实时源 + 设备已连上 + 已出一个窗口分数」的判定；
  // 模拟流/回放仍在后台跑，但不能冒充设备结果
  function simpleLinkState() {
    const link = document.body.dataset.link;
    if (state.source !== 'live' || link !== 'live') return 'offline';
    return state.liveScored ? 'live' : 'waiting';
  }

  function simpleLinked() {
    return simpleLinkState() === 'live';
  }

  // 极简模式文字与无障碍播报；颜色由 body[data-occ] 与.is-offline 交给 CSS
function renderSimple(next) {
const hint = $('#simpleHint');
const view = $('#simpleView');
const st = simpleLinkState();
renderHeadlines();
renderSimplePresence();

if (view) {
view.classList.toggle('is-offline', st === 'offline');
view.classList.toggle('is-waiting', st === 'waiting');
}
if (st === 'offline') {
if (hint) hint.textContent = '等待设备接入';
return;
}
if (st === 'waiting') {
if (hint) hint.textContent = '设备已连接，等待首个 2 s 窗口…';
return;
}
if (hint) hint.textContent = next? '有效区域内检测到人员' : '有效区域内无人';
}
  // 设备连接状态变化时，一次性刷新极简页的大字、时间线、日志
  function refreshSimple() {
    renderSimple(state.occupied);
    renderTimeline();
    renderEvents();
  }

  function actionLabel(id) {
    const key = normalizeAction(id) || id;
    return (ACTION_META[key] && ACTION_META[key].cn) || '未细分';
  }

  // 有人时的具体动作（仅 clap/wave/type/other），无人/未知/未接入返回 null
function actionSuffix() {
  if (state.occupied && state.action && ACTION_IDS.indexOf(state.action) >= 0) {
  return ACTION_META[state.action];
  }
  return null;
  }

// 中英文主词：有人时附带动作括号；极简未连接/等待数据单独处理
function renderHeadlines() {
  const act = actionSuffix();
  const occ = state.occupied;
  const heroEn = $('#heroEn'), heroCn = $('#heroCn');
  if (heroEn) heroEn.innerHTML = occ? ('OCCUPIED' + (act? '<i class="act-note"> (' + act.en + ')</i>' : '')) : 'VACANT';
  if (heroCn) heroCn.innerHTML = occ? ('有人' + (act? '<i class="act-note">（' + act.cn + '）</i>' : '')) : '无人';

  const simpleEn = $('#simpleEn'), simpleCn = $('#simpleCn');
  const st = simpleLinkState();
  if (st === 'offline') {
  if (simpleEn) simpleEn.textContent = 'OFFLINE';
  if (simpleCn) simpleCn.textContent = '未连接';
  } else if (st === 'waiting') {
  if (simpleEn) simpleEn.textContent = 'WAITING';
  if (simpleCn) simpleCn.textContent = '等待数据';
  } else {
  if (simpleEn) simpleEn.innerHTML = occ? ('OCCUPIED' + (act? '<i class="act-note"> (' + act.en + ')</i>' : '')) : 'VACANT';
  if (simpleCn) simpleCn.innerHTML = occ? ('有人' + (act? '<i class="act-note">（' + act.cn + '）</i>' : '')) : '无人';
  }
  }
  function normalizeAction(raw) {
    if (raw == null || raw === '') return null;
    const v = String(raw).toLowerCase();
    const alias = {
      clap: 'clap', clapping: 'clap',
      wave: 'wave', waving: 'wave',
      no_gesture: 'no_gesture', type: 'no_gesture', typing: 'no_gesture', keyboard: 'no_gesture',
      other: 'other', walking: 'other', standing: 'other', sitting: 'other',
      unknown: 'unknown'
    };
    return alias[v] || null;
  }

  function normalizeProbs(raw) {
    if (!raw) return null;
    const arr = Array.isArray(raw);
    // 兼容旧的三分类概率顺序（clap / wave / type），type 并入 no_gesture
    const values = arr
      ? { clap: raw[0], wave: raw[1], type: raw[2], other: raw[3], no_gesture: raw[4] }
      : raw;
    const out = {};
    ACTION_IDS.forEach(id => {
      const v = id === 'no_gesture'
        ? Math.max(Number(values.no_gesture) || 0, Number(values.type) || 0)
        : values[id];
      out[id] = clamp(Number(v) || 0, 0, 1);
    });
    const max = Math.max.apply(null, ACTION_IDS.map(id => out[id]));
    if (max > 1.001) ACTION_IDS.forEach(id => { out[id] = out[id] / 100; });
    return out;
  }

  function pickAction(probs, confidence) {
    if (!probs) return null;
    const sorted = ACTION_IDS.map(id => [id, probs[id] || 0]).sort((a, b) => b[1] - a[1]);
    const top = sorted[0], second = sorted[1] || ['', 0];
    const conf = confidence == null ? top[1] : Number(confidence);
    if (!(conf >= 0.55) || (top[1] - second[1] < 0.15)) return 'unknown';
    return top[0];
  }

  function actionDisplay() {
    if (!state.occupied) {
      return { text: '无人', hint: '等待有人', state: 'idle', act: '' };
    }
    if (state.action && ACTION_META[state.action]) {
      return {
        text: actionLabel(state.action),
        hint: state.actionStatus === 'demo' ? '演示动作' : '模型输出',
        state: state.actionStatus === 'demo' ? 'demo' : 'model',
        act: state.action
      };
    }
    if (state.action === 'unknown') {
      return { text: '动作未知', hint: '低置信度', state: 'unknown', act: '' };
    }
    if (state.actionModelReady) {
      return { text: '等待动作', hint: '模型已加载', state: 'unknown', act: '' };
    }
    return { text: '动作未接入', hint: '仅占据检测', state: 'unavailable', act: '' };
  }

  function renderAction() {
    const disp = actionDisplay();
    const wrap = $('#wordAction');
    if (wrap) {
    wrap.dataset.state = disp.state;
    wrap.dataset.act = disp.act || '';
    }
    const hero = $('#heroAction');
    if (hero) hero.textContent = disp.text;
    const heroHint = $('#heroActionHint');
   if (heroHint) heroHint.textContent = disp.hint;
    // 动作分类变化时，同步刷新主词后面的动作括号
    renderHeadlines();
    renderSimplePresence();
  }
  function renderSimplePresence() {
    const st = simpleLinkState();
    const act = $('#simpleAction');
    const timer = $('#simpleTimer');
    let label = '—';
    if (st === 'offline') label = '未连接';
    else if (st === 'waiting') label = '等待数据';
    else if (!state.occupied) label = '无人';
    else label = actionDisplay().text;
    if (act) act.textContent = label;
    if (timer) {
      timer.textContent = state.session && st === 'live'
        ? fmtDur(wallNow() - state.session.startAt) : '—';
    }
  }

  function fmtClock(ts) {
    const d = new Date(ts);
    return pad2(d.getHours()) + ':' + pad2(d.getMinutes()) + ':' + pad2(d.getSeconds());
  }

  function fmtDur(ms) {
    const sec = Math.max(0, Math.floor(ms / 1000));
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    const s = sec % 60;
    return h ? (h + ':' + pad2(m) + ':' + pad2(s)) : (pad2(m) + ':' + pad2(s));
  }

  function sourceLabel(src) {
    return src === 'replay' ? '真实回放' : (src === 'live' ? '实时连接' : '演示流');
  }

  function closeActionSegment(t) {
    const s = state.session;
    if (!s || !s.currentSince) return;
    const id = s.currentAction || 'unavailable';
    const dur = Math.max(0, t - s.currentSince);
    if (dur >= 250) s.segments.push({ a: id, start: s.currentSince, end: t, dur: dur });
    if (dur > 0) s.actions[id] = (s.actions[id] || 0) + dur;
    s.currentAction = null;
    s.currentSince = t;
  }

  function dominantAction(s) {
    let id = 'unavailable', ms = 0, total = 0;
    Object.keys(s.actions || {}).forEach(k => {
      const v = Number(s.actions[k]) || 0;
      total += v;
      if (v > ms) { ms = v; id = k; }
    });
    return { id: id, ms: ms, total: total, pct: total ? ms / total : 0 };
  }

  function sessionMix(s, now) {
    const mix = Object.assign({}, s.actions || {});
    if (s.currentAction && s.currentSince) {
      mix[s.currentAction] = (mix[s.currentAction] || 0) + Math.max(0, now - s.currentSince);
    }
    return Object.keys(mix).filter(k => mix[k] > 0)
      .sort((a, b) => mix[b] - mix[a])
      .map(id => ({ id: id, ms: mix[id] }));
  }

  function startSession(t) {
    if (state.session) return;
    state.actionCandidate = null;
    state.actionCandidateCount = 0;
    state.session = {
      id: 'p-' + t.toString(36),
      startAt: t,
      endAt: null,
      durationMs: 0,
      actions: {},
      segments: [],
      currentAction: state.action || 'unavailable',
      currentSince: t,
      source: state.source,
      endReason: null
    };
    addEvent('occ', '在场开始 · ' + fmtClock(t));
    renderPresence();
  }

  function endSession(reason, t) {
    const s = state.session;
    if (!s) return;
    closeActionSegment(t);
    s.endAt = t;
    s.durationMs = Math.max(0, t - s.startAt);
    s.endReason = reason || 'vacant';
    s.dominant = dominantAction(s).id;
    state.sessions.unshift(s);
    if (state.sessions.length > SESSION_MAX) state.sessions.length = SESSION_MAX;
    state.session = null;
    saveSessions();
    addEvent('vac', '在场结束 · ' + fmtDur(s.durationMs) + ' · 主要动作 ' +
      actionLabel(s.dominant) + ' · ' + (END_REASON_CN[s.endReason] || s.endReason));
    renderPresence();
  }

  function loadSessions() {
    try {
      const raw = localStorage.getItem(SESSION_KEY);
      if (!raw) return [];
      const arr = JSON.parse(raw);
      if (!Array.isArray(arr)) return [];
      return arr.filter(s => s && Number.isFinite(s.startAt) && Number.isFinite(s.endAt))
        .slice(0, SESSION_MAX);
    } catch (e) {
      return [];
    }
  }

  function saveSessions() {
    try {
      localStorage.setItem(SESSION_KEY, JSON.stringify(state.sessions.slice(0, SESSION_MAX)));
    } catch (e) { /* 隐私模式 / 配额不足时静默降级 */ }
  }

  function csvCell(v) {
    const s = v == null ? '' : String(v);
    return /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }

  function exportPresence() {
    const now = wallNow();
    const all = state.sessions.slice();
    if (state.session) {
      const live = Object.assign({}, state.session, {
        endAt: now,
        durationMs: now - state.session.startAt,
        endReason: 'active'
      });
      const acts = {};
      sessionMix(state.session, now).forEach(x => { acts[x.id] = x.ms; });
      live.actions = acts;
      all.unshift(live);
    }
    if (!all.length) {
      toast('还没有可导出的在场记录');
      return;
    }
    const header = ['session_id', 'start', 'end', 'duration_s', 'dominant_action',
      'action_breakdown', 'end_reason', 'source', 'model_version'];
    const rows = all.map(s => {
      const dom = dominantAction(s);
      const mix = Object.keys(s.actions || {}).sort((a, b) => s.actions[b] - s.actions[a])
        .map(k => actionLabel(k) + ':' + (s.actions[k] / 1000).toFixed(1) + 's').join('; ');
      return [
        s.id, fmtClock(s.startAt), fmtClock(s.endAt),
        (s.durationMs / 1000).toFixed(1), actionLabel(dom.id), mix,
        END_REASON_CN[s.endReason] || s.endReason || '',
        sourceLabel(s.source),
        (META && META.model && META.model.id) || 'unknown'
      ];
    });
    const csv = '\uFEFF' + [header].concat(rows)
      .map(r => r.map(csvCell).join(',')).join('\r\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
    const a = document.createElement('a');
    const d = new Date();
    a.href = URL.createObjectURL(blob);
    a.download = 'csi-presence-' + d.getFullYear() + pad2(d.getMonth() + 1) + pad2(d.getDate()) +
      '-' + pad2(d.getHours()) + pad2(d.getMinutes()) + pad2(d.getSeconds()) + '.csv';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    toast('已导出 ' + all.length + ' 条在场记录');
  }

  function clearPresence() {
    if (!state.sessions.length) {
      toast('还没有在场记录');
      return;
    }
    if (!window.confirm('清空本地保存的 ' + state.sessions.length + ' 条在场记录？')) return;
    state.sessions = [];
    saveSessions();
    renderPresence();
    toast('在场记录已清空');
  }

  function renderPresence() {
    const now = wallNow();
    const s = state.session;
    const nowTime = $('#presenceNowTime');
    const nowStart = $('#presenceNowStart');
    const nowMeta = $('#presenceNowMeta');
    const mixHost = $('#presenceMix');
    const durEl = $('#presenceDur');

    if (s) {
      const dur = Math.max(0, now - s.startAt);
      if (nowTime) nowTime.textContent = fmtDur(dur);
      if (nowStart) nowStart.textContent = '开始 ' + fmtClock(s.startAt) + ' · ' + sourceLabel(s.source);
      if (nowMeta) {
        nowMeta.textContent = '当前 ' + actionLabel(s.currentAction || 'unavailable') +
          ' · 已持续 ' + fmtDur(now - (s.currentSince || s.startAt));
      }
      if (durEl) durEl.textContent = fmtDur(dur);
      if (mixHost) {
        const mix = sessionMix(s, now);
        const total = mix.reduce((a, x) => a + x.ms, 0);
        mixHost.innerHTML = mix.map(x => {
          const cls = ACTION_IDS.indexOf(x.id) >= 0 ? x.id : '';
          return '<span class="presence-chip ' + cls + '">' + actionLabel(x.id) + ' ' +
            Math.round(x.ms / total * 100) + '%</span>';
        }).join('');
      }
    } else {
      const last = state.sessions[0];
      if (nowTime) nowTime.textContent = '—';
      if (nowStart) nowStart.textContent = state.occupied ? '判定有人，等待驻留确认' : '未在检测中';
      if (nowMeta) {
        if (last) {
          const dom = dominantAction(last);
          nowMeta.textContent = '上次 ' + fmtDur(last.durationMs) + ' · 主要 ' +
            actionLabel(dom.id) + ' ' + Math.round(dom.pct * 100) + '%';
        } else {
          nowMeta.textContent = '开始一次在场后，这里会显示实时计时与动作占比。';
        }
      }
      if (durEl) durEl.textContent = '—';
      if (mixHost) mixHost.innerHTML = '';
    }

    const list = $('#presenceList');
    if (list) {
      if (!state.sessions.length) {
        list.innerHTML = '<li class="empty">还没有完整的在场记录。状态从“无人”切到“有人”后开始计时。</li>';
      } else {
        list.innerHTML = state.sessions.slice(0, 6).map(one => {
          const dom = dominantAction(one);
          const tag = one.source === 'demo' ? ' · 演示' : '';
          return '<li><time>' + fmtClock(one.startAt) + ' → ' + fmtClock(one.endAt) + '</time>' +
            '<b>' + fmtDur(one.durationMs) + '</b>' +
            '<span>' + actionLabel(dom.id) + ' ' + Math.round(dom.pct * 100) + '%' + tag + '</span></li>';
        }).join('');
      }
    }
    // 极简模式「在场记录 timer」卡：与仪表盘在场面板同源，逐秒刷新
const spTime = $('#spNowTime');
const spStart = $('#spNowStart');
const spMeta = $('#spNowMeta');
const spMix = $('#spMix');
const spList = $('#spList');
if (s) {
const dur = Math.max(0, now - s.startAt);
if (spTime) spTime.textContent = fmtDur(dur);
if (spStart) spStart.textContent = '开始 ' + fmtClock(s.startAt) + ' · ' + sourceLabel(s.source);
if (spMeta) {
spMeta.textContent = '当前 ' + actionLabel(s.currentAction || 'unavailable') +
' · 已持续 ' + fmtDur(now - (s.currentSince || s.startAt));
}
if (spMix) {
const mix = sessionMix(s, now);
const total = mix.reduce((a, x) => a + x.ms, 0);
spMix.innerHTML = mix.map(x => {
const cls = ACTION_IDS.indexOf(x.id) >= 0? x.id : '';
return '<span class="presence-chip ' + cls + '">' + actionLabel(x.id) + ' ' +
Math.round(x.ms / total * 100) + '%</span>';
}).join('');
}
} else {
const last = state.sessions[0];
if (spTime) spTime.textContent = '—';
if (spStart) spStart.textContent = state.occupied? '判定有人，等待驻留确认' : '未在检测中';
if (spMeta) {
if (last) {
const dom = dominantAction(last);
spMeta.textContent = '上次 ' + fmtDur(last.durationMs) + ' · 主要 ' +
actionLabel(dom.id) + ' ' + Math.round(dom.pct * 100) + '%';
} else {
spMeta.textContent = '开始一次在场后，这里会显示实时计时与动作占比。';
}
}
if (spMix) spMix.innerHTML = '';
}
if (spList) {
if (!state.sessions.length) {
spList.innerHTML = '<li class="empty">还没有完整的在场记录。</li>';
} else {
spList.innerHTML = state.sessions.slice(0, 4).map(one => {
const dom = dominantAction(one);
return '<li><time>' + fmtClock(one.startAt) + ' → ' + fmtClock(one.endAt) + '</time>' +
'<b>' + fmtDur(one.durationMs) + '</b>' +
'<span>' + actionLabel(dom.id) + ' ' + Math.round(dom.pct * 100) + '%</span></li>';
}).join('');
}
}
    renderSimplePresence();
  }

  function commitAction(next, opt) {
    const valid = next === 'unknown' || ACTION_IDS.indexOf(next) >= 0;
    const action = valid ? next : null;
    if (action === state.action) {
      if (opt && opt.probs) state.actionProbs = opt.probs;
      if (opt && opt.status) state.actionStatus = opt.status;
      renderAction();
      return;
    }
    const t = wallNow();
    if (state.session) closeActionSegment(t);
    state.action = action;
    state.actionSince = t;
    state.actionProbs = action && opt && opt.probs ? opt.probs : null;
    state.actionConfidence = opt && opt.confidence != null ? Number(opt.confidence) : null;
    state.actionStatus = action
      ? ((opt && opt.status) || 'model')
      : 'unavailable';
    if (state.session) {
      state.session.currentAction = action || 'unavailable';
      state.session.currentSince = t;
      if (action) {
        addEvent(action, '动作开始 · ' + actionLabel(action) +
          (state.actionStatus === 'demo' ? '（演示）' : ''));
      }
    }
    renderAction();
    renderPresence();
  }

  function demoActionForScene(scene) {
    if (scene === 'clap') return 'clap';
    if (scene === 'wave') return 'wave';
    if (scene === 'type') return 'no_gesture';
    if (scene === 'other') return 'other';
    return null;
  }

  function syncDemoAction() {
    if (state.source !== 'demo' || !state.occupied) return;
    const next = demoActionForScene(state.scene);
    // 场景变回 vacant 时先保留上一个动作；等 1 s 驻留确认“无人”后再由
    // commitState(false) 统一结束动作段，避免把离开过程误记成“未细分”。
    if (next && next !== state.action) {
      commitAction(next, { status: 'demo' });
    }
  }

  function offerAction(action, probs, confidence) {
    if (!state.occupied) return;
    const next = action || 'unknown';
    if (next === state.action) {
      // 当前动作持续出现：打断“连续两个窗口”的候选计数
      state.actionCandidate = null;
      state.actionCandidateCount = 0;
      if (probs) state.actionProbs = probs;
      renderAction();
      return;
    }
    if (next === state.actionCandidate) state.actionCandidateCount++;
    else {
      state.actionCandidate = next;
      state.actionCandidateCount = 1;
    }
    if (state.actionCandidateCount >= ACTION_CONFIRM) {
      state.actionCandidateCount = 0;
      commitAction(next, { probs: probs, confidence: confidence, status: 'model' });
    }
  }

  function commitState(next, score) {
    const was = state.occupied;
    const t = wallNow();
    state.occupied = next;
    if (next && !was) {
      startSession(t);
      if (state.source === 'demo') syncDemoAction();
    } else if (!next && was) {
      endSession('vacant', t);
      commitAction(null, { status: 'unavailable' });
    }
    state.lastSwitch = nowMs();
    state.switches++;
    document.body.dataset.occ = next ? '1' : '0';
    renderVerdict(next);

    if (state.truth === null) {
      // 实时流没有真值，只记录判定变化，不做误报/漏检统计
      addEvent(next ? 'occ' : '', '判定切换为 ' + (next ? '有人' : '无人') + '，分数 ' + score.toFixed(2));
    } else if (next !== state.truth) {
      if (next) state.fp++; else state.miss++;
      addEvent('bad', '判定与真值不一致：' + (next ? '误报（真值无人）' : '漏检（真值有人）') + '，分数 ' + score.toFixed(2));
    } else {
      addEvent(next ? 'occ' : '', '判定切换为 ' + (next ? '有人' : '无人') + '，分数 ' + score.toFixed(2));
    }
    $('#missCount').textContent = state.miss + ' / ' + state.fp;
  }

  function tick() {
    clockT += TICK_MS / 1000;

    // 1) 生成一帧（回放模式下帧由 replay.js 经 pushFrames 送入，这里不造假帧）
    if (state.source === 'demo') {
      const frame = genFrame(state.scene, clockT);
      state.frames.push(frame);
      if (state.frames.length > MAX_FRAMES) state.frames.shift();
    }

    // 2) 每 100 ms 更新一次分数与判定
    const t = nowMs();
    if (t - state.lastScoreAt >= 100) {
      state.lastScoreAt = t;

      let raw;
      if (state.source === 'replay' || state.source === 'live') {
        // 回放 / 实时：分数就是模型输出，不做平滑，抖动要如实暴露
        raw = state.externalScore;
      } else if (state.external && t - state.externalAt < 3000) {
        raw = state.externalScore;
      } else {
        state.external = false;
        raw = sceneScore(state.scene, clockT);
      }
      state.rawScore = raw;
      state.score = (state.source === 'replay' || state.source === 'live')
        ? raw
        : state.score + (raw - state.score) * state.smoothAlpha;

      // 最短驻留：候选状态需要持续满足
      const next = state.score >= state.threshold;
      if (next !== state.occupied) {
        if (next !== state.candidate) {
          state.candidate = next;
          state.candidateSince = t;
        } else if (t - state.candidateSince >= state.minDwell * 1000) {
          commitState(next, state.score);
        }
      } else {
        state.candidate = next;
        state.candidateSince = t;
      }

      // 演示流：用场景模拟动作，仅用于验证 UI 与计时，绝不冒充模型输出
      if (state.source === 'demo') syncDemoAction();

      // 历史（30 s）
      state.history.push({ t, s: state.score });
      while (state.history.length && state.history[0].t < t - 31000) state.history.shift();

      // 自动演示（仅模拟流模式）
      if (state.auto && state.source === 'demo') {
        autoTimer += 0.1;
        const dwell = Math.max(4, state.autoInterval) * (0.8 + 0.4 * Math.sin(autoIdx));
        if (autoTimer >= dwell) {
          autoIdx = (autoIdx + 1) % AUTO_SEQ.length;
          setScene(AUTO_SEQ[autoIdx], { silent: true });
        }
      }

      // 仪表盘隐藏时不做任何面板写入与画布重绘，极简模式只保留判定状态
      if (state.mode === 'pro') {
        // 界面数值
        const f = windowFeatures(state.frames);
        $('#heroScore').textContent = state.score.toFixed(2);
        $('#meterFill').style.width = (state.score * 100).toFixed(1) + '%';
        $('#kpiAmp').textContent = f.amp.toFixed(1);
        $('#kpiAmpSub').textContent = '相对基线 ' + (((f.amp - BASE_AMP) / BASE_AMP) * 100).toFixed(1) + '%';
        $('#kpiMotion').textContent = f.diff.toFixed(2);
        $('#kpiMotionSub').textContent = '峰值跳变 ' + f.jump.toFixed(2);
        $('#kpiWin').textContent = state.frames.length;

        // 包率：按数据集的标称采样率模拟，叠加轻微抖动
        const nominal = (META && META.dataset && META.dataset.sampleRate) || 100;
        const rate = Math.round(nominal * (0.96 + Math.random() * 0.08));
        $('#kpiRate').textContent = rate;
        $('#rateBar').style.width = Math.min(100, (rate / (nominal * 1.08)) * 100).toFixed(0) + '%';

        const occP = state.score;
        $('#probOcc').style.width = (occP * 100).toFixed(1) + '%';
        $('#probVac').style.width = ((1 - occP) * 100).toFixed(1) + '%';
        $('#probOccNum').textContent = Math.round(occP * 100) + '%';
        $('#probVacNum').textContent = Math.round((1 - occP) * 100) + '%';

        $('#dwell').textContent = ((t - state.lastSwitch) / 1000).toFixed(1) + 's';
        const runS = Math.floor((t - state.runStart) / 1000);
        $('#sessionDur').textContent = pad2(Math.floor(runS / 60)) + ':' + pad2(runS % 60);
        $('#switches').textContent = state.switches;

        drawHeat();
        drawLine();
        drawDecision();
      }
    }

    // 3) 每秒一格时间线（数据始终累积，只在仪表盘可见时重绘）
    const sec = Math.floor(clockT);
    if (sec !== state.lastSecond) {
      state.lastSecond = sec;
      const prevCell = state.timeline[state.timeline.length - 1];
      const occNow = state.occupied ? 1 : 0;
      state.timeline.push({
        occ: occNow,
        a: state.occupied ? state.action : null,
        start: !!(occNow && (!prevCell || !prevCell.occ))
      });
      if (state.timeline.length > 60) state.timeline.shift();
      if (state.mode === 'pro') renderTimeline();
      else if (state.mode === 'simple' && simpleLinked()) renderTimeline();
      tickClock();
    }
  }

  function renderTimeline() {
    const occCells = [];
    const actCells = [];
    const missing = 60 - state.timeline.length;
    for (let i = 0; i < missing; i++) {
      occCells.push('<i></i>');
      actCells.push('<i></i>');
    }
    state.timeline.forEach(v => {
      const occ = typeof v === 'number' ? v : (v ? v.occ : null);
      const start = v && typeof v === 'object' && v.start ? ' start' : '';
      const occCls = (occ == null ? '' : (occ ? 'occ' : 'vac')) + start;
      occCells.push('<i' + (occCls ? ' class="' + occCls.trim() + '"' : '') + '></i>');

      // 下排只画动作细条：有人但动作未细分类时留空，不占用「有人/无人」的颜色
      const a = v && typeof v === 'object' ? v.a : null;
      const act = a === 'unknown' ? 'unknown' : (a && ACTION_IDS.indexOf(a) >= 0 ? a : '');
      actCells.push('<i' + (act ? ' class="' + act + '"' : '') + '></i>');
    });
    const html = '<div class="timeline-row occ-row">' + occCells.join('') + '</div>' +
      '<div class="timeline-row act-row">' + actCells.join('') + '</div>';
    const empty = '<div class="timeline-row occ-row">' + '<i></i>'.repeat(60) + '</div>' +
      '<div class="timeline-row act-row">' + '<i></i>'.repeat(60) + '</div>';
    const host = $('#timeline');
    if (host) host.innerHTML = html;
    // 极简页未连设备时只显示空槽，避免模拟流的时间线被误读成设备结果
    const simple = $('#simpleTimeline');
    if (simple) simple.innerHTML = simpleLinked() ? html : empty;
  }

  function tickClock() {
    const d = new Date();
    $('#clock').textContent = pad2(d.getHours()) + ':' + pad2(d.getMinutes()) + ':' + pad2(d.getSeconds());
    renderPresence();
  }

  /* =========================================================
     七、事件日志
     ========================================================= */
  function addEvent(kind, text) {
    const t = new Date();
    const stamp = pad2(t.getHours()) + ':' + pad2(t.getMinutes()) + ':' + pad2(t.getSeconds());
    const key = text.slice(0, 18);
    if (state.lastEventKey === key && nowMs() - state.lastEventAt < 1200) return;
    state.lastEventKey = key;
    state.lastEventAt = nowMs();
    state.events.unshift({ stamp, kind, text });
    if (state.events.length > 30) state.events.pop();
    renderEvents();
  }

  function renderEvents() {
    const one = e =>
      '<li><span class="bullet ' + e.kind + '"></span><time>' + e.stamp + '</time><span class="txt">' + e.text + '</span></li>';
    const empty = '<li class="empty">等待状态变化…</li>';
    const host = $('#eventList');
    if (host) {
      host.innerHTML = state.events.length
        ? state.events.slice(0, 8).map(one).join('')
        : empty;
    }
  }

  /* =========================================================
     八、评估页：混淆矩阵 / 阈值曲线 / 分布 / 分文件
     ========================================================= */
  function renderEval(th) {
    const m = metricsAt(th);

    // 混淆矩阵
    $('#cmTN').querySelector('b').textContent = m.tn;
    $('#cmTP').querySelector('b').textContent = m.tp;
    $('#cmFP').querySelector('b').textContent = m.fp;
    $('#cmFN').querySelector('b').textContent = m.fn;

    // 当前阈值下高亮最大误差格
    const cells = { TN: $('#cmTN'), TP: $('#cmTP'), FP: $('#cmFP'), FN: $('#cmFN') };
    Object.values(cells).forEach(c => c.classList.remove('hl'));
    const worst = [['FP', m.fp], ['FN', m.fn], ['TN', m.tn], ['TP', m.tp]].sort((a, b) => b[1] - a[1]);
    if (worst[0][1] > 0 && (worst[0][0] === 'FP' || worst[0][0] === 'FN')) cells[worst[0][0]].classList.add('hl');

    $('#cmDerived').innerHTML = [
      ['精确率 Precision', pct(m.prec)],
      ['召回率 Recall', pct(m.sens)],
      ['特异度 Specificity', pct(m.spec)],
      ['F1', m.f1.toFixed(3)]
    ].map(([k, v]) => '<div><span>' + k + '</span><b>' + v + '</b></div>').join('');

    // 阈值读数
    $('#evalThrVal').textContent = th.toFixed(2);
    $('#evalThr').value = Math.round(th * 100);
    $('#evalMetrics').innerHTML = [
      ['准确率', pct(m.acc)],
      ['平衡准确率', pct(m.bal)],
      ['真阳 TP', m.tp],
      ['假阳 FP', m.fp],
      ['假阴 FN', m.fn]
    ].map(([k, v]) => '<div><span>' + k + '</span><b>' + v + '</b></div>').join('');

    // 混淆矩阵说明随阈值变化
    const near = Math.abs(th - 0.5) < 0.005;
    $('#cmSub').textContent = '阈值 ' + th.toFixed(2) + (near ? ' · 冻结口径' : ' · 已偏离冻结阈值');
    $('#cmNote').textContent = (m.fp || m.fn)
      ? '主要误差来自“无人 → 判有人”（' + m.fp + ' 例，占训练窗口 ' + pct(m.fp / m.n) +
        '）与“有人 → 判无人”（' + m.fn + ' 例）。'
      : '当前阈值下没有误判窗口——训练集内全对，本身就是要警惕的过拟合信号。';

    // 提示
    const baseAcc = META.accuracy == null ? m.acc : META.accuracy;
    const delta = m.acc - baseAcc;
    let note;
    if (Math.abs(th - 0.5) < 0.005) {
      note = META.accuracy == null
        ? '当前阈值 0.50：准确率 ' + pct(m.acc) + '（数据未提供报告指标，此值为窗口重算）。'
        : '阈值 0.50 与冻结模型一致：准确率 ' + pct(META.accuracy) + '、平衡准确率 ' + pct(META.balanced) + '（训练集内）。';
    } else {
      const sign = delta >= 0 ? '+' : '';
      note = '阈值 ' + th.toFixed(2) + '：准确率 ' + pct(m.acc) + '（' + sign + (delta * 100).toFixed(1) + ' 个百分点）。' +
        '这是在同一批训练窗口上移动阈值的结果，属于乐观估计，不能当作模型提升。';
    }
    $('#thrNote').textContent = note;

    drawThresholdCurve(th);
    drawDist(th);
    renderPerFile();
  }

  function drawThresholdCurve(curTh) {
    const cv = $('#thresholdCanvas');
    if (!cv) return;
    const box = fit(cv);
    if (!box) return;
    const { ctx, w, h } = box;

    const padL = 42, padR = 12, padT = 12, padB = 24;
    const iw = w - padL - padR;
    const ih = h - padT - padB;
    const xOf = (th) => padL + ((th - 0.05) / 0.9) * iw;
    const yOf = (v) => padT + (1 - (v - 0.4) / 0.5) * ih;

    ctx.font = '12px ui-monospace, Consolas, monospace';
    ctx.textBaseline = 'middle';

    // 网格
    for (let v = 0.4; v <= 0.9001; v += 0.1) {
      const y = yOf(v);
      ctx.strokeStyle = 'rgba(126,156,210,.08)';
      ctx.beginPath();
      ctx.moveTo(padL, y + .5);
      ctx.lineTo(w - padR, y + .5);
      ctx.stroke();
      ctx.fillStyle = 'rgba(176,194,224,.86)';
      ctx.textAlign = 'right';
      ctx.fillText(Math.round(v * 100) + '%', padL - 6, y);
    }
    ctx.textAlign = 'center';
    [0.1, 0.3, 0.5, 0.7, 0.9].forEach(v => {
      const x = xOf(v);
      ctx.strokeStyle = 'rgba(126,156,210,.06)';
      ctx.beginPath();
      ctx.moveTo(x + .5, padT);
      ctx.lineTo(x + .5, h - padB);
      ctx.stroke();
      ctx.fillStyle = 'rgba(176,194,224,.86)';
      ctx.fillText(v.toFixed(1), x, h - padB + 11);
    });

    const line = (key, color, width) => {
      ctx.beginPath();
      CURVE.forEach((p, i) => {
        const x = xOf(p.th), y = yOf(p[key]);
        i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
      });
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.lineJoin = 'round';
      ctx.stroke();
    };
    line('acc', 'rgba(46,230,168,.9)', 1.7);
    line('bal', 'rgba(34,211,238,.75)', 1.2);

    // 当前阈值
    const x = xOf(curTh);
    ctx.save();
    ctx.setLineDash([3, 4]);
    ctx.strokeStyle = 'rgba(232,238,251,.72)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(x + .5, padT);
    ctx.lineTo(x + .5, h - padB);
    ctx.stroke();
    ctx.restore();

    const m = metricsAt(curTh);
    [[m.acc, '#2ee6a8'], [m.bal, '#22d3ee']].forEach(([v, c]) => {
      ctx.beginPath();
      ctx.arc(x, yOf(v), 3, 0, Math.PI * 2);
      ctx.fillStyle = c;
      ctx.fill();
    });

    // 图例
    ctx.textAlign = 'left';
    ctx.fillStyle = 'rgba(46,230,168,.85)';
    ctx.fillRect(w - padR - 96, padT + 2, 10, 2);
    ctx.fillStyle = 'rgba(176,194,224,.95)';
    ctx.fillText('准确率', w - padR - 80, padT + 3);
    ctx.fillStyle = 'rgba(34,211,238,.8)';
    ctx.fillRect(w - padR - 42, padT + 2, 10, 2);
    ctx.fillStyle = 'rgba(176,194,224,.95)';
    ctx.fillText('平衡', w - padR - 26, padT + 3);
  }

  // 分布图：行 = 文件，x = 分数
  let distPoints = [];
  function drawDist(curTh) {
    const cv = $('#distCanvas');
    if (!cv) return;
    const box = fit(cv);
    if (!box) return;
    const { ctx, w, h } = box;

    // 行来自 perFile；若报告未提供，则回退到预测文件清单
    const files = Object.keys(META.perFile).length
      ? Object.keys(META.perFile)
      : Array.from(new Set(WINDOWS.map(w => w.f)));
    if (!files.length) return;
    const padL = 132, padR = 16, padT = 14, padB = 26;
    const iw = w - padL - padR;
    const ih = h - padT - padB;
    const rowH = ih / files.length;
    const xOf = (s) => padL + s * iw;

    // 网格
    ctx.font = '12px ui-monospace, Consolas, monospace';
    ctx.textBaseline = 'middle';
    for (let v = 0; v <= 1.0001; v += 0.2) {
      const x = xOf(v);
      ctx.strokeStyle = 'rgba(126,156,210,.08)';
      ctx.beginPath();
      ctx.moveTo(x + .5, padT);
      ctx.lineTo(x + .5, h - padB);
      ctx.stroke();
      ctx.fillStyle = 'rgba(176,194,224,.82)';
      ctx.textAlign = 'center';
      ctx.fillText(v.toFixed(1), x, h - padB + 10);
    }

    // 行标签
    ctx.textAlign = 'right';
    files.forEach((f, i) => {
      const cy = padT + rowH * i + rowH / 2;
      ctx.fillStyle = 'rgba(176,194,224,.95)';
      const name = f.replace('.jsonl', '');
      ctx.fillText(name.length > 13 ? name.slice(0, 12) + '…' : name, padL - 10, cy);
    });

    // 阈值线
    ctx.save();
    ctx.setLineDash([4, 4]);
    ctx.strokeStyle = 'rgba(232,238,251,.72)';
    ctx.beginPath();
    const tx = xOf(curTh);
    ctx.moveTo(tx + .5, padT - 4);
    ctx.lineTo(tx + .5, h - padB);
    ctx.stroke();
    ctx.restore();

    distPoints = [];
    const jitter = (i, k) => (Math.sin(i * 12.9898 + k * 78.233) * 0.5) * (rowH * 0.34);

    WINDOWS.forEach((win, idx) => {
      const ri = files.indexOf(win.f);
      if (ri < 0) return;
      const cy = padT + rowH * ri + rowH / 2;
      const x = xOf(win.sc);
      const y = cy + jitter(ri, idx);
      distPoints.push({ x, y, win, r: 4.2 });

      ctx.beginPath();
      ctx.arc(x, y, 3.2, 0, Math.PI * 2);
      ctx.fillStyle = win.y === 1 ? 'rgba(46,230,168,.85)' : 'rgba(139,177,230,.78)';
      ctx.fill();
      ctx.strokeStyle = win.y === 1 ? 'rgba(46,230,168,.28)' : 'rgba(139,177,230,.26)';
      ctx.lineWidth = 1;
      ctx.stroke();
    });

    // 阈值上方误报区提示
    ctx.fillStyle = 'rgba(251,113,133,.8)';
    ctx.textAlign = 'right';
    ctx.fillText('阈值右侧判为有人', w - padR, padT - 4);
  }

  // 分布图 hover
  let tooltip = null;
  function initDistHover() {
    const cv = $('#distCanvas');
    if (!cv) return;
    tooltip = document.createElement('div');
    tooltip.className = 'dist-tip';
    tooltip.style.cssText = 'position:absolute;pointer-events:none;opacity:0;transition:opacity .12s;' +
      'background:rgba(10,15,27,.96);border:1px solid rgba(126,156,210,.3);border-radius:7px;' +
      'padding:6px 9px;font-size:10px;line-height:1.55;color:#e8eefb;white-space:nowrap;z-index:5;' +
      'box-shadow:0 10px 24px -14px #000;font-family:var(--mono)';
    cv.parentElement.style.position = 'relative';
    cv.parentElement.appendChild(tooltip);

    cv.addEventListener('mousemove', (ev) => {
      const r = cv.getBoundingClientRect();
      const mx = ev.clientX - r.left, my = ev.clientY - r.top;
      let best = null, bestD = 1e9;
      for (const p of distPoints) {
        const d = (p.x - mx) ** 2 + (p.y - my) ** 2;
        if (d < bestD) { bestD = d; best = p; }
      }
      if (!best || bestD > 90) { tooltip.style.opacity = 0; return; }
      const w = best.win;
      tooltip.innerHTML = w.f.replace('.jsonl', '') + '<br>' +
        '窗口 ' + w.s.toFixed(0) + '–' + w.e.toFixed(0) + ' s<br>' +
        '真值 ' + (w.y ? '有人' : '无人') + ' · 分数 ' + w.sc.toFixed(3);
      tooltip.style.left = Math.min(r.width - 150, Math.max(4, best.x + 10)) + 'px';
      tooltip.style.top = Math.max(2, best.y - 54) + 'px';
      tooltip.style.opacity = 1;
    });
    cv.addEventListener('mouseleave', () => { tooltip.style.opacity = 0; });
  }

  function renderPerFile() {
    const host = $('#perFileBars');
    if (!host) return;
    const files = Object.keys(META.perFile);
    if (!files.length) {
      host.innerHTML = '<p class="note">该数据集未提供分文件准确率。</p>';
      return;
    }
    host.innerHTML = files.map(f => {
      const row = META.perFile[f];
      const acc = row.accuracy;
      const color = acc >= 0.9 ? 'var(--occ)' : acc >= 0.7 ? 'var(--warn)' : 'var(--bad)';
      return '<div class="pf-row">' +
        '<span class="pf-name" title="' + f + '">' + f.replace('.jsonl', '') + '</span>' +
        '<div class="pf-track"><i style="width:' + (acc * 100).toFixed(1) + '%;background:' + color + '"></i></div>' +
        '<span class="pf-val">' + pct(acc, 0) + '</span>' +
        '</div>';
    }).join('');
  }

  /* =========================================================
     九、数据页
     ========================================================= */
  function renderData() {
    const files = DATA.audit || [];
    const excluded = files.filter(a => a.split === 'exclude').length;
    const nTrain = files.filter(a => a.split === 'train').length;
    const nTest = files.filter(a => a.split === 'test').length;
    const ds = META.dataset;

    const summary = [
      ['录制文件', files.length, '单批次 · ' + ds.device],
      ['纳入标签', files.length - excluded, excluded + ' 个文件因跨状态排除'],
      ['训练窗口', META.trainWindows, nTrain + ' 个文件'],
      ['拟合内评估窗口', META.testWindows, nTrain + ' 个文件（同批）'],
      ['子载波', SC, ds.sampleRate + ' Hz'],
      ['类别', 2, '有人 / 无人']
    ];
    $('#dataSummary').innerHTML = summary.map(([k, v, s]) =>
      '<div class="stat"><span>' + k + '</span><b>' + v + '</b><small>' + s + '</small></div>'
    ).join('');

    // 备注优先取数据文件里的 notes，其次按文件名关键字推断，最后留空
    const HINTS = [
      ['空场', '空场 · 无人'],
      ['风扇', '风扇干扰 · 应判无人'],
      ['门口', '门外经过 · 应判无人'],
      ['走动', '区域内有人员走动'],
      ['挥手', '区域内有人挥手'],
      ['玩电脑', '区域内有人使用电脑'],
      ['起身', '跨越状态 · 不参与训练']
    ];
    const pick = (name) => {
      const note = (META.notes && META.notes[name]) || '';
      if (note) return note;
      for (const [k, v] of HINTS) if (name.indexOf(k) >= 0) return v;
      return '—';
    };

    const rows = DATA.audit.slice().sort((a, b) => {
      const rank = (x) => x.split === 'test' ? 0 : x.split === 'train' ? 1 : 2;
      return rank(a) - rank(b);
    });

    $('#dataTable').innerHTML = rows.map(a => {
      const labelTag = a.label === '1'
        ? '<span class="tag occ">有人</span>'
        : a.label === '0'
          ? '<span class="tag vac">无人</span>'
          : a.label === 'mix'
            ? '<span class="tag mix">混合</span>'
            : '<span class="tag exclude">排除</span>';
      const splitTag = a.split === 'exclude' ? '<span class="muted">—</span>'
        : '<span class="tag split">' + (a.split === 'train' ? '训练' : a.split === 'test' ? '测试' : a.split) + '</span>';
      const pf = META.perFile[a.f];
      const accCell = pf
        ? '<span class="mono" style="color:' + (pf.accuracy >= 0.9 ? 'var(--occ)' : pf.accuracy >= 0.7 ? 'var(--warn)' : 'var(--bad)') + '">' + pct(pf.accuracy, 1) + '</span>'
        : '<span class="mono muted">—</span>';
      return '<tr>' +
        '<td class="name" title="' + a.f + '">' + a.f.replace('.jsonl', '') + '</td>' +
        '<td>' + labelTag + '</td>' +
        '<td>' + splitTag + '</td>' +
        '<td class="mono">' + a.frames + '</td>' +
        '<td class="mono">' + a.dur.toFixed(1) + 's</td>' +
        '<td class="mono">' + a.acc + '</td>' +
        '<td>' + accCell + '</td>' +
        '<td class="muted">' + pick(a.f) + '</td>' +
        '</tr>';
    }).join('');

    // 局限说明来自数据文件（report.json 的 limitations），不再硬编码
    $('#limitList').innerHTML = META.limits.map(t => {
      const hit = LIMIT_ZH.find(([en]) => t.indexOf(en) === 0);
      return '<li>' + (hit ? hit[1] : t) + '</li>';
    }).join('');
  }

  /* =========================================================
     十、视图切换
     ========================================================= */
  function switchView(route) {
    $$('.route-btn').forEach(b => b.classList.toggle('active', b.dataset.route === route));
    $$('.view').forEach(v => v.classList.toggle('active', v.dataset.view === route));
    if (route === 'eval') requestAnimationFrame(() => renderEval(state.evalThreshold));
    if (route === 'data') renderData();
    try {
      const url = new URL(location.href);
      url.hash = route;
      history.replaceState(null, '', url);
    } catch (e) { /* file:// 下可能被拒绝，忽略 */ }
  }

  /* =========================================================
     十之二、模式切换（启动页 / 极简监控 / 专业仪表盘）
     ========================================================= */
  const MODES = ['launch', 'simple', 'pro'];

  function applyModeTitle() {
    document.title = state.mode === 'pro'
      ? proTitle
      : state.mode === 'simple'
        ? '有人 / 动作 · 极简监控'
        : '选择模式 · CSI 占据检测';
  }

  // 画布在 display:none 期间尺寸为 0，回到仪表盘后必须等布局完成再画一次
  function redrawPro() {
    renderTimeline();
    tickClock();
    drawHeat();
    drawLine();
    drawDecision();
    if ($('.view[data-view="eval"]').classList.contains('active')) {
      drawThresholdCurve(state.evalThreshold);
      drawDist(state.evalThreshold);
    }
  }

  function setMode(mode) {
    if (MODES.indexOf(mode) < 0) mode = 'launch';
    const changed = state.mode !== mode;
    state.mode = mode;
    document.body.dataset.mode = mode;
    renderSimple(state.occupied);
    applyModeTitle();
    // 极简视图的三块面板进入时先补一帧，避免等到下一个整秒
    if (mode === 'simple') {
      renderTimeline();
      renderEvents();
    }

    if (mode === 'pro') requestAnimationFrame(redrawPro);

    if (mode === 'launch' && changed) {
      window.scrollTo(0, 0);
      // 启动页是入口；清掉模式直达 hash，避免刷新后跳过选择
      try {
        if (/^#(simple|pro)$/.test(location.hash)) {
          history.replaceState(null, '', location.pathname + location.search);
        }
      } catch (e) { /* file:// 下忽略 */ }
      const first = $('#modeLaunch .launch-card');
      if (first) requestAnimationFrame(() => first.focus({ preventScroll: true }));
    }
  }

  /* =========================================================
     十一、交互绑定
     ========================================================= */
  function bind() {
    $$('.route-btn').forEach(b => b.addEventListener('click', () => switchView(b.dataset.route)));

    // 模式切换：启动页二选一 / 极简模式返回 / 仪表盘切换
    $$('#modeLaunch .launch-card').forEach(btn => {
      btn.addEventListener('click', () => setMode(btn.dataset.mode));
    });
    $('#btnSwitchMode').addEventListener('click', () => setMode('launch'));
    $('#simpleBack').addEventListener('click', () => setMode('launch'));
    document.addEventListener('keydown', (e) => {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (state.mode === 'launch') {
        if (e.key === '1') { e.preventDefault(); setMode('simple'); }
        else if (e.key === '2') { e.preventDefault(); setMode('pro'); }
        return;
      }
      if (e.key === 'Escape') { e.preventDefault(); setMode('launch'); }
    });

    // 运行阈值（侧栏）
    $('#sideThr').addEventListener('input', (e) => {
      const th = Number(e.target.value) / 100;
      state.threshold = th;
      $('#sideThrVal').textContent = th.toFixed(2);
      $('#meterMark').style.left = (th * 100) + '%';
      $('#meterMark').querySelector('em').textContent = th.toFixed(2);
      const note = th < 0.44
        ? '阈值偏低：更多窗口会判为有人，误报上升、漏检下降。'
        : th > 0.56
          ? '阈值偏高：误报下降，但有人静坐时更容易漏检。'
          : '接近报告阈值 0.50，与评估口径一致。';
      $('#sideThrNote').textContent = note;
      if ($('#cfgThr')) $('#cfgThr').value = th.toFixed(2);
      drawDecision();
    });

    // 场景
    $$('#sceneGrid .scene').forEach(btn => {
      btn.addEventListener('click', () => {
        setScene(btn.dataset.scene, { manual: true });
        toast('已切换到：' + SCENES[btn.dataset.scene].cn);
      });
    });
    $('#autoDemo').addEventListener('change', (e) => {
      state.auto = e.target.checked;
      autoTimer = 0;
      toast(state.auto ? '自动演示已开启' : '自动演示已暂停，由你手动控制');
    });

    // 子载波
    const sel = $('#scPick');
    sel.addEventListener('change', (e) => {
      state.subcarrier = Number(e.target.value);
      state.scUser = true;
      drawLine();
    });
    refreshScPicker(true);

    // 清空日志
    $('#btnClearLog').addEventListener('click', () => {
      state.events = [];
      renderEvents();
    });

    // 在场记录
    $('#btnExportPresence').addEventListener('click', exportPresence);
    $('#btnClearPresence').addEventListener('click', clearPresence);
    window.addEventListener('beforeunload', () => {
      if (state.session) endSession('unload', wallNow());
    });

    // 评估阈值
    $('#evalThr').addEventListener('input', (e) => {
      state.evalThreshold = Number(e.target.value) / 100;
      renderEval(state.evalThreshold);
    });
    $('#btnThrReset').addEventListener('click', () => {
      state.evalThreshold = 0.5;
      renderEval(0.5);
    });

    // 设置页
    $('#btnApplyCfg').addEventListener('click', () => {
      const th = clamp(Number($('#cfgThr').value) || 0.5, 0.05, 0.95);
      const dwell = clamp(Number($('#cfgDwell').value) || 1, 0, 10);
      const alpha = clamp(Number($('#cfgSmooth').value) || 0.35, 0.05, 1);
      const auto = clamp(Number($('#cfgAuto').value) || 12, 4, 60);

      state.threshold = th;
      state.minDwell = dwell;
      state.smoothAlpha = alpha;
      state.autoInterval = auto;
      autoTimer = 0;

      $('#sideThr').value = Math.round(th * 100);
      $('#sideThrVal').textContent = th.toFixed(2);
      $('#meterMark').style.left = (th * 100) + '%';
      $('#meterMark').querySelector('em').textContent = th.toFixed(2);
      toast('参数已应用：阈值 ' + th.toFixed(2) + ' · 驻留 ' + dwell.toFixed(1) + 's');
    });

    $('#btnResetCfg').addEventListener('click', () => {
      $('#cfgThr').value = DEFAULT.threshold.toFixed(2);
      $('#cfgDwell').value = DEFAULT.minDwell.toFixed(1);
      $('#cfgSmooth').value = DEFAULT.smoothAlpha;
      $('#cfgAuto').value = DEFAULT.autoInterval;
      state.threshold = DEFAULT.threshold;
      state.minDwell = DEFAULT.minDwell;
      state.smoothAlpha = DEFAULT.smoothAlpha;
      state.autoInterval = DEFAULT.autoInterval;
      $('#sideThr').value = 50;
      $('#sideThrVal').textContent = '0.50';
      $('#meterMark').style.left = '50%';
      $('#meterMark').querySelector('em').textContent = '0.50';
      toast('已恢复默认参数');
    });

    window.addEventListener('resize', () => {
      drawHeat();
      drawLine();
      drawDecision();
      if ($('.view[data-view="eval"]').classList.contains('active')) {
        drawThresholdCurve(state.evalThreshold);
        drawDist(state.evalThreshold);
      }
    });
  }

  function toast(msg) {
    const host = $('#toastHost');
    const el = document.createElement('div');
    el.className = 'toast';
    el.textContent = msg;
    host.appendChild(el);
    setTimeout(() => {
      el.style.transition = 'opacity .25s, transform .25s';
      el.style.opacity = 0;
      el.style.transform = 'translateY(6px)';
      setTimeout(() => el.remove(), 260);
    }, 1900);
  }

  /* =========================================================
     十二、对外接入 API
     ========================================================= */
  window.CSIOcc = {
    // 兼容旧调用 pushPrediction(0.82)，也接受
    // { score, occupied, action, probs, confidence, model, ts }
    pushPrediction(input) {
      const obj = (input && typeof input === 'object') ? input : { score: input };
      let score = obj.score;
      if (score == null && obj.occupied != null) score = obj.occupied ? 1 : 0;
      state.externalScore = clamp(Number(score) || 0, 0, 1);
      state.external = true;
      state.externalAt = nowMs();

      // 动作字段可选；没有动作模型时不把 null 当成“动作未知”
      const hasAction = (obj.action != null && obj.action !== '') ||
        !!(obj.probs || obj.actionProbs) || !!obj.model;
      if (hasAction) {
        state.actionModelReady = true;
        const probs = normalizeProbs(obj.probs || obj.actionProbs);
        if (probs) state.actionProbs = probs;
        // 有概率就按阈值/置信度判定；只有显式标签、没有概率时才直接采用标签
        const action = probs
          ? pickAction(probs, obj.confidence)
          : normalizeAction(obj.action);
        offerAction(action || 'unknown', probs, obj.confidence);
        renderAction();
      }

      // 实时源第一次拿到窗口分数：极简页从「等待数据」切到真实判定
      if (state.source === 'live' && !state.liveScored) {
        state.liveScored = true;
        refreshSimple();
      }
    },
    setActionReady(flag) {
      state.actionModelReady = !!flag;
      renderAction();
    },
    endPresence(reason) {
      const had = !!state.session;
      if (had) endSession(reason || 'disconnect', wallNow());
      // 实时流断了：清掉“有人”判定，但上面已按原因结束会话，不把断线记成“无人”
      if (state.source === 'live') {
        state.occupied = false;
        state.candidate = false;
        state.action = null;
        state.actionStatus = 'unavailable';
        state.actionSince = 0;
        state.actionProbs = null;
        state.actionConfidence = null;
        state.actionCandidate = null;
        state.actionCandidateCount = 0;
        state.actionModelReady = false;
        document.body.dataset.occ = '0';
        renderVerdict(false);
        refreshSimple();
      }
      return had;
    },
    pushFrame(amp) {
      if (!amp || amp.length !== SC) return false;
      state.frames.push(Float32Array.from(amp));
      if (state.frames.length > MAX_FRAMES) state.frames.shift();
      drawHeat();
      drawLine();
      return true;
    },
    // 批量送帧：回放按 100 Hz 喂入，每批只重绘一次，避免 100 次/秒的 canvas 抖动
    pushFrames(list) {
      if (!list || !list.length) return 0;
      let n = 0;
      for (let i = 0; i < list.length; i++) {
        const amp = list[i];
        if (!amp || amp.length !== SC) continue;
        state.frames.push(amp instanceof Float32Array ? amp : Float32Array.from(amp));
        n++;
      }
      if (!n) return 0;
      while (state.frames.length > MAX_FRAMES) state.frames.shift();
      refreshScPicker();
      drawHeat();
      drawLine();
      return n;
    },
    setSource(mode) {
      // 换源不是“无人”，先把仍在进行的在场会话按换源结束并落盘
      if (state.session) endSession('source', wallNow());
      state.action = null;
      state.actionStatus = 'unavailable';
      state.actionSince = 0;
      state.actionProbs = null;
      state.actionConfidence = null;
      state.actionCandidate = null;
      state.actionCandidateCount = 0;
      state.actionModelReady = false;
      state.source = (mode === 'replay' || mode === 'live') ? mode : 'demo';
      state.frames.length = 0;
      state.external = false;
      state.history.length = 0;
      state.timeline.length = 0;
      state.lastSecond = -1;
      if (state.source !== 'demo') {
        state.auto = false;
        const chk = $('#autoDemo');
        if (chk) chk.checked = false;
      }
      const el = $('#srcState');
      if (el) el.textContent = state.source === 'replay' ? '真实回放'
        : (state.source === 'live' ? '实时连接' : '模拟流');
      document.body.dataset.source = state.source;
      // 换源时清掉旧判定，避免演示态的结果残留到回放/实时里
      state.score = 0;
      state.rawScore = 0;
      state.externalScore = 0;
      state.candidate = false;
      state.occupied = false;
      state.liveScored = false;
      state.lastSwitch = nowMs();
      document.body.dataset.occ = '0';
      renderVerdict(false);
      refreshSimple();
      if (state.source === 'live') {
        // 实时流没有真值：清掉真值显示，别把演示真值带进来
        state.truth = null;
        const ht = $('#heroTruth');
        if (ht) ht.textContent = '实时流 · 无真值';
      }
      addEvent('', '数据源切换为' + (state.source === 'replay' ? '真实回放（浏览器内推理）'
        : (state.source === 'live' ? '实时监控（浏览器内推理）' : '模拟流')));
      return state.source;
    },
    setTruth(flag) {
      state.truth = flag === null ? null : !!flag;
      const el = $('#heroTruth');
      if (!el) return;
      if (state.truth === null) {
        el.textContent = '实时流 · 无真值';
        return;
      }
      el.textContent = (state.source === 'replay' ? '回放真值 · ' : '演示真值 · ')
        + (state.truth ? '有人' : '无人');
    },
    setThreshold(th) {
      const v = clamp(Number(th), 0.05, 0.95);
      state.threshold = v;
      const el = $('#sideThr');
      if (el) { el.value = Math.round(v * 100); el.dispatchEvent(new Event('input')); }
    },
    getState() {
      return {
        occupied: state.occupied,
        score: Number(state.score.toFixed(4)),
        threshold: state.threshold,
        scene: state.scene,
        dataset: META.dataset.id,
        model: META.model.id,
        source: state.source === 'replay' ? 'replay'
          : (state.source === 'live' ? 'live' : (state.external ? 'external' : 'demo')),
        framesInBuffer: state.frames.length,
        modelLoaded: !!(window.CSIInfer && window.CSIInfer.ready),
        action: state.action,
        actionStatus: state.actionStatus,
        actionModelReady: state.actionModelReady,
        actionProbs: state.actionProbs,
        actionConfidence: state.actionConfidence,
        presence: state.session ? {
          id: state.session.id,
          startAt: state.session.startAt,
          durationMs: Math.max(0, wallNow() - state.session.startAt),
          action: state.session.currentAction || 'unavailable',
          source: state.session.source
        } : null,
        sessionCount: state.sessions.length,
        verdictText: { en: $('#heroEn') && $('#heroEn').textContent, cn: $('#heroCn') && $('#heroCn').textContent },
        lineRange: lineDebug()
      };
    },
    // live.js 在连接状态变化时回调，让极简页同步「未连接 / 等待数据」
    refreshSimple
  };

  // 时波观测窗口的取值区间，用于排查"曲线贴边"这类缩放问题
  function lineDebug() {
    const n = state.frames.length;
    if (n < 2) return null;
    const sc = Math.min(state.subcarrier, SC - 1);
    let lo = Infinity, hi = -Infinity, bad = 0;
    for (let k = 0; k < n; k++) {
      const v = state.frames[k][sc];
      if (!Number.isFinite(v)) { bad++; continue; }
      if (v < lo) lo = v;
      if (v > hi) hi = v;
    }
    return {
      n, sc, len: state.frames[0].length, bad,
      lo: Number(lo.toFixed(3)), hi: Number(hi.toFixed(3)),
      first: Number(state.frames[0][sc].toFixed(3)),
      last: Number(state.frames[n - 1][sc].toFixed(3))
    };
  }

  /* =========================================================
     十三、数据装载与元信息渲染
     ========================================================= */
  function loadData() {
    const src = new URLSearchParams(location.search).get('data');
    if (!src) {
      if (window.CSI_DATA) return Promise.resolve(window.CSI_DATA);
      return Promise.reject(new Error('未找到 assets/data.js，也未指定 ?data= 参数'));
    }
    return fetch(src, { cache: 'no-store' }).then(res => {
      if (!res.ok) throw new Error('HTTP ' + res.status + '：' + src);
      return res.json();
    });
  }

  function normalizeMeta() {
    DATA = DATA || {};
    DATA.windows = DATA.windows || [];
    DATA.audit = DATA.audit || [];
    META = DATA.meta || {};

    META.dataset = Object.assign({
      id: 'default', name: '未命名数据集', task: 'effective_zone_occupancy',
      device: '—', room: '—', subcarriers: 64, sampleRate: 100,
      files: DATA.audit.length, frames: 0, durationSec: 0
    }, META.dataset || {});

    // 房间号缺失时从数据集名里推（如「6B514 批次 1」）
    if (!META.dataset.room || META.dataset.room === '—') {
      const m = /\b([0-9][A-Za-z0-9]{3,5})\b/.exec(String(META.dataset.name || ''));
      if (m) META.dataset.room = m[1];
    }

    META.model = Object.assign({
      id: 'unknown', name: '未指定模型', algo: '',
      trees: null, maxDepth: null, minLeaf: null,
      windowSec: 2.0, trimSec: 1.0, runtime: '—'
    }, META.model || {});

    META.perFile = META.perFile || {};
    META.limits = (META.limits && META.limits.length) ? META.limits : ['该数据集未提供局限说明。'];
    if (META.trainWindows == null) META.trainWindows = 0;
    if (META.testWindows == null) META.testWindows = DATA.windows.length;

    SC = Number(META.dataset.subcarriers) || 64;
  }

  function perFileNoteText() {
    const ds = META.dataset;
    const same = ds.device && ds.device !== '—'
      ? '同一设备（' + ds.device + '）与采集条件'
      : '同一采集条件';
    return '各文件在' + same + '下录制；v9 把全部 20 段都用于训练，因此这里是拟合内结果，不是盲测。';
  }

  function describeErrors() {
    if (!WINDOWS.length) return '该数据集没有逐窗口预测，无法绘制分数分布。';
    const fpBy = {};
    WINDOWS.forEach(w => {
      if (w.y === 0 && w.sc >= 0.5) fpBy[w.f] = (fpBy[w.f] || 0) + 1;
    });
    const top = Object.keys(fpBy).map(k => [k, fpBy[k]]).sort((a, b) => b[1] - a[1])[0];
    if (!top) return '阈值 0.50 下没有误报窗口，分布图只反映两类分数的分离度。';
    return '阈值 0.50 下误报集中在「' + top[0].replace(/\.jsonl$/i, '') +
      '」（' + top[1] + ' 个窗口），是当前主要假阳来源。';
  }

  function renderDatasetPicker() {
    const list = window.CSI_DATASETS || [];
    if (list.length < 2) return;
    const wrap = $('#dsPickWrap'), sel = $('#dsPick');
    if (!wrap || !sel) return;
    const cur = new URLSearchParams(location.search).get('data') || '';
    sel.innerHTML = list.map(d =>
      '<option value="' + (d.src || '') + '">' + (d.label || d.src) + '</option>').join('');
    sel.value = list.some(d => (d.src || '') === cur) ? cur : (list[0].src || '');
    wrap.hidden = false;
    sel.addEventListener('change', () => {
      const v = sel.value;
      location.search = v ? '?data=' + encodeURIComponent(v) : '';
    });
  }

  function renderChrome() {
    const ds = META.dataset, md = META.model;
    const m05 = metricsAt(0.5);

    // 侧栏采集状态
    $('#kvDevice').textContent = ds.device || '—';
    $('#kvRoom').textContent = ds.room || '—';
    $('#kvSc').textContent = SC;
    $('#kvRate').textContent = (ds.sampleRate || 100) + ' Hz';
    $('#heatSub').textContent = SC + ' 子载波 × 最近 5 秒';
    $('#kpiWinSub').textContent = Number(md.windowSec).toFixed(1) + ' s · 步长 ' +
      Number(md.windowSec).toFixed(1) + ' s';

    // 顶栏
    $('#modelChip').innerHTML = '<i></i>' + md.name + ' · 二分类';

    // 评估页概览
    const acc = META.accuracy == null ? m05.acc : META.accuracy;
    const bal = META.balanced == null ? m05.bal : META.balanced;
    $('#statAcc').textContent = (acc * 100).toFixed(1);
    $('#statAccSub').textContent = 'Accuracy · ' + (m05.tp + m05.tn) + ' / ' + m05.n + ' 窗口';
    $('#statBal').textContent = (bal * 100).toFixed(1);
    $('#statBase').textContent = META.baseline == null ? '—' : (META.baseline * 100).toFixed(1);
    $('#statTrain').textContent = META.trainWindows;
    $('#statTest').textContent = '+' + META.testWindows;
    $('#thrPanelSub').textContent = '拖动阈值，用 ' + WINDOWS.length + ' 个训练窗口重算（拟合内）';
    const testFileCount = Object.keys(META.perFile).length ||
      new Set(WINDOWS.map(w => w.f)).size;
    $('#perFileSub').textContent = '训练集 ' + testFileCount + ' 个文件';
    $('#perFileNote').textContent = perFileNoteText();

    // 设置页只读信息
    const hp = [];
    if (md.trees) hp.push(md.trees + ' 棵树');
    if (md.maxDepth) hp.push('depth ' + md.maxDepth);
    if (md.minLeaf) hp.push('leaf ' + md.minLeaf);
    const kv = [
      ['任务', ds.task || '—'],
      ['数据集', ds.name],
      ['模型', md.name + (md.algo ? ' · ' + md.algo : '')],
      ['超参数', hp.join(' · ') || '—'],
      ['特征', '4 × ' + SC + ' = ' + (4 * SC) + ' 维'],
      ['窗口 / 修剪', Number(md.windowSec).toFixed(1) + ' s / ' + Number(md.trimSec).toFixed(1) + ' s'],
      ['设备 / 房间', (ds.device || '—') + ' / ' + (ds.room || '—')],
      ['运行环境', md.runtime || '—']
    ];
    $('#modelKv').innerHTML = kv.map(([k, v]) =>
      '<div class="kv"><span>' + k + '</span><b>' + v + '</b></div>').join('');

    // 页脚
    $('#footDataset').textContent = ds.name + ' · ' + DATA.audit.length + ' 个文件 · ' +
      DATA.windows.length + ' 个训练窗口';
    $('#footModel').textContent = md.name + (md.runtime && md.runtime !== '—' ? ' · ' + md.runtime : '');
    const gen = META.generated || {};
    $('#footGenerated').textContent = gen.at ? '数据生成于 ' + gen.at : '数据已加载';

    $('#distNote').textContent = describeErrors();
    renderDatasetPicker();

    document.title = 'CSI 占据检测 · v10 动作与在场计时实验台';
    proTitle = document.title;
    if (state.mode !== 'pro') applyModeTitle();
  }

  function showFatal(err) {
    console.error(err);
    const msg = '数据加载失败：' + (err && err.message ? err.message : String(err));
    const host = $('#toastHost');
    if (host) {
      const el = document.createElement('div');
      el.className = 'toast';
      el.style.opacity = 1;
      el.textContent = msg;
      host.appendChild(el);
    }
    const chip = $('#modelChip');
    if (chip) chip.innerHTML = '<i></i>数据加载失败';
    ['footDataset', 'footModel', 'footGenerated'].forEach(id => {
      const el = $('#' + id);
      if (el) el.textContent = '—';
    });
  }

  /* =========================================================
     十四、启动
     ========================================================= */
  async function boot() {
    try {
      DATA = await loadData();
    } catch (err) {
      showFatal(err);
      return;
    }
    normalizeMeta();
    WINDOWS = DATA.windows;
    buildCurve();
    buildProfile();
    state.subcarrier = Math.min(32, SC - 1);
    state.sessions = loadSessions();

    bind();
    renderChrome();
    renderEvents();
    renderTimeline();
    renderAction();
    renderPresence();
    tickClock();
    setScene('vacant', { silent: true });
    state.lastSwitch = nowMs();
    document.body.dataset.occ = '0';
    renderVerdict(false);

    // 预热几帧，避免首屏空白
    for (let i = 0; i < 40; i++) {
      clockT += TICK_MS / 1000;
      state.frames.push(genFrame(state.scene, clockT));
    }
    state.score = 0.14;
    refreshScPicker(true);

    initDistHover();
    renderEval(0.5);
    renderData();

    setInterval(tick, TICK_MS);
    addEvent('', '实验台启动，默认模拟流（可在左侧「数据源」切到真实回放）');

    // 直达：#live / #eval / #data / #setup 进仪表盘对应页；
    //       #simple / #pro 或 ?mode=simple|pro 直接进入指定模式；
    //       其余情况停在启动页。
    const hash = (location.hash || '').replace(/^#/, '');
    let initial = 'launch';
    if (hash && $('.view[data-view="' + hash + '"]')) {
      switchView(hash);
      initial = 'pro';
    } else if (hash === 'simple' || hash === 'pro') {
      initial = hash;
    }
    try {
      const qmode = new URLSearchParams(location.search).get('mode');
      if (qmode === 'simple' || qmode === 'pro') initial = qmode;
    } catch (e) { /* 老浏览器忽略 */ }
    setMode(initial);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
