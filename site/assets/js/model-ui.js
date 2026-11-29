// Interactive model page: sliders -> FapiModel.compute -> SVG bar chart + table. No libraries.
(function () {
  "use strict";
  var M = window.FapiModel;
  var form = document.getElementById("model-form");
  if (!M || !form) return;

  var svg = document.getElementById("cnr-chart");
  var tip = document.getElementById("chart-tip");
  var tbody = document.getElementById("cnr-table-body");
  var NS = "http://www.w3.org/2000/svg";
  var W = 640, H = 360, PAD = { l: 44, r: 12, t: 16, b: 52 };

  var units = { A0_MBq: " MBq", t_uptake_min: " min", T_scan_min: " min", noise_factor: "", V_roi_mL: " mL" };
  function fmtParam(k, v) { return k === "noise_factor" ? "×" + Number(v).toFixed(2) : v + units[k]; }

  function read() {
    var p = {};
    Object.keys(M.DEFAULTS).forEach(function (k) { p[k] = Number(form.elements[k].value); });
    p.mode = form.elements.mode.value;
    return p;
  }

  function el(name, attrs, text) {
    var e = document.createElementNS(NS, name);
    for (var a in attrs) e.setAttribute(a, attrs[a]);
    if (text != null) e.textContent = text;
    return e;
  }

  // Bar with a 4px rounded top, square at the baseline
  function barPath(x, y0, w, h) {
    var r = Math.min(4, h, w / 2);
    var y = y0 - h;
    return "M" + x + "," + y0 + "V" + (y + r) + "Q" + x + "," + y + " " + (x + r) + "," + y +
      "H" + (x + w - r) + "Q" + (x + w) + "," + y + " " + (x + w) + "," + (y + r) + "V" + y0 + "Z";
  }

  function draw(res, mode) {
    // Draw at the real container width (320-640 units) so text stays readable on phones
    W = Math.round(Math.max(320, Math.min(640, svg.parentNode.clientWidth || 640)));
    H = W < 480 ? 300 : 360;
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    var data = M.SCENARIOS.map(function (s) { return { s: s, v: res.CNR_SNR[mode][s.key] }; });
    var maxV = Math.max.apply(null, data.map(function (d) { return Math.max(d.v.CNR_voxel, d.v.CNR_ROI); }));
    var yMax = Math.max(10, Math.ceil(maxV / 2) * 2);
    var ih = H - PAD.t - PAD.b, iw = W - PAD.l - PAD.r;
    function y(v) { return PAD.t + ih - (Math.max(0, v) / yMax) * ih; }
    while (svg.firstChild) svg.removeChild(svg.firstChild);

    var step = yMax <= 12 ? 2 : 4;
    for (var g = 0; g <= yMax; g += step) {
      svg.appendChild(el("line", { x1: PAD.l, x2: W - PAD.r, y1: y(g), y2: y(g), "class": g === 0 ? "axis-line" : "grid-line" }));
      svg.appendChild(el("text", { x: PAD.l - 8, y: y(g) + 4, "text-anchor": "end" }, String(g)));
    }
    svg.appendChild(el("text", { x: 12, y: PAD.t + ih / 2, transform: "rotate(-90 12 " + (PAD.t + ih / 2) + ")", "text-anchor": "middle" }, "CNR"));

    var groupW = iw / data.length, bw = Math.min(44, groupW * 0.3), gap = 2;
    data.forEach(function (d, i) {
      var cx = PAD.l + groupW * (i + 0.5);
      [["voxel", d.v.CNR_voxel, cx - bw - gap / 2, "Per voxel"], ["region", d.v.CNR_ROI, cx + gap / 2, "Per region"]].forEach(function (b) {
        var h = Math.max(0, y(0) - y(b[1]));
        svg.appendChild(el("path", { d: barPath(b[2], y(0), bw, Math.max(h, 1)), "class": "bar-" + b[0] }));
        var hit = el("rect", { x: b[2] - 4, y: PAD.t, width: bw + 8, height: ih, "class": "hit", tabindex: "0",
          "aria-label": d.s.label + ", " + b[3].toLowerCase() + ": CNR " + b[1].toFixed(1) });
        var msg = d.s.label + " · " + b[3].toLowerCase() + ": CNR " + b[1].toFixed(1);
        function show() {
          var box = svg.getBoundingClientRect(), sx = box.width / W;
          tip.textContent = msg; tip.hidden = false;
          tip.style.left = ((b[2] + bw / 2) * sx) + "px"; tip.style.top = (y(b[1]) * sx) + "px";
        }
        hit.addEventListener("mouseenter", show); hit.addEventListener("focus", show);
        hit.addEventListener("mouseleave", function () { tip.hidden = true; });
        hit.addEventListener("blur", function () { tip.hidden = true; });
        svg.appendChild(hit);
      });
      var words = d.s.label.split(", ");
      if (W < 480) words = [].concat.apply([], words.map(function (t) { return t.length > 8 ? t.split(" ") : [t]; }));
      words.forEach(function (w, j) {
        svg.appendChild(el("text", { x: cx, y: y(0) + 18 + j * 15, "text-anchor": "middle", "class": "scen-label" }, w));
      });
    });

    // Rose line at CNR 5, drawn on top of the bars
    svg.appendChild(el("line", { x1: PAD.l, x2: W - PAD.r, y1: y(M.ROSE), y2: y(M.ROSE), "class": "rose" }));
    svg.appendChild(el("text", { x: W - PAD.r, y: y(M.ROSE) - 6, "text-anchor": "end", "class": "rose-label" }, "Rose limit, CNR 5"));
  }

  function table(res, mode) {
    tbody.textContent = "";
    M.SCENARIOS.forEach(function (s) {
      var v = res.CNR_SNR[mode][s.key];
      var tr = document.createElement("tr");
      [s.label, v.SUVmean_region.toFixed(2), v.contrast_SUV.toFixed(2), v.CNR_voxel.toFixed(1), v.CNR_ROI.toFixed(1),
        v.CNR_ROI >= M.ROSE ? "yes" : "no"].forEach(function (c, i) {
        var td = document.createElement(i ? "td" : "th");
        if (!i) td.scope = "row"; else td.className = "num";
        td.textContent = c; tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
  }

  function update() {
    var p = read();
    Object.keys(M.DEFAULTS).forEach(function (k) {
      var o = document.getElementById("out-" + k);
      if (o) o.textContent = fmtParam(k, p[k]);
    });
    var res = M.compute(p);
    draw(res, p.mode);
    table(res, p.mode);
    document.getElementById("stat-activity").textContent = res.activity_at_scan_MBq.toFixed(1) + " MBq";
    document.getElementById("stat-cv").textContent = (res.CV_voxel[p.mode] * p.noise_factor * 100).toFixed(1) + " %";
    document.getElementById("stat-neff").textContent = res.n_eff.toFixed(1);
    document.getElementById("mode-name").textContent = p.mode === "nongated" ? "non-gated image" : "gated, motion-corrected image";
  }

  var lastW = 0, timer = null;
  window.addEventListener("resize", function () {
    clearTimeout(timer);
    timer = setTimeout(function () {
      var w = svg.parentNode.clientWidth;
      if (Math.abs(w - lastW) > 8) { lastW = w; update(); }
    }, 120);
  });
  form.addEventListener("input", update);
  form.addEventListener("change", update);
  form.addEventListener("submit", function (e) { e.preventDefault(); });
  document.getElementById("reset").addEventListener("click", function () {
    Object.keys(M.DEFAULTS).forEach(function (k) { form.elements[k].value = M.DEFAULTS[k]; });
    form.elements.mode.value = "nongated";
    update();
  });
  update();
})();
