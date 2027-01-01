"""Visual + functional QA with Playwright (uses the locally installed Edge)."""
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parent.parent
PUB = ROOT / "public"
SHOTS = ROOT / "src" / "shots"
SHOTS.mkdir(parents=True, exist_ok=True)

class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

_handler = functools.partial(_Quiet, directory=str(PUB))
_server = ThreadingHTTPServer(("127.0.0.1", 8765), _handler)
threading.Thread(target=_server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:8765"

import re as _re
PROJECT_SLUGS = sorted(_re.sub(r"^\d+[-_]", "", f.stem) for f in (ROOT / "content" / "projects").glob("*.json"))
FIRST_PROJECT = PROJECT_SLUGS[0]

SCROLL_JS = """
async () => {
  const step = 400;
  for (let y = 0; y <= document.body.scrollHeight; y += step) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 110)); }
  window.scrollTo(0, document.body.scrollHeight);
  await new Promise(r => setTimeout(r, 900));
  window.scrollTo(0, 0);
  await new Promise(r => setTimeout(r, 400));
}
"""

OVERFLOW_JS = """
() => {
  const vw = document.documentElement.clientWidth;
  const bad = [];
  const els = document.querySelectorAll('body *');
  for (const el of els) {
    const cs = getComputedStyle(el);
    if (cs.position === 'fixed' || cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    if (r.right > vw + 1 || r.left < -1) {
      let clipped = false;
      for (let p = el.parentElement; p; p = p.parentElement) {
        const pcs = getComputedStyle(p);
        if (pcs.overflowX === 'hidden' || pcs.overflowX === 'clip') { clipped = true; break; }
      }
      if (!clipped) bad.push(el.tagName.toLowerCase() + '.' + (el.className || '').toString().split(' ')[0] + ' L' + Math.round(r.left) + ' R' + Math.round(r.right));
    }
  }
  return { vw, sw: document.documentElement.scrollWidth, bad: bad.slice(0, 8) };
}
"""


def guard(context):
    """QA only: block third-party requests (Vimeo/YouTube embeds) so checks never wait on them."""
    def _route(route):
        url = route.request.url
        if url.startswith(BASE) or url.startswith("data:") or url.startswith("about:"):
            route.continue_()
        else:
            route.abort()
    context.route("**/*", _route)


def main():
    issues = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge")
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        guard(ctx)
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(("console:" + m.type, m.text)) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(("pageerror", str(e))))
        failed = []
        def _track_failure(r):
            if not r.url.startswith(BASE):
                return  # third-party embeds are blocked on purpose
            failure = r.failure or ""
            if "ERR_ABORTED" in failure and _re.search(r"\.(mp4|webm|mov)(\?|$)", r.url):
                return  # browser cancels media range requests when it navigates away — not a site error
            failed.append((r.url, failure))
        page.on("requestfailed", _track_failure)

        # ---- home desktop -------------------------------------------------
        page.goto(BASE + "/index.html", wait_until="networkidle")
        page.wait_for_timeout(500)
        info = page.evaluate(OVERFLOW_JS)
        print("home 1440 overflow:", info)
        if info["bad"]:
            issues.append(("home1440", info["bad"]))
        page.screenshot(path=str(SHOTS / "d-home-full.png"), full_page=True)


        # ---- work section screenshot ---------------------------------------
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(400)
        page.screenshot(path=str(SHOTS / "d-home-work.png"))
        page.locator("#about").scroll_into_view_if_needed()
        page.wait_for_timeout(600)
        page.screenshot(path=str(SHOTS / "d-home-about.png"))
        page.locator("#contact").scroll_into_view_if_needed()
        page.wait_for_timeout(600)
        page.screenshot(path=str(SHOTS / "d-home-contact.png"))

        # ---- project page ---------------------------------------------------
        page.goto(BASE + f"/work/{FIRST_PROJECT}.html", wait_until="networkidle")
        page.wait_for_timeout(400)
        page.evaluate(SCROLL_JS)
        info = page.evaluate(OVERFLOW_JS)
        print("project 1440 overflow:", info)
        if info["bad"]:
            issues.append(("project1440", info["bad"]))
        page.screenshot(path=str(SHOTS / "d-project-full.png"), full_page=True)

        # ---- lightbox: open hero, arrow to next, Esc closes, focus returns ----
        page.locator("[data-lightbox]").first.click()
        page.wait_for_timeout(450)
        lb_open = page.evaluate("(() => { const d = document.getElementById('lightbox'); return !!d && d.open; })()")
        lb_count1 = page.text_content("#lightbox .lb-count")
        lb_src1 = page.get_attribute("#lightbox .lightbox-stage img", "src")
        page.screenshot(path=str(SHOTS / "d-project-lightbox.png"))
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(300)
        lb_count2 = page.text_content("#lightbox .lb-count")
        lb_src2 = page.get_attribute("#lightbox .lightbox-stage img", "src")
        page.keyboard.press("Escape")
        page.wait_for_timeout(350)
        lb_closed = page.evaluate("!document.getElementById('lightbox').open")
        lb_focus = page.evaluate("document.activeElement && document.activeElement.hasAttribute('data-lightbox')")
        print("lightbox:", {"opened": lb_open, "count1": lb_count1, "count2": lb_count2, "changed": lb_src1 != lb_src2, "closed": lb_closed, "focus_back": lb_focus})
        if not (lb_open and lb_count1 != lb_count2 and lb_src1 != lb_src2 and lb_closed and lb_focus):
            issues.append(("lightbox", lb_open, lb_count1, lb_count2, lb_src1 != lb_src2, lb_closed, lb_focus))
        # broken images?
        broken = page.evaluate("""() => [...document.images].filter(i => i.getAttribute('src') && (!i.complete || i.naturalWidth === 0)).map(i => i.getAttribute('src'))""")
        print("project broken images:", broken)
        if broken:
            issues.append(("broken project imgs", broken))

        # ---- all pages: links + broken images -------------------------------
        for slug in PROJECT_SLUGS:
            page.goto(BASE + f"/work/{slug}.html", wait_until="networkidle")
            page.wait_for_timeout(300)
            page.evaluate(SCROLL_JS)
            b = page.evaluate("""() => [...document.images].filter(i => i.getAttribute('src') && (!i.complete || i.naturalWidth === 0)).map(i => i.getAttribute('src'))""")
            nxt = page.get_attribute(".project-next a", "href")
            ok = (PUB / "work" / nxt).exists()
            print(f"{slug}: broken={b} next={nxt} exists={ok}")
            if b or not ok:
                issues.append((slug, b, nxt, ok))
        # home broken images after scroll through whole page
        page.goto(BASE + "/index.html", wait_until="networkidle")
        h = 0
        while h < page.evaluate("document.body.scrollHeight"):
            page.mouse.wheel(0, 700)
            page.wait_for_timeout(120)
            h += 600
        page.wait_for_timeout(800)
        b = page.evaluate("""() => [...document.images].filter(i => i.getAttribute('src') && (!i.complete || i.naturalWidth === 0)).map(i => i.getAttribute('src'))""")
        print("home broken images after scroll:", b)
        if b:
            issues.append(("home broken", b))

        # ---- responsive overflow checks -------------------------------------
        for w in [1920, 1440, 1280, 1024, 900, 768, 600, 430, 390, 360, 320]:
            rctx = browser.new_context(viewport={"width": w, "height": 900}, device_scale_factor=1)
            guard(rctx)
            p = rctx.new_page()
            p.goto(BASE + "/index.html", wait_until="networkidle")
            p.wait_for_timeout(250)
            info = p.evaluate(OVERFLOW_JS)
            flag = ""
            if info["bad"] or info["sw"] > info["vw"] + 1:
                flag = "  <-- ISSUE"
                issues.append((f"home@{w}", info))
            print(f"home@{w}: vw={info['vw']} sw={info['sw']}{flag} bad={info['bad']}")
            p.context.close()

        # ---- mobile screenshots ---------------------------------------------
        m = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        guard(m)
        mp = m.new_page()
        mp.goto(BASE + "/index.html", wait_until="networkidle")
        mp.wait_for_timeout(600)
        mp.screenshot(path=str(SHOTS / "m-home-hero.png"))
        mp.screenshot(path=str(SHOTS / "m-home-full.png"), full_page=True)
        mp.click(".menu-btn")
        mp.wait_for_timeout(400)
        mp.screenshot(path=str(SHOTS / "m-menu-open.png"))
        expanded = mp.get_attribute(".menu-btn", "aria-expanded")
        print("mobile menu expanded:", expanded)
        if expanded != "true":
            issues.append(("mobile menu", expanded))
        mp.click('.site-nav a[href="#work"]')
        mp.wait_for_timeout(900)
        mp.screenshot(path=str(SHOTS / "m-work.png"))
        mp.goto(BASE + "/work/halcyon-buds.html", wait_until="networkidle")
        mp.wait_for_timeout(500)
        mp.screenshot(path=str(SHOTS / "m-project-full.png"), full_page=True)
        mp.context.close()

        print("console/page errors:", errors)
        print("failed requests:", failed)
        if errors or failed:
            issues.append(("errors", errors, failed))
        browser.close()

    print("\nISSUES:", len(issues))
    for i in issues:
        print("  -", i)


if __name__ == "__main__":
    main()
