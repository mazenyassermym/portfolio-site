/* Portfolio — tiny vanilla JS: header state + accessible mobile menu. No dependencies. */
(function () {
  "use strict";

  /* ---------- header shadow on scroll ---------- */
  var header = document.querySelector(".site-header");
  if (header) {
    var onScroll = function () {
      header.classList.toggle("is-scrolled", window.scrollY > 12);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  /* ---------- mobile menu (focus moves into the menu, page behind is inert) ---------- */
  var nav = document.getElementById("site-nav");
  var menuBtn = document.querySelector(".menu-btn");
  if (nav && menuBtn) {
    var label = menuBtn.querySelector(".menu-btn-label");
    var pageRegions = [
      document.getElementById("main"),
      document.querySelector(".site-footer"),
    ].filter(Boolean);

    var setOpen = function (open, returnFocus) {
      nav.classList.toggle("is-open", open);
      menuBtn.setAttribute("aria-expanded", String(open));
      document.body.classList.toggle("nav-open", open);
      if (label) label.textContent = open ? "Close" : "Menu";
      pageRegions.forEach(function (region) {
        if (open) region.setAttribute("inert", "");
        else region.removeAttribute("inert");
      });
      if (open) {
        var first = nav.querySelector("a");
        if (first) first.focus();
      } else if (returnFocus) {
        menuBtn.focus();
      }
    };

    menuBtn.addEventListener("click", function () {
      setOpen(!nav.classList.contains("is-open"));
    });
    nav.addEventListener("click", function (event) {
      if (event.target.closest("a")) setOpen(false);
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && nav.classList.contains("is-open")) setOpen(false, true);
    });
    document.addEventListener("click", function (event) {
      if (!nav.classList.contains("is-open")) return;
      if (!event.target.closest(".site-header")) setOpen(false);
    });
    window.addEventListener("resize", function () {
      if (window.innerWidth > 860) setOpen(false);
    });
  }
})();
