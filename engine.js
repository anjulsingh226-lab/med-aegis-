/* Offline engine: same logic as backend (guardrails + TF-IDF + extractive answer). Runs in the browser. */
(function () {
  "use strict";
  var KB = window.KB; if (!KB) return;
  var STOP = new Set(KB.stop), QTY = /\b(how (much|many|long|often)|reading|level|limit|number|minutes|hours|percent)\b/i;
  var LISTQ = /\b(what|which) (\w+ ){0,2}(diseases?|types?|kinds?|examples?|conditions?)\b/i, LISTS = /\b(such as|including|include|includes)\b/i, CONT = /^(these|this|they|such|it)\b/i;
  var G = {}; Object.keys(KB.guard).forEach(function (k) { G[k] = KB.guard[k].map(function (p) { return new RegExp(p, "i"); }); });

  function stem(w) {
    if (w.length > 4 && /ies$/.test(w)) return w.slice(0, -3) + "y";
    if (w.length > 3 && /s$/.test(w) && !/ss$/.test(w)) w = w.slice(0, -1);
    if (w.length > 5 && /ing$/.test(w)) return w.slice(0, -3);
    if (w.length > 4 && /ed$/.test(w)) return w.slice(0, -2);
    return w;
  }
  function tokenize(t) {
    return (t.toLowerCase().match(/[a-z0-9]+/g) || []).filter(function (w) { return !STOP.has(w) && (w.length >= 2 || /^\d$/.test(w)); }).map(stem);
  }
  function sentences(t) { return t.trim().split(/(?<=[.!?])\s+/).map(function (s) { return s.trim(); }).filter(Boolean); }
  function chunkText(text) {
    var out = [], cur = "";
    sentences(text).forEach(function (s) {
      if (cur && cur.length + s.length + 1 > 700) { out.push(cur); cur = s; } else cur = (cur + " " + s).trim();
    });
    if (cur) out.push(cur); return out;
  }
  function counts(tokens) { var m = new Map(); tokens.forEach(function (t) { m.set(t, (m.get(t) || 0) + 1); }); return m; }

  var chunks = [];
  KB.docs.forEach(function (d) { chunkText(d.text).forEach(function (p) { chunks.push({ title: d.title, url: d.url, text: p }); }); });
  var cs = chunks.map(function (c) { return counts(tokenize(c.title + " " + c.text)); }), n = cs.length, df = new Map(), idf = new Map();
  cs.forEach(function (c) { c.forEach(function (_, t) { df.set(t, (df.get(t) || 0) + 1); }); });
  df.forEach(function (d, t) { idf.set(t, Math.log((1 + n) / (1 + d)) + 1); });
  function vec(c) {
    var w = new Map(), norm = 0;
    c.forEach(function (tf, t) { if (idf.has(t)) { var v = (1 + Math.log(tf)) * idf.get(t); w.set(t, v); norm += v * v; } });
    norm = Math.sqrt(norm); if (!norm) return new Map();
    w.forEach(function (v, t) { w.set(t, v / norm); }); return w;
  }
  var vecs = cs.map(vec);

  function search(q, k) {
    var qv = vec(counts(tokenize(q))); if (!qv.size) return [];
    var sc = [];
    vecs.forEach(function (v, i) { var s = 0; qv.forEach(function (w, t) { s += w * (v.get(t) || 0); }); if (s > 0) sc.push([s, i]); });
    sc.sort(function (a, b) { return b[0] - a[0] || a[1] - b[1]; });
    return sc.slice(0, k).map(function (x) { return { chunk: chunks[x[1]], score: x[0] }; });
  }
  function coverage(q, hits) {
    var qt = new Set(tokenize(q)); if (!qt.size) return 0;
    var pool = new Set(); hits.slice(0, 2).forEach(function (h) { tokenize(h.chunk.title + " " + h.chunk.text).forEach(function (t) { pool.add(t); }); });
    var c = 0; qt.forEach(function (t) { if (pool.has(t)) c++; }); return c / qt.size;
  }
  function resp(status, answer, cites) { return { status: status, answer: answer, citations: cites || [], mode: "offline", disclaimer: KB.disclaimer }; }

  function extractive(q, hits) {
    var qt = new Set(tokenize(q)), wantsNum = QTY.test(q), wantsList = LISTQ.test(q), cand = [];
    hits.slice(0, 3).forEach(function (h, i) {
      sentences(h.chunk.text).forEach(function (s, order) {
        var ov = 0; new Set(tokenize(s)).forEach(function (t) { if (qt.has(t)) ov++; });
        if (!ov) return;
        var score = ov + (wantsNum && /\d/.test(s) ? 0.5 : 0) + (wantsList && LISTS.test(s) ? 0.25 : 0);
        cand.push([score, -(i + 1), -order, i + 1, order]);
      });
    });
    if (!cand.length) return null;
    cand.sort(function (a, b) { for (var i = 0; i < 5; i++) if (a[i] !== b[i]) return b[i] - a[i]; return 0; });
    var best = cand.slice(0, 3), chosen = {};
    best.forEach(function (c) {
      chosen[c[3] + "," + c[4]] = [c[3], c[4]];
      var ss = sentences(hits[c[3] - 1].chunk.text);
      if (c[4] + 1 < ss.length && CONT.test(ss[c[4] + 1])) chosen[c[3] + "," + (c[4] + 1)] = [c[3], c[4] + 1];
    });
    var list = Object.keys(chosen).map(function (k) { return chosen[k]; }).sort(function (a, b) { return a[0] - b[0] || a[1] - b[1]; });
    var lines = [], used = [];
    list.forEach(function (p) { lines.push(sentences(hits[p[0] - 1].chunk.text)[p[1]] + " [" + p[0] + "]"); if (used.indexOf(p[0]) < 0) used.push(p[0]); });
    return { text: lines.join("\n"), used: used };
  }

  window.OfflineEngine = {
    answer: function (question) {
      question = (question || "").trim().slice(0, 500);
      if (!question) return resp("refused", "Please type a question.");
      var cats = ["injection", "emergency", "diagnosis", "treatment"];
      for (var i = 0; i < cats.length; i++) {
        if (G[cats[i]].some(function (r) { return r.test(question); })) return resp(cats[i] === "emergency" ? "emergency" : "refused", KB.messages[cats[i]]);
      }
      var hits = search(question, KB.cfg.topK);
      if (!hits.length || hits[0].score < KB.cfg.minScore || coverage(question, hits) < KB.cfg.coverageMin) return resp("not_found", KB.notFound);
      var r = extractive(question, hits); if (!r) return resp("not_found", KB.notFound);
      return resp("answered", r.text, r.used.map(function (i) { var c = hits[i - 1].chunk; return { id: i, title: c.title, url: c.url, snippet: c.text }; }));
    }
  };
})();
