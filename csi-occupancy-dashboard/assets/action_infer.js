/*!
 * action_infer.js - browser-side action forest for the three uploaded classes.
 *
 * Input windows are the same 2 s amplitude windows used by infer.js, and the
 * 256-d feature recipe is shared through CSIInfer.extractFeatures.  Each tree
 * leaf stores the full class-probability vector, so the forest can answer
 * clap / wave / type without a backend.
 *
 * Low-confidence windows are reported as "unknown"; the dashboard keeps the
 * occupancy state from the separate binary model.
 */
(function (global) {
  'use strict';

  var MIN_CONF = 0.55;
  var MIN_MARGIN = 0.15;
  var EPS = 1e-12;
  var SC = 64;

  var model = null;
  var meta = null;
  var initError = null;

  function attach(obj) {
    if (!obj || !obj.trees || !obj.meta) {
      initError = '动作模型缺少 trees / meta';
      return false;
    }
    if (obj.meta.format !== 'csi-action-forest/v1') {
      initError = '不支持的动作模型格式：' + obj.meta.format;
      return false;
    }
    if (!Array.isArray(obj.meta.classes) || !obj.meta.classes.length) {
      initError = '动作模型缺少 classes';
      return false;
    }
    if (obj.meta.n_features !== SC * 4) {
      initError = '动作特征维度异常：期望 ' + (SC * 4) + '，实际 ' + obj.meta.n_features;
      return false;
    }
    model = obj;
    meta = obj.meta;
    initError = null;
    return true;
  }

  function load(url) {
    if (global.CSI_ACTION_MODEL) return Promise.resolve(attach(global.CSI_ACTION_MODEL));
    return fetch(url || 'assets/action_model.json')
      .then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.json();
      })
      .then(function (obj) { return attach(obj); })
      .catch(function (e) { initError = String(e && e.message || e); return false; });
  }

  function predictProbs(frames) {
    if (!model) throw new Error(initError || '动作模型未加载');
    if (!global.CSIInfer || !global.CSIInfer.extractFeatures) {
      throw new Error('infer.js 未加载');
    }
    var x = global.CSIInfer.extractFeatures(frames);
    var n = meta.classes.length;
    var acc = new Float64Array(n);
    var trees = model.trees;
    for (var k = 0; k < trees.length; k++) {
      var tr = trees[k];
      var L = tr.left, R = tr.right, F = tr.f, T = tr.t, P = tr.p;
      var i = 0;
      while (L[i] !== -1) i = x[F[i]] <= T[i] ? L[i] : R[i];
      var p = P[i];
      for (var c = 0; c < n; c++) acc[c] += p[c];
    }
    var total = 0;
    for (c = 0; c < n; c++) total += acc[c];
    var out = new Array(n);
    for (c = 0; c < n; c++) out[c] = total > EPS ? acc[c] / total : 0;
    return out;
  }

  function predictDetail(frames) {
    var probs = predictProbs(frames);
    var order = meta.classes.map(function (id, i) { return [id, probs[i]]; });
    order.sort(function (a, b) { return b[1] - a[1]; });
    var top = order[0] || ['unknown', 0];
    var second = order[1] || ['', 0];
    var confidence = top[1];
    var margin = top[1] - second[1];
    return {
      action: (confidence >= MIN_CONF && margin >= MIN_MARGIN) ? top[0] : 'unknown',
      probs: probs,
      confidence: confidence,
      margin: margin,
      classes: meta.classes.slice()
    };
  }

  function probsObject(probs) {
    var out = {};
    if (!probs || !meta) return out;
    for (var i = 0; i < meta.classes.length; i++) out[meta.classes[i]] = probs[i] || 0;
    return out;
  }

  function selfTest(parity) {
    if (!model) return { ok: false, error: initError || '动作模型未加载' };
    var samples = (parity && parity.samples) || [];
    if (!samples.length) return { ok: false, error: '动作对拍集为空' };
    var maxDiff = 0;
    var wrong = 0;
    for (var i = 0; i < samples.length; i++) {
      var got = predictProbs(samples[i].amp);
      var ref = samples[i].probs || [];
      for (var c = 0; c < got.length; c++) {
        var d = Math.abs(got[c] - (ref[c] || 0));
        if (d > maxDiff) maxDiff = d;
      }
      if (samples[i].label && predictDetail(samples[i].amp).action !== samples[i].label) wrong++;
    }
    return {
      ok: maxDiff < 1e-6,
      samples: samples.length,
      maxProbDiff: maxDiff,
      labelMismatches: wrong
    };
  }

  var api = {
    attach: attach,
    load: load,
    predictProbs: predictProbs,
    predictDetail: predictDetail,
    probsObject: probsObject,
    selfTest: selfTest,
    thresholds: { confidence: MIN_CONF, margin: MIN_MARGIN },
    get ready() { return !!model; },
    get meta() { return meta; },
    get classes() { return meta ? meta.classes.slice() : []; },
    get error() { return initError; }
  };

  if (global.CSI_ACTION_MODEL) attach(global.CSI_ACTION_MODEL);
  global.CSIAction = api;
})(window);
