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

  /* ---------- lightbox on project pages (native <dialog> = focus trap + Esc for free) ---------- */
  var lightbox = document.getElementById("lightbox");
  var shots = Array.prototype.slice.call(document.querySelectorAll("[data-lightbox]"));
  shots.sort(function (a, b) {
    return (parseInt(a.getAttribute("data-order"), 10) || 0) - (parseInt(b.getAttribute("data-order"), 10) || 0);
  });
  if (lightbox && shots.length && typeof lightbox.showModal === "function") {
    var lbImg = lightbox.querySelector(".lightbox-stage img");
    var lbCaption = lightbox.querySelector(".lightbox-caption");
    var lbCount = lightbox.querySelector(".lb-count");
    var lbPrev = lightbox.querySelector(".lb-prev");
    var lbNext = lightbox.querySelector(".lb-next");
    var current = 0;
    var two = function (n) {
      return (n < 10 ? "0" : "") + n;
    };

    if (shots.length < 2) {
      lbPrev.hidden = true;
      lbNext.hidden = true;
    }

    var show = function (index) {
      current = (index + shots.length) % shots.length;
      var trigger = shots[current];
      var caption = trigger.getAttribute("data-caption") || "";
      lbImg.src = trigger.getAttribute("data-full");
      lbImg.alt = caption;
      lbCaption.textContent = caption;
      lbCaption.hidden = !caption;
      lbCount.textContent = two(current + 1) + " / " + two(shots.length);
    };

    var openLightbox = function (index) {
      show(index);
      lightbox.showModal();
      document.body.classList.add("lightbox-open");
    };

    shots.forEach(function (trigger, index) {
      trigger.addEventListener("click", function () {
        openLightbox(index);
      });
    });
    lightbox.querySelector(".lb-close").addEventListener("click", function () {
      lightbox.close();
    });
    lbPrev.addEventListener("click", function () {
      show(current - 1);
    });
    lbNext.addEventListener("click", function () {
      show(current + 1);
    });
    lightbox.addEventListener("click", function (event) {
      if (event.target === lightbox) lightbox.close(); // clicked the dark backdrop
    });
    lightbox.addEventListener("keydown", function (event) {
      if (event.key === "ArrowLeft") {
        event.preventDefault();
        show(current - 1);
      } else if (event.key === "ArrowRight") {
        event.preventDefault();
        show(current + 1);
      }
    });
    lightbox.addEventListener("close", function () {
      document.body.classList.remove("lightbox-open");
      if (shots[current]) shots[current].focus();
    });
  }
})();
