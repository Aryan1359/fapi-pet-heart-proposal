// Colour theme picker (light blue / dark blue / dark) and the optional video embed. No libraries.
(function () {
  "use strict";
  var root = document.documentElement;
  var THEMES = ["sky", "navy", "dark"];
  var mq = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;

  // No saved choice: follow the device (dark device -> Dark, otherwise Dark blue).
  function current() {
    var t = root.getAttribute("data-theme");
    if (THEMES.indexOf(t) >= 0) return t;
    return mq && mq.matches ? "dark" : "navy";
  }
  var buttons = document.querySelectorAll("[data-set-theme]");
  function mark() {
    var cur = current();
    buttons.forEach(function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-set-theme") === cur ? "true" : "false"); });
  }
  buttons.forEach(function (b) {
    b.addEventListener("click", function () {
      var t = b.getAttribute("data-set-theme");
      root.setAttribute("data-theme", t);
      try { localStorage.setItem("theme", t); } catch (e) { /* storage blocked: theme still switches */ }
      mark();
      document.dispatchEvent(new CustomEvent("themechange"));
    });
  });
  mark();
  if (mq && mq.addEventListener) mq.addEventListener("change", mark);

  // Video: <div class="video-box" data-video-url="..."> accepts one YouTube or Google Drive link.
  var box = document.querySelector("[data-video-url]");
  if (box) {
    var url = (box.getAttribute("data-video-url") || "").trim();
    var src = null, m;
    if ((m = url.match(/(?:youtube\.com\/(?:watch\?(?:.*&)?v=|embed\/|shorts\/|live\/)|youtu\.be\/)([\w-]{11})/))) {
      src = "https://www.youtube-nocookie.com/embed/" + m[1];
    } else if ((m = url.match(/drive\.google\.com\/(?:file\/d\/|open\?id=)([\w-]+)/))) {
      src = "https://drive.google.com/file/d/" + m[1] + "/preview";
    }
    if (src) {
      var f = document.createElement("iframe");
      f.src = src; f.title = "Five-minute video pitch"; f.loading = "lazy";
      f.allow = "accelerometer; encrypted-media; gyroscope; picture-in-picture; fullscreen";
      f.allowFullscreen = true; f.referrerPolicy = "strict-origin-when-cross-origin";
      box.textContent = ""; box.appendChild(f); box.classList.add("has-video");
    } else if (url) {
      box.textContent = "";
      var a = document.createElement("a"); a.href = url; a.textContent = "Watch the video pitch"; a.rel = "noopener";
      box.appendChild(a);
    }
  }
})();
