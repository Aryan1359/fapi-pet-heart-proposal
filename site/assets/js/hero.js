/* Home-page illustration: the standard 17-segment heart map (AHA bullseye) painted with
   published TBRmax values (Barton et al., JACC 2025) on a typical anterior infarct pattern.
   It is an illustration, not patient data. Values match FIXED.TBRmax in model.js. */
(function () {
  "use strict";
  var svg = document.getElementById("bullseye");
  if (!svg) return;
  var NS = "http://www.w3.org/2000/svg";
  var C = 180, R = 170;
  var RINGS = { apex: [0, 0.2], apical: [0.2, 0.45], mid: [0.45, 0.72], basal: [0.72, 1] };
  // heat scale comes from the CSS tokens --heat-0 ... --heat-5 (one place to change colours)
  var css = getComputedStyle(document.documentElement);
  var HEAT = [0, 1, 2, 3, 4, 5].map(function (i) { return css.getPropertyValue("--heat-" + i).trim() || "#888888"; });
  var INFARCT = [7, 8, 13, 14, 17], BORDER = [1, 2, 9, 12, 15, 16];
  var STATES = {
    w1: { infarct: 4.0, border: 3.3 },
    w12: { infarct: 2.7, border: null },
    chronic: { infarct: 1.7, border: null }
  };
  var REMOTE = 1.0;

  function hex(h) { return [1, 3, 5].map(function (i) { return parseInt(h.substr(i, 2), 16); }); }
  function colour(tbr) {
    var t = Math.max(0, Math.min(1, (tbr - 1) / 3)) * (HEAT.length - 1);
    var i = Math.min(HEAT.length - 2, Math.floor(t)), f = t - i;
    var a = hex(HEAT[i]), b = hex(HEAT[i + 1]);
    return "rgb(" + a.map(function (v, k) { return Math.round(v + (b[k] - v) * f); }).join(",") + ")";
  }
  function pt(r, deg) {
    var a = deg * Math.PI / 180;
    return (C + r * Math.cos(a)).toFixed(2) + " " + (C - r * Math.sin(a)).toFixed(2);
  }
  function sector(ring, from, to) {
    var r0 = RINGS[ring][0] * R, r1 = RINGS[ring][1] * R, big = to - from > 180 ? 1 : 0;
    return "M" + pt(r1, from) + "A" + r1 + " " + r1 + " 0 " + big + " 0 " + pt(r1, to) +
      "L" + pt(r0, to) + "A" + r0 + " " + r0 + " 0 " + big + " 1 " + pt(r0, from) + "Z";
  }
  function el(name, attrs) {
    var e = document.createElementNS(NS, name);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    return e;
  }

  // hatch pattern for "no published value"
  var defs = el("defs", {});
  var pat = el("pattern", { id: "nodata", width: 8, height: 8, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" });
  pat.appendChild(el("rect", { width: 8, height: 8, fill: HEAT[0] }));
  pat.appendChild(el("line", { x1: 0, y1: 0, x2: 0, y2: 8, stroke: "rgba(255,255,255,.38)", "stroke-width": 2.5 }));
  defs.appendChild(pat);
  svg.appendChild(defs);

  // segment list: [number, ring, from, to] in degrees (0 = right, counter-clockwise; anterior at the top, septum left)
  var segs = [];
  for (var i = 0; i < 6; i++) {
    segs.push([1 + i, "basal", 60 + 60 * i, 120 + 60 * i]);
    segs.push([7 + i, "mid", 60 + 60 * i, 120 + 60 * i]);
  }
  for (var j = 0; j < 4; j++) segs.push([13 + j, "apical", 45 + 90 * j, 135 + 90 * j]);

  var paths = [];
  segs.forEach(function (s, n) {
    var p = el("path", { d: sector(s[1], s[2], s[3]) });
    p.style.setProperty("--i", n);
    p.appendChild(el("title", {}));
    svg.appendChild(p);
    paths.push({ num: s[0], node: p });
  });
  var apex = el("circle", { cx: C, cy: C, r: RINGS.apex[1] * R });
  apex.style.setProperty("--i", segs.length);
  apex.appendChild(el("title", {}));
  svg.appendChild(apex);
  paths.push({ num: 17, node: apex });

  // orientation labels
  [["Anterior", C, 4], ["Inferior", C, 365]].forEach(function (l) {
    var t = el("text", { x: l[1], y: l[2], "text-anchor": "middle", "font-size": 11 });
    t.textContent = l[0];
    svg.appendChild(t);
  });
  svg.setAttribute("viewBox", "0 -10 360 380");

  var readInf = document.getElementById("r-inf"), readBz = document.getElementById("r-bz");
  function show(key) {
    var s = STATES[key];
    paths.forEach(function (p) {
      var zone, v;
      if (INFARCT.indexOf(p.num) >= 0) { zone = "infarct zone"; v = s.infarct; }
      else if (BORDER.indexOf(p.num) >= 0) { zone = "border zone"; v = s.border; }
      else { zone = "remote muscle"; v = REMOTE; }
      p.node.style.fill = v === null ? "url(#nodata)" : colour(v);
      p.node.firstChild.textContent = "Segment " + p.num + ", " + zone + ": " +
        (v === null ? "no published value" : "TBRmax " + v.toFixed(1));
    });
    readInf.textContent = s.infarct.toFixed(1);
    readBz.textContent = s.border === null ? "n/a" : s.border.toFixed(1);
    document.querySelectorAll(".seg-toggle button").forEach(function (b) {
      b.setAttribute("aria-pressed", b.getAttribute("data-state") === key ? "true" : "false");
    });
  }
  document.querySelectorAll(".seg-toggle button").forEach(function (b) {
    b.addEventListener("click", function () { show(b.getAttribute("data-state")); });
  });
  show("w1");
  svg.classList.add("intro");
  setTimeout(function () { svg.classList.remove("intro"); }, 1600);
})();
