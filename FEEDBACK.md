# Feedback round — 29 Dec 2026

Reviewed the live local build (`http://127.0.0.1:8000`, read-only) at 1920 / 1440 / 768 / 390 px, home + 3 project pages + 404, plus `build.py`, `style.css`, `main.js`, `content/`, `.pages.yml` and `README.md`. Fresh screenshots are in `src/shots/fb-*.png`.

## Applied right after this round (29 Dec 2026)

- Project cover + gallery images now use one ratio everywhere: **4:3** (no more 16:9 crop on desktop, no mismatch with mobile / CMS label).
- Mobile menu: button moved before the nav, opening moves focus into the menu, `main`/footer become `inert` while it is open, Escape closes and returns focus to the button, outside click closes. Availability chip is now a link to Contact.
- Accessibility: home now has a real `<h1>` (the premise) and cards use `<h2>`; grey tokens raised (`--paper-50`, `--ink-55` 0.64, `--accent-deep` #bd3410); micro-captions 10px → 11px; card cover `alt=""`; first two covers load eager (`fetchpriority=high` on the first).
- Social/SEO: `content/site.json` has a new `url` field — when filled, `og:image`, `og:url` and `<link rel="canonical">` become absolute; `twitter:title/description/image` added. **Still to do by owner: set it after deploying.**
- Dead 99 KB italic font removed; contact heading keeps spaces/newlines for copy & screen readers; `.pages.yml`: rename allowed on create (`field: true`), `url` field added, `coverAlt` + gallery `alt` required; README rewritten around `content/` + Pages CMS + Cloudflare Pages; stale screenshots removed and regenerated.
- Not done yet (next round): motion/video embed, image optimisation pipeline (WebP/srcset), optional case-study fields, JSON-LD/sitemap, tool-icon consistency, menu "Close" icon.

## Verdict

This already looks like a real studio portfolio: restrained, confident, and the work is front and centre — not a template. The core flow (premise → grid → case pages → About → Contact) works and the placeholder content is good scaffolding. Before showing it to a client, fix the project-image crop mismatch, the CMS/deployment wiring (as documented, Pages CMS edits would never reach the live site), the relative `og:image`, the mobile-menu keyboard bug and the low-contrast grey captions — and decide how motion work will actually be shown.

## What works

- **Art direction is coherent.** Ink/bone/vermilion, expanded Archivo caps against JetBrains Mono micro-labels, one accent moment per view. The paper-coloured About band breaks the dark rhythm nicely, and the premise + full first row of work fit inside 1440×900 (cards end at y=883) and 1920×1080.
- **Project pages are the strongest screen.** Huge caps title, meta table, overview, gallery and an oversized "next project" link — it reads like a real case study and is consistent across all six.
- **Captions over the gradient hold up.** Measured worst case on the lightest cover (Verve Sparkling): 6.8:1 for the subtitle and 9.1:1 for the title. Legible without boxes; no change needed.
- **Lean, careful front end.** 22 KB CSS + 1.4 KB JS + 2 self-hosted woff2, no dependencies; skip link; clearly visible focus ring on cards; `prefers-reduced-motion` respected; nav anchors land correctly beneath the fixed header; no horizontal overflow at 320–1920; meta rows hide when empty; explicit image dimensions prevent layout shift.
- **`content/` + `.pages.yml` map cleanly to the build.** Every field `build.py` reads exists in the CMS config, YAML parses, and JSON errors are reported with line/column.

## High impact (fix before sharing the site)

1. **Project images are cropped 16:9 on desktop but 4:3 on mobile — and the CMS label promises 4:3.**
   - *Where:* `assets/css/style.css` `.project-cover img` (L734) and `.g-item img` (L802) vs the ≤560 px override (L1030); `build.py` L349–355 / L372–374; `.pages.yml` L64 ("Cover image (4:3 — shown on the card and top of the project page)").
   - *Why:* all shipped images are 1600×1200 (4:3); on desktop the project cover and every gallery image render 1319×742 (1.78) with `object-fit: cover`, cutting 25 % off the top and bottom. The same render is framed differently on phone vs laptop — fatal for product renders composed tight.
   - *Fix:* pick one ratio. Simplest: make `.project-cover img` and `.g-item img` `aspect-ratio: 4 / 3` at all widths (matches cards, mobile and the current files; drop the ≤560 override). If you prefer 16:9, export/upload at 16:9 everywhere and update the README + CMS label + placeholder generator. For true mixed ratios, make gallery items optional `width`/`height` in JSON and let the image keep its natural ratio.

2. **Deployment and Pages CMS contradict each other: CMS edits would not appear on the live site.**
   - *Where:* `README.md` §4 and §6 vs `.gitignore` (`public/` ignored, "Cloudflare Pages / Netlify rebuild it from source") vs `.pages.yml`; there is no build config or Action in the repo and no `.git` yet.
   - *Why:* Pages CMS commits to `content/*.json`; the site only changes when `python build.py` runs afterwards. README's fast paths ("Upload assets" drag-and-drop of `public/`; GitHub Pages "Deploy from branch → root" with the contents of `public/`) either bypass the repo (CMS is useless) or can never work because `public/` is gitignored.
   - *Fix:* commit to one pipeline and document only that: GitHub repo → Cloudflare Pages (or Netlify) connected to the repo, build command `python build.py`, output directory `public`. Pages CMS then edits `content/`, the host rebuilds. Add `netlify.toml`/`wrangler.toml` or at least the exact host settings; keep drag-and-drop as a clearly labelled "no-CMS fallback". Note GitHub Pages would need a GitHub Actions workflow instead.

3. **`README.md` is stale — it's the owner's only manual.**
   - *Where:* L4 ("one editable data file"), L12 ("frosted-glass bar with title, subtitle and year" — no longer exists; captions are plain text over a gradient, no year, no frosted bar), L19 ("three files you will replace" — none listed), L26–46 tree (missing `content/`, `.pages.yml`, `serve.py`), L67–127 (all editing steps say `content.json`, `"slug"` field, copy a project object), L179–183 (§6 offers Pages CMS as an "optional next step" though it's already configured).
   - *Fix:* rewrite §1/§3 around `content/*.json` + `python build.py` (or the CMS), replace §6 with "Editing via Pages CMS", fix the tree. Also: stale screenshots in `src/shots` (`check-1920.png`, `d-home-filter-packaging.png`, `m-home-hero/full.png`, `m-menu-open.png`, `m-work.png`, `m-project-full.png`) show an older design (category badges, filter, year under cards) and `src/qa.py` still queries removed `.hero-line`/`.hero-title` — regenerate and delete so nobody reviews the wrong UI.

4. **Social shares will arrive without an image, and pages have no canonical URL.**
   - *Where:* `src/templates/head.html`; `build.py` `page_shell` L116 (`"og_image": rel + site["ogImage"]`).
   - *Why:* `og:image` is emitted as `assets/img/og.jpg` / `../assets/img/og.jpg`. LinkedIn, WhatsApp, X and Facebook need absolute URLs; relative ones are ignored. This is how most 3D clients will first see the link.
   - *Fix:* add `url` (e.g. `https://yourname.com`) to `content/site.json` (and `.pages.yml`), build `og:image` as `{url}/{ogImage}` (strip leading slash), add `og:url`, `<link rel="canonical">`, `twitter:title`/`twitter:description`. Optional: per-project `ogImage` so shared case studies show that render instead of the generic card.

5. **Mobile menu: keyboard focus escapes behind the open overlay.**
   - *Where:* `src/templates/header.html` (`<nav>` comes before `.menu-btn` in the DOM); `assets/js/main.js` L15–38.
   - *Why:* measured: open menu at 390 px, press Tab → focus goes from the button into `<main>` (card links) that sit under the overlay; menu links are only reachable with Shift+Tab. Keyboard/switch users can't operate the menu.
   - *Fix:* on open, move focus to the first nav link and trap Tab inside nav + button (or set `inert` on `main` and `footer` while `body.nav-open`), restore focus to the button on close. Moving `<nav>` after `<button>` in `header.html` simplifies the order. A backdrop/outside-click close is worth adding at the same time.

6. **Several grey texts fail WCAG AA, and 10 px captions are too small on phones.**
   - *Where / measured on `#0d0d0b` and `#f1ede4`:* `--paper-35` = **2.88:1** → `.work-note` (barely visible under the grid), `.footer-note`; `--ink-55` = **4.26:1** → `.caps p`, `.about-caption`, `.stat-label`, `.about .label`; `--accent-deep #c93a12` on paper = **4.39:1** → `.cap-num`. Also `10px` in `.g-item figcaption`, `.project-meta dt`, `.footer-inner` — real captions on a portfolio.
   - *Fix:* `--paper-35` → use `--paper-50` (4.73:1) or a new `--paper-60` (≈6.4:1) for `.work-note`/`.footer-note`; raise `--ink-55` to `rgba(13,13,11,0.64)` (≈5.6:1); `--accent-deep` → `#bd3410` (4.9:1); gallery/meta captions 11–12 px in `--paper-70` (8.4:1).

7. **Motion work can't be shown.**
   - *Where:* `build.py` gallery loop L348–355 (images only); `.pages.yml` `media.categories: [image]`, gallery object L74–95.
   - *Why:* the premise sells "short-form motion" and two of six projects are Motion ("15s launch film", "10s spot"), but a project page can only display stills. A client judges motion by watching it.
   - *Fix:* optional per-gallery `video` (`mp4`/`webm`) + `poster`; render `<video controls muted loop playsinline preload="metadata">` (no autoplay under `prefers-reduced-motion`), or embed Vimeo/YouTube for longer films. Allow `video` in Pages CMS media or document the external-embed route.

## Quick wins (nice polish, low effort)

- **Home has no `<h1>`** (`build.py` L238). Make the premise `<h1 class="premise">` and card titles `<h2 class="card-title">` — both are class-styled, so no CSS changes; outline becomes h1 → h2 cards → h2 About → h3 capabilities → h2 Contact.
- **Contact heading loses its spaces when read/copied** (`build.py` L294/L305): `textContent` is `"Have a productin mind?Let's make it look unreal."`. Join `headingLines` with `"<br>\n"` and add a newline/space before `<span class="accent-line">`.
- **Dead 99 KB italic font**: `assets/fonts/archivo-latin-italic.woff2` has an `@font-face` but nothing uses italic (`font-style: italic` never applied). Remove it from `assets/fonts/` or use it deliberately.
- **`site.location` is editable in the CMS but never rendered** (`build.py` never reads it). Show "Cairo, Egypt — working worldwide" in Contact or the footer, or drop the field from `.pages.yml`.
- **Card link accessible name is bloated**: it reads cover alt + title + subtitle. Use `alt=""` on home card covers (title/subtitle are already text inside the same link) — cleaner for screen readers.
- **LCP image is lazy-loaded**: at 1440×900 the first cover is the LCP element and carries `loading="lazy"`. In `render_home`, emit `loading="eager" fetchpriority="high"` for the first two cards, lazy for the rest.
- **Pages CMS ergonomics** (`.pages.yml`): (a) `filename.field: create` → `true` so the owner can rename files to reorder projects — order *is* the numeric filename prefix, and new CMS entries get a slugified title with no prefix, so they always land last and can't be moved; (b) the project `category` select hardcodes product/packaging/motion while `work.json` categories are editable — adding a category in the CMS can't be assigned to a project; (c) make `coverAlt` and gallery `alt` required so accessibility text isn't skipped.
- **Availability chip is dead text** (`.nav-status`). Making it a link to `#contact` (on project pages: `../index.html#contact`) turns the strongest sales signal into a CTA.

## Nice to have / later

- **Image pipeline.** Every upload (up to 3 MB per `.pages.yml`) is copied verbatim to `public/`. Today all six home covers (≈1.35 MB) load on first paint even with `loading="lazy"`; with real 1–3 MB renders the home page could reach 6–18 MB. Add a Pillow step in `build.py` (1600 px / 800 px WebP + JPG fallback, strip EXIF) and `srcset`/`sizes`; until then document "export JPG/WebP, ~250–350 KB, 1600–2000 px".
- **Case-study depth.** Real project JSON supports intro + prose + captioned gallery only. If real case studies need Brief → Process → Result, add optional fields (`challenge`, `approach`, `result` or a `breakdown` image list) so the page can show blockout → lighting → final, which is what hiring CDs look for.
- **SEO extras.** JSON-LD `Person` (name, jobTitle, url, sameAs, knowsAbout) + `CreativeWork` per project; generated `sitemap.xml` and `robots.txt`; `noindex` on 404.
- **Tool row icon consistency:** custom "Pt"/"Rs" badge squares sit next to C4D/Blender/Adobe glyphs and a filled 3ds Max tile. Unify to all badges or all glyphs. Also "Adobe" as a tool name is vague next to Photoshop/Illustrator/After Effects, which are already available logo keys. *(Taste.)*
- **Menu button** says CLOSE while the icon stays a two-line hamburger (`.menu-btn::before`). A simple X state would be tidier. *(Taste.)*
- **`copyrightYear`** is hardcoded in JSON; compute the current year in `build.py` when the field is empty.
- **404 page** uses root-relative `/` asset paths — fine on Cloudflare/Netlify/custom domain, breaks if ever hosted in a sub-folder.

## Copy suggestions (optional)

- **Premise — keep it; it works.** One small edit if you want to remove the double "m": *"Photoreal 3D product visuals, packaging CGI and short-form motion — built to make your product impossible to ignore."* (Or split the sentence: *"…short-form motion. Made to make your product impossible to ignore."*) *(Taste.)*
- **Section labels** `01 / What I do`, `02 / About`, `03 / Contact` — fine, keep. Only note: the nav calls section 01 "Work"; if you want strict alignment use `01 / Work`. *(Taste.)*
- **Work note under the grid** ("Six placeholder projects…") — when real, either delete it or make it useful: *"Selected work, 2024–2026. Full case studies and breakdowns on request."*
- **About heading** — keep ("I make products look as good as they are.").
- **Contact heading** — keep; "make it look unreal" is strong. Minor flag: in a 3D context "unreal" can ping as *Unreal Engine*, which isn't in your tools list — most readers will get the wordplay, so only change if it bothers you. *(Taste.)*
- **Contact paragraph** — keep; only promise "reply within 24 hours" if that stays true once it's your real inbox.
- **Stats** ("3+ Years in 3D", "40+ Projects delivered", "15+ Clients & studios") — placeholders must become defensible real numbers; a CD will notice "3+ years / 40+ projects / 15+ clients" as inflated. If real numbers are smaller, swap one tile for a sharper signal (e.g. "12 product launches visualised").
- **Meta rows** — the auto-hide when empty is good. For NDA work write "Confidential — fragrance house (NDA)" rather than leaving Client blank.

## Notes for whoever applies these

- **Never edit `public/`** — edit `assets/`, `src/templates/`, `content/`, `.pages.yml`, `README.md`, then run `python build.py`; re-run `python src/qa.py` afterwards (update its stale `.hero-line` metrics first) and refresh `src/shots`.
- **Key locations:** image ratio → `assets/css/style.css` L731–740, L802–808, L1030–1033; `build.py` L348–355, L372–374; `.pages.yml` L63–65. OG/head → `src/templates/head.html`, `build.py` L106–122, `content/site.json`. Menu focus → `src/templates/header.html`, `assets/js/main.js` L15–38. Contrast tokens → `assets/css/style.css` L37–43, L395–399, L428–432, L472–486, L652–656, L809–815. Deployment/CMS → `README.md` §4/§6, `.gitignore`, `.pages.yml`.
- **Premise accent dot:** `build.py` L230 only colours the final period if `premise` ends with `.` — keep that in mind when editing copy in the CMS.
- The preview server was already up and was left untouched; only `FEEDBACK.md` and `src/shots/fb-*.png` were written.
