# Portfolio — 3D artist / product visualizer

A fast, dependency-free portfolio site. Plain HTML + CSS + a tiny bit of JavaScript,
generated from small JSON content files by `build.py`.

- **Design:** dark ink `#0d0d0b`, bone `#f1ede4`, vermilion accent `#ff4d1f`;
  expanded *Archivo* display + *JetBrains Mono* micro-labels (self-hosted).
- **Home page:** centred "What I do" premise → 2-column work grid (cards carry a caption
  straight on the image, no badges, no category tags) → About (light paper section) →
  Contact (email, WhatsApp, Behance, LinkedIn) → footer.
- **Project pages** (`/work/<slug>.html`): big title → centred **hero card** (cover image at its own
  aspect ratio, or a video embed) → centred description → **2-column dynamic gallery** (up to 8 images,
  each shown uncropped at its own aspect ratio → 9 per page incl. hero, no captions under the tiles,
  click any image for a lightbox that shows the caption) → next project.
- **Also:** `404.html`, favicon, OG share image placeholder.

> All current content is **placeholder** — name, copy, links, projects and the dummy images.

---

## 1. Folder map

```
E:\portfolio-site\
├─ content\                 ← ALL editable content (JSON)
│  ├─ site.json             name, wordmark, role, availability, email, WhatsApp, socials, SEO
│  ├─ work.json             "What I do" label + premise, small note, categories
│  ├─ about.json            label, heading, bio paragraphs, portrait, capabilities, tools, clients
│  ├─ contact.json          label, heading lines, orange line, paragraph
│  ├─ footer.json           footer note, "back to top" label
│  └─ projects\             one file per project — file name = order + URL slug
│     ├─ 01-aurea-no-01.json
│     ├─ 02-nordveld-chair.json
│     └─ …
├─ assets\
│  ├─ css\style.css         design tokens (colours, spacing, fonts) + all styling
│  ├─ js\main.js            mobile menu + header state on scroll
│  ├─ fonts\                Archivo + JetBrains Mono (woff2, latin)
│  └─ img\
│     ├─ work\<slug>\       project images (cover.jpg, 01.jpg … 04.jpg)
│     ├─ tools\             icon paths for the tool logos (inline SVG in About)
│     ├─ clients\           black mono client marks (PNG/SVG) shown in About → Clients
│     ├─ portrait.jpg       About photo placeholder (4:5)
│     ├─ og.jpg             social share image placeholder (1200×630)
│     └─ favicon.svg
├─ public\                  ← THE DEPLOYABLE SITE (generated; never edit by hand)
├─ src\
│  ├─ templates\            head.html, header.html, footer.html (shared page shell)
│  ├─ make_placeholders.py  draws the dummy project images
│  ├─ fetch_fonts.py        downloaded the fonts (one-off)
│  └─ qa.py                 Playwright check: screenshots, links, overflow, console errors
├─ build.py                 python build.py  →  rebuilds public/ from content/ + assets/
├─ serve.py                 python serve.py  →  preview at http://127.0.0.1:8000 (no-cache)
├─ .pages.yml               Pages CMS form definitions (for app.pagescms.org)
├─ FEEDBACK.md              notes from the independent feedback round
└─ .gitignore               ignores public/, screenshots, caches
```

---

## 2. Preview locally

```powershell
cd E:\portfolio-site
python serve.py
```

Open <http://127.0.0.1:8000> — `serve.py` disables browser caching, so **F5 always shows
the latest build**. Stop it with `Ctrl+C`. (After editing content or assets, run
`python build.py` first.)

---

## 3. Editing — two ways

### A) Pages CMS (recommended: forms, no code, image uploads)

A free hosted editor at **<https://app.pagescms.org>** that reads `.pages.yml` and edits the
files in `content/` for you. Every Save = a commit to your GitHub repo → Cloudflare Pages
rebuilds `public/` automatically (~1 min).

**One-time setup**

1. **GitHub** — create a free account, then a new **public** repository (e.g. `portfolio-site`,
   no README/.gitignore). Push this folder to it:

   ```powershell
   cd E:\portfolio-site
   git config --global user.name "Your Name"          # once per PC, if not set yet
   git config --global user.email "you@example.com"   # use the email of your GitHub account
   git init
   git add .
   git commit -m "Initial portfolio"
   git branch -M main
   git remote add origin https://github.com/<your-username>/portfolio-site.git
   git push -u origin main
   ```

   (`public/` is in `.gitignore` — the host rebuilds it; don't commit it. When Git asks you
   to sign in, use your GitHub account — a browser window or a personal access token.)

2. **Cloudflare** — <https://dash.cloudflare.com> → **Create app** → **Connect to Git** → GitHub →
   pick `portfolio-site` → settings:
   - Project name: `portfolio-site`
   - Build command: `python build.py`
   - Deploy command: `npx wrangler deploy` (leave as shown — `wrangler.jsonc` publishes `./public`)
   - Preview command: leave as shown · **Enable Preview builds** on/off is up to you
   - **Deploy** → live at `https://<project>.<your-subdomain>.workers.dev`.

   *Classic Pages alternative:* Workers & Pages → **Pages** → Connect to Git → Framework preset
   **None**, Build command `python build.py`, Build output directory `public` → live at
   `https://<project>.pages.dev`.

3. **Pages CMS** — go to <https://app.pagescms.org>, **Sign in with GitHub**, allow access,
   pick your repository. The forms from `.pages.yml` appear automatically.

**Day-to-day editing in Pages CMS**

| You want to change… | Open in the sidebar |
|---|---|
| Name, wordmark, role, availability | **Site & contact links** |
| Email, WhatsApp link, Behance/LinkedIn URLs | **Site & contact links** |
| "What I do" label + premise, note under grid | **Work section header** |
| Bio, heading, portrait, capabilities, tool logos, client logos | **About section** |
| Contact heading + paragraph | **Contact section** |
| Footer note | **Footer** |
| A project (text, meta, cover, gallery) | **Projects** → click it |
| Add a project | **Projects** → new entry → fill in → Save (file is named after the title) |
| Delete a project | **Projects** → open it → delete |

- Image fields open a media library backed by `assets/img/` — select an existing file or
  upload a new one (drag & drop). Uploads land in `assets/img/` with URL-safe names and are
  saved with the right path automatically. Recommended: JPG/WebP, under ~400 KB — hero cover and gallery images can be any ratio
  (9:16, 4:3, 16:9 …). The **home card** still crops the cover to 4:3, so pick a landscape /
  4:3-friendly cover image for each project.
- Project order = file name. New projects (no `01-` prefix) sort after the numbered ones;
  rename a file in GitHub (pencil → rename) to reorder.
- Once the site is live, open **Site & contact links** and fill **Live site address** with your
  live URL (e.g. `https://portfolio-site.<subdomain>.workers.dev` or `https://<project>.pages.dev`,
  or your custom domain) — that makes social-share previews and canonical links use absolute URLs.
- Publishing takes about a minute (Cloudflare rebuild). Refresh the live site to check.
- The free Pages CMS tier requires the repo to be **public**.

### B) Edit the files directly (no accounts, works offline)

1. Edit the JSON in `content\` (Notepad / VS Code). Keep the commas and quotes valid —
   `build.py` tells you the file, line and column if you break one.
2. Swap images in `assets\img\…` (same file name = zero config), or point a field to a new file.
3. Run `python build.py`, then refresh the preview (or re-upload `public/` if you host it by drag & drop).

| File | Controls |
|---|---|
| `content/site.json` | `name`, `wordmark`, `role`, `availability`, `location`, `email`, `whatsapp`, `url` (live site address — set it after deploying so social-share previews & canonical links use absolute URLs), `socials` (label + url), `copyrightYear`, `metaDescription`, `ogImage` |
| `content/work.json` | `label`, `premise`, `note`, `categories` (`id` + `label`) |
| `content/about.json` | `label`, `heading`, `paragraphs[]`, `portrait`, `portraitAlt`, `portraitCaption`, `capabilities[]`, `toolsLabel`, `tools[]` (`name` + `logo`), `clientsLabel`, `clients[]` (`name` + `logo` image path) |
| `content/contact.json` | `label`, `headingLines[]`, `headingAccent`, `text` |
| `content/footer.json` | `note`, `backToTop` |
| `content/projects/NN-slug.json` | project fields (see below) |

**A project file** (`content/projects/01-aurea-no-01.json`):

```json
{
  "title": "Aurea No. 01",
  "subtitle": "Fragrance campaign — hero stills",
  "category": "packaging",            // product | packaging | motion (ids from work.json)
  "year": "2026",
  "client": "Aurea Parfums",
  "role": "Look development · Lighting · Final renders",
  "software": "Blender · Cycles · Photoshop",
  "deliverables": "5 hero stills · 2 detail crops",
  "intro": "One strong sentence shown big on the project page.",
  "overview": ["Paragraph one.", "Paragraph two."],
  "cover": "assets/img/work/aurea-no-01/cover.jpg",
  "coverAlt": "Short description for accessibility / SEO",
  "video": "",
  "gallery": [
    { "src": "assets/img/work/aurea-no-01/01.jpg", "alt": "…", "caption": "Detail shot" },
    { "src": "assets/img/work/aurea-no-01/02.jpg", "alt": "…", "caption": "Alternate angle" }
  ]
}
```

- `cover` → the hero card. **Any aspect ratio works** (4:3, 16:9, square, 4:5 …): the build reads the
  image's real size and shows it uncropped, fitted into an 860 × 680 px box. Max ~1600 px on the long side.
- `video` → optional link (YouTube, Vimeo or a direct `.mp4` / `.webm`). When set, the hero card shows
  a 16:9 video player instead of the cover image (the cover is then used only as the video poster
  for direct files / social previews). Leave `""` to show the image.
- `gallery` → the **"more images"** rows: **2 columns, up to 16 entries** (incl. the hero). Items read
  left → right, then top → bottom. Every image is shown **uncropped at its own aspect ratio**. Tiles have
  no captions under them — the caption appears in the lightbox when the image is clicked. Extra entries
  are ignored with a warning in the build log.
- **Video cards in the gallery:** a gallery entry can be a video instead of an image — give it `"video"`
  (YouTube/Vimeo link or embed code, or a local file like `assets/video/clip.mp4`) and leave `src` out.
  Use `"full": true` to make it span both columns. The project **hero** also accepts a video; local
  `.mp4` files keep their own shape (a vertical 9:16 reel shows as a tall centred player, 16:9 embeds
  stay wide). Put `.mp4`s in `assets/video/` and keep them small (≤ ~8 MB).
- **Section banners:** add `"full": true` to a gallery item (Pages CMS: *Full width* toggle) and it spans
  both columns — e.g. a wide `BREAKDOWN` title image between the main shots and the clay/breakdown renders.
  The rows before and after it are laid out independently.
- Clicking the hero or any tile opens the image full-size in a lightbox (← → arrows, Esc closes).
- URL slug = file name without the `NN-` prefix (`02-nordveld-chair.json` → `work/nordveld-chair.html`).
- Add a category: add `{ "id": "furniture", "label": "Furniture" }` to `work.json.categories`
  (and, if you use Pages CMS, add the same value to the `category` select in `.pages.yml`).
- **Tool logos** available in `about.tools[].logo`: `blender`, `zbrush`, `substance-painter`, `adobe`,
  `houdini`, `unreal-engine`, `davinci-resolve`, `nano-banana-3`, `magnific`, `seedance`, `claude`,
  `higgsfield` (plus `cinema-4d`, `3ds-max`, `redshift`, `photoshop`, `illustrator`, `premiere-pro`,
  `after-effects`). An unknown value simply shows the tool name as text.
- **Clients row:** `about.clients[]` = `{ "name": "Bloom", "logo": "assets/img/clients/bloom.png" }`.
  Logos are plain black/monochrome images on a transparent background (PNG or SVG), shown at ~28–32 px
  next to the name in the same style as Tools. `src/make_client_icons.py` regenerates the four
  current marks (Bloom deer, Aromatic emblem, Rasma calligraphy, Terra emblem) from the originals in
  `src/client_logos/`.
- **Orange highlights in the premise:** wrap any word in asterisks in `work.json.premise` —
  e.g. `Professional *3D*/CG … frontier *AI* technology` — and it renders in the accent colour.

**Design tweaks:** colours, spacing and type scales are tokens at the top of
`assets\css\style.css` (`--ink`, `--paper`, `--accent`, `--pad` …). Run `python build.py`
afterwards; CSS/JS links carry a content hash (`style.css?v=…`) so browsers never show a
stale stylesheet.

---

## 4. Deploying without Git (alternative)

If you skip GitHub: `python build.py`, then drag the **`public` folder** onto
<https://app.netlify.com/drop> (instant `*.netlify.app` URL) or Cloudflare Pages →
**Upload assets**. You'd edit files locally (option B) and re-upload to update.

---

## 5. Checks & housekeeping

- `python src/qa.py` — starts its own temporary server, checks no horizontal overflow
  (320 → 1920 px), no broken images/links, mobile menu, console errors; writes screenshots to
  `src\shots\`.
- `python src/make_placeholders.py` — regenerates the dummy images (only if you delete them).
- `python src/fetch_fonts.py` — re-downloads the font files (one-off, not needed normally).
