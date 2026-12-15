/* The Von Terra Project: nav + accordion behavior */
(function () {
  "use strict";

  var MOBILE = "(max-width: 768px)";
  function isMobile() { return window.matchMedia(MOBILE).matches; }

  // Mobile hamburger
  var toggle = document.querySelector(".nav-toggle");
  var nav = document.querySelector(".site-nav");
  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  var dropdowns = Array.prototype.slice.call(document.querySelectorAll(".dropdown"));

  function setOpen(dd, open) {
    dd.classList.toggle("open", open);
    var trigger = dd.querySelector("a.nav-link");
    if (trigger) trigger.setAttribute("aria-expanded", open ? "true" : "false");
  }

  function closeAll(except) {
    dropdowns.forEach(function (dd) { if (dd !== except) setOpen(dd, false); });
  }

  dropdowns.forEach(function (dd) {
    var trigger = dd.querySelector("a.nav-link");
    if (!trigger) return;

    // On mobile the first tap opens the submenu rather than navigating. The hub page stays
    // reachable because it is also the first link inside the submenu. Without that it was
    // unreachable on touch entirely.
    trigger.addEventListener("click", function (e) {
      if (isMobile()) {
        e.preventDefault();
        var open = !dd.classList.contains("open");
        closeAll(dd);
        setOpen(dd, open);
        // Drop focus when collapsing. Browsers differ on whether tapping an
        // anchor focuses it, and on those that do, a lingering focus ring on a
        // now-collapsed trigger reads as though the menu is still active.
        if (!open && typeof trigger.blur === "function") trigger.blur();
      }
      // Desktop: let the click through to the hub page.
    });

    // Keyboard affordance for pointer-less desktop use: the CSS opens the menu on
    // :focus-within, so this only keeps aria-expanded truthful and lets Escape dismiss.
    //
    // Both handlers are desktop-only on purpose. On touch, some browsers focus the
    // anchor *after* the click, so a mobile focusin would re-add `open` immediately
    // after the tap that removed it and the menu could never be collapsed. On mobile
    // `open` is set by the tap handler above and nothing else may touch it.
    dd.addEventListener("focusin", function () {
      if (!isMobile()) setOpen(dd, true);
    });
    dd.addEventListener("focusout", function () {
      if (isMobile()) return;
      // Defer: focusout fires before focusin on the next element.
      window.setTimeout(function () {
        if (!dd.contains(document.activeElement)) setOpen(dd, false);
      }, 0);
    });
    // Leaving the menu (pointer or focus) ends a dismissal, so it opens normally next time.
    dd.addEventListener("mouseleave", function () { dd.classList.remove("dismissed"); });
    dd.addEventListener("focusout", function () {
      window.setTimeout(function () {
        if (!dd.contains(document.activeElement)) dd.classList.remove("dismissed");
      }, 0);
    });
  });

  // WCAG 1.4.13: a menu shown on hover or focus must close on Escape without the pointer or
  // focus having to move. CSS shows the menu on :hover and :focus-within, which removing `open`
  // alone cannot override, so `dismissed` hides it until the pointer or focus leaves.
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    dropdowns.forEach(function (dd) {
      var shown = dd.classList.contains("open") || dd.matches(":hover") || dd.contains(document.activeElement);
      if (!shown) return;
      setOpen(dd, false);
      if (!isMobile()) dd.classList.add("dismissed");
      var trigger = dd.querySelector("a.nav-link");
      if (trigger && dd.contains(document.activeElement)) trigger.focus();
    });
  });

  // Close open dropdowns when clicking outside. Applies on touch as well as desktop,
  // previously this bailed out on mobile, so a tapped-open menu stayed open indefinitely.
  document.addEventListener("click", function (e) {
    if (!e.target.closest(".dropdown")) closeAll(null);
  });

  // Donate chooser: one Donate button. Without script it gives once; with script the donor picks
  // where the gift goes, once or monthly, and a monthly amount, and the button follows the choice.
  document.querySelectorAll(".give-form").forEach(function (form) {
    var go = form.querySelector(".give-go");
    if (!go) return;
    var controls = form.querySelector(".give-controls");
    var select = form.querySelector(".give-select");
    var amounts = form.querySelector(".give-amounts");
    var note = form.querySelector(".give-note");
    var plain = go.textContent;
    if (controls) controls.hidden = false;
    function picked(name) {
      var el = form.querySelector('input[name="' + name + '"]:checked');
      return el ? el.value : "";
    }
    function update() {
      var src = select ? select.options[select.selectedIndex] : form;
      var monthly = picked("give-freq") === "monthly";
      var amount = picked("give-amount");
      var href = src.getAttribute(monthly ? "data-" + amount : "data-once");
      if (amounts) amounts.hidden = !monthly;
      if (note) note.hidden = monthly;
      if (!href) return;
      go.href = href;
      var text = monthly ? "Donate $" + amount.slice(1) + " a month" : plain;
      go.textContent = text;
      go.setAttribute("aria-label", (monthly ? text : "Donate once") + " to " +
        src.getAttribute("data-name") + ", on Stripe (opens in a new tab)");
    }
    form.addEventListener("change", update);
    form.addEventListener("submit", function (e) { e.preventDefault(); });
    update();
  });

  // FAQ accordion
  document.querySelectorAll(".accordion-q").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var item = btn.closest(".accordion-item");
      var open = item.classList.toggle("open");
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    });
  });
})();
