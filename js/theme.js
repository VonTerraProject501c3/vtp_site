/* The Von Terra Project: light and dark theme.
 *
 * Loaded in <head>, BEFORE the stylesheet and without defer, so data-theme is on <html> before
 * the first paint and a reader who chose light never sees a flash of dark.
 *
 * Which theme: the reader's own choice if they have pressed the switch (kept in localStorage),
 * otherwise their device setting, followed live if they change it. Without JavaScript nothing
 * sets data-theme, the page stays in the dark brand default and the switch stays hidden.
 */
(function () {
  "use strict";

  var KEY = "vtp-theme";
  var root = document.documentElement;
  var mq = window.matchMedia ? window.matchMedia("(prefers-color-scheme: light)") : null;

  function stored() {
    try {
      var v = window.localStorage.getItem(KEY);
      return v === "light" || v === "dark" ? v : null;
    } catch (e) { return null; }   // storage blocked: fall back to the device setting
  }
  function device() { return mq && mq.matches ? "light" : "dark"; }

  function sync() {
    var dark = root.getAttribute("data-theme") !== "light";
    var buttons = document.querySelectorAll(".theme-toggle");
    for (var i = 0; i < buttons.length; i++) {
      buttons[i].setAttribute("aria-pressed", dark ? "true" : "false");
    }
  }
  function apply(theme) {
    root.setAttribute("data-theme", theme);
    sync();
  }

  apply(stored() || device());

  if (mq) {
    var follow = function () { if (!stored()) apply(device()); };
    if (mq.addEventListener) mq.addEventListener("change", follow);
    else if (mq.addListener) mq.addListener(follow);
  }

  // The button is in the shared header, which does not exist yet while <head> runs.
  document.addEventListener("DOMContentLoaded", sync);
  document.addEventListener("click", function (e) {
    var btn = e.target && e.target.closest ? e.target.closest(".theme-toggle") : null;
    if (!btn) return;
    var next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
    try { window.localStorage.setItem(KEY, next); } catch (err) { /* applies for this page only */ }
    apply(next);
  });
})();
