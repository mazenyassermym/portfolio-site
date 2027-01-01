#!/usr/bin/env python3
"""
Static site builder for the portfolio.

    python build.py

Reads   content/  +  assets/  +  src/templates
Writes  public/   (index.html, work/<slug>.html, assets/...)

`content/` is split into small JSON files so the free Pages CMS editor
(pagescms.org, configured in .pages.yml) can edit each part with a form:

    content/site.json            name, role, email, WhatsApp, social links, SEO
    content/work.json            "What I do" label + premise + categories
    content/about.json           About text, portrait, capabilities, tools, clients
    content/contact.json         Contact heading + paragraph
    content/footer.json          footer note
    content/projects/*.json      one file per project (file name = order + slug)

`public/` is the folder you deploy. Never edit files inside `public/` directly —
they are regenerated every time you run this script.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import shutil
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
PROJECTS_DIR = CONTENT / "projects"
ASSETS = ROOT / "assets"
OUT = ROOT / "public"
TEMPLATES = ROOT / "src" / "templates"


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
def esc(value) -> str:
    return html.escape(str(value), quote=True)


def highlight(text: str) -> str:
    """Escapes text, then turns *wrapped* words into orange highlights: *3D* -> <span class="accent">3D</span>."""
    out = []
    for part in re.split(r"(\*[^*\n]+\*)", text):
        if len(part) > 2 and part.startswith("*") and part.endswith("*"):
            out.append(f'<span class="accent">{esc(part[1:-1])}</span>')
        else:
            out.append(esc(part))
    return "".join(out)


def read_template(name: str) -> str:
    return (TEMPLATES / name).read_text(encoding="utf-8").strip()


def fill(template: str, values: dict) -> str:
    """Tiny {{key}} templating (no dependencies)."""
    out = template
    for key, value in values.items():
        out = out.replace("{{" + key + "}}", str(value))
    return out


def category_labels(data: dict) -> dict:
    return {c["id"]: c["label"] for c in data["work"]["categories"]}


def read_json(path: Path):
    """Reads a content file and reports problems in plain language."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"Missing content file: {path}")
    except json.JSONDecodeError as exc:
        rel = path.relative_to(ROOT)
        raise SystemExit(
            f"Invalid JSON in {rel} — line {exc.lineno}, column {exc.colno}: {exc.msg}"
        )


def project_slug(path: Path) -> str:
    """01-aurea-no-01.json -> aurea-no-01 (the numeric prefix only sets the order)."""
    return re.sub(r"^\d+[-_]", "", path.stem)


def load_content() -> dict:
    data = {
        "site": read_json(CONTENT / "site.json"),
        "work": read_json(CONTENT / "work.json"),
        "about": read_json(CONTENT / "about.json"),
        "contact": read_json(CONTENT / "contact.json"),
        "footer": read_json(CONTENT / "footer.json"),
    }
    projects = []
    for path in sorted(PROJECTS_DIR.glob("*.json")):
        project = read_json(path)
        project["slug"] = project_slug(path)
        projects.append(project)
    if not projects:
        raise SystemExit("No project files found in content/projects/")
    data["projects"] = projects
    return data


def asset_version(path: Path) -> str:
    """Short content hash used as ?v=... so browsers never keep a stale CSS/JS file."""
    return hashlib.md5(path.read_bytes()).hexdigest()[:8]


def page_shell(data: dict, *, title: str, description: str, rel: str, body: str,
               body_class: str = "", preload_cover: str = "", canonical_path: str = "") -> str:
    site = data["site"]
    css_v = asset_version(ASSETS / "css" / "style.css")
    js_v = asset_version(ASSETS / "js" / "main.js")

    # Social previews need absolute URLs. Set "url" in content/site.json after deploying
    # (e.g. https://yourname.pages.dev) and og:image / canonical become absolute.
    base = (site.get("url") or "").strip().rstrip("/")
    og_image = f"{base}/{site['ogImage'].lstrip('/')}" if base else rel + site["ogImage"]
    canonical_html = ""
    if base and canonical_path:
        page_url = base + canonical_path
        canonical_html = (
            f'  <link rel="canonical" href="{esc(page_url)}">\n'
            f'  <meta property="og:url" content="{esc(page_url)}">\n'
        )

    head = fill(read_template("head.html"), {
        "title": esc(title),
        "description": esc(description),
        "rel": rel,
        "theme_color": "#0d0d0b",
        "og_image": esc(og_image),
        "canonical_html": canonical_html,
        "css_v": css_v,
        "extra_head": (
            f'  <link rel="preload" href="{rel}{esc(preload_cover)}" as="image" fetchpriority="high">\n'
            if preload_cover else ""
        ),
    })
    header = fill(read_template("header.html"), {
        "rel": rel,
        "home_href": rel + "index.html" if rel else "#top",
        "wordmark": esc(site["wordmark"]),
        "name": esc(site["name"]),
        "availability": esc(site["availability"]),
        "work_href": rel + "index.html#work" if rel else "#work",
        "about_href": rel + "index.html#about" if rel else "#about",
        "contact_href": rel + "index.html#contact" if rel else "#contact",
    })
    footer = fill(read_template("footer.html"), {
        "year": esc(site["copyrightYear"]),
        "name": esc(site["name"]),
        "note": esc(data["footer"]["note"]),
        "back_to_top": esc(data["footer"]["backToTop"]),
    })
    cls = f' class="{esc(body_class)}"' if body_class else ""
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n" + head + "\n</head>\n"
        f"<body id=\"top\"{cls}>\n"
        '  <a class="skip-link" href="#main">Skip to content</a>\n'
        + header + "\n"
        + body.strip() + "\n"
        + footer + "\n"
        "  <script src=\"" + rel + "assets/js/main.js?v=" + js_v + "\" defer></script>\n"
        "</body>\n</html>\n"
    )



# ---------------------------------------------------------------------------
# tool "cutout" logos (inline SVG icons + wordmark text, monochrome)
# ---------------------------------------------------------------------------
def _svg_path(filename: str) -> str:
    """Pulls the <path d="..."> out of a 24x24 icon file."""
    raw = (ASSETS / "img" / "tools" / filename).read_text(encoding="utf-8")
    return re.search(r'<path d="([^"]+)"', raw).group(1)


def _badge(text: str, size: float = 12.5) -> str:
    return (
        '<rect x="2.5" y="2.5" width="27" height="27" rx="8" fill="none" stroke="currentColor" stroke-width="2.2"/>'
        f'<text x="16" y="21.3" text-anchor="middle" font-family="Archivo, Arial, sans-serif" '
        f'font-size="{size}" font-weight="700" letter-spacing="-0.3">{text}</text>'
    )


def tool_logos() -> dict:
    font = 'font-family="Archivo, Arial, sans-serif"'
    return {
        "blender": f'<g transform="scale(1.3333)"><path d="{_svg_path("blender.svg")}"/></g>',
        "cinema-4d": f'<g transform="scale(1.3333)"><path d="{_svg_path("cinema-4d.svg")}"/></g>',
        "houdini": f'<g transform="scale(1.3333)"><path d="{_svg_path("houdini.svg")}"/></g>',
        "unreal-engine": f'<g transform="scale(1.3333)"><path d="{_svg_path("unreal-engine.svg")}"/></g>',
        "davinci-resolve": f'<g transform="scale(1.3333)"><path d="{_svg_path("davinci-resolve.svg")}"/></g>',
        "claude": f'<g transform="scale(1.3333)"><path d="{_svg_path("claude.svg")}"/></g>',
        "zbrush": _badge("Zb"),
        "nano-banana-3": _badge("N3"),
        "higgsfield": _badge("Hf"),
        "magnific": (
            '<rect x="2.5" y="2.5" width="27" height="27" rx="8" fill="none" stroke="currentColor" stroke-width="2.2"/>'
            '<path d="M16 6.5 L18.9 13.1 L25.5 16 L18.9 18.9 L16 25.5 L13.1 18.9 L6.5 16 L13.1 13.1 Z" fill="currentColor"/>'
        ),
        "seedance": (
            '<rect x="2.5" y="2.5" width="27" height="27" rx="8" fill="none" stroke="currentColor" stroke-width="2.2"/>'
            '<path d="M12.6 10.2 L23 16 L12.6 21.8 Z" fill="currentColor"/>'
        ),
        "substance-painter": _badge("Pt"),
        "redshift": _badge("Rs"),
        "photoshop": _badge("Ps"),
        "illustrator": _badge("Ai"),
        "premiere-pro": _badge("Pr"),
        "after-effects": _badge("Ae"),
        "adobe": '<g transform="scale(1.3333)"><path d="M13.966 22.624l-1.69-4.281H8.122l3.892-9.144 5.662 13.425zM8.884 1.376H0v21.248zm15.116 0h-8.884L24 22.624z"/></g>',
        "3ds-max": (
            '<rect x="2" y="2" width="28" height="28" rx="6" fill="currentColor"/>'
            f'<text x="16" y="19.6" text-anchor="middle" {font} font-size="15" font-weight="800" class="knock">3</text>'
            f'<text x="16" y="26.2" text-anchor="middle" {font} font-size="5.4" font-weight="800" letter-spacing="0.5" class="knock">MAX</text>'
        ),
    }


def render_client(client: dict) -> str:
    name = client.get("name", "")
    logo = client.get("logo", "")
    if not logo:
        return f'<li class="tool"><span class="tool-name">{esc(name)}</span></li>'
    return (
        f'<li class="tool"><img class="tool-icon tool-icon--img" src="{esc(logo)}" alt="" '
        f'width="160" height="160" loading="lazy" decoding="async">'
        f'<span class="tool-name">{esc(name)}</span></li>'
    )


def render_tool(tool, logos: dict) -> str:
    name = tool["name"] if isinstance(tool, dict) else str(tool)
    key = tool.get("logo", "") if isinstance(tool, dict) else ""
    inner = logos.get(key)
    if not inner:
        return f'<li class="tool"><span class="tool-name">{esc(name)}</span></li>'
    return (
        f'<li class="tool"><svg class="tool-icon" viewBox="0 0 32 32" aria-hidden="true" focusable="false">{inner}</svg>'
        f'<span class="tool-name">{esc(name)}</span></li>'
    )


# ---------------------------------------------------------------------------
# home page
# ---------------------------------------------------------------------------
def render_home(data: dict) -> str:
    work, about, contact = data["work"], data["about"], data["contact"]
    labels = category_labels(data)
    projects = data["projects"]

    # ---- work (the page opens straight on the work grid) -----------------
    cards = []
    for i, p in enumerate(projects, start=1):
        cards.append(f"""
        <article class="card">
          <a class="card-link" href="work/{esc(p["slug"])}.html">
            <figure class="card-media">
              <img src="{esc(p["cover"])}" alt="" width="1600" height="1200" loading="{'eager' if i <= 2 else 'lazy'}"{' fetchpriority="high"' if i == 1 else ''} decoding="async">
              <figcaption class="card-overlay">
                <h2 class="card-title">{esc(p["title"])}</h2>
                <p class="card-sub">{esc(p["subtitle"])}</p>
              </figcaption>
            </figure>
          </a>
        </article>""")

    label_html = f'<p class="label mono">{esc(work["label"])}</p>' if work.get("label", "").strip() else ""
    note_html = f'<p class="work-note mono">{esc(work["note"])}</p>' if work.get("note", "").strip() else ""
    premise = work["premise"]
    if premise.endswith("."):
        premise_html = highlight(premise[:-1]) + '<span class="accent">.</span>'
    else:
        premise_html = highlight(premise)

    work_html = f"""
  <main id="main">
    <section class="section work" id="work" aria-labelledby="work-title">
      <header class="work-intro">
{label_html}        <h1 class="premise" id="work-title">{premise_html}</h1>
      </header>
      <div class="work-grid" id="work-grid">{''.join(cards)}
      </div>
{note_html}
    </section>
"""

    # ---- about -----------------------------------------------------------
    caps = "\n".join(
        f'            <li><span class="cap-num mono" aria-hidden="true">{i:02d}</span>'
        f'<div><h3>{esc(c["title"])}</h3><p>{esc(c["text"])}</p></div></li>'
        for i, c in enumerate(about["capabilities"], start=1)
    )
    logos = tool_logos()
    tools = "\n".join("            " + render_tool(t, logos) for t in about["tools"])
    clients_block = ""
    if about.get("clients"):
        clients = "\n".join("            " + render_client(c) for c in about["clients"])
        clients_block = f"""
          <div class="about-block about-block--tight">
            <p class="label mono">{esc(about.get("clientsLabel", "Clients"))}</p>
            <ul class="tools">{clients}
            </ul>
          </div>"""
    paragraphs = "\n".join(f"          <p>{esc(p)}</p>" for p in about["paragraphs"])
    about_html = f"""
    <section class="section about" id="about" aria-labelledby="about-title">
      <div class="about-grid">
        <div class="about-side">
          <p class="label mono">{esc(about["label"])}</p>
          <figure class="about-portrait">
            <img src="{esc(about["portrait"])}" alt="{esc(about["portraitAlt"])}" width="1200" height="1500" loading="lazy" decoding="async">
          </figure>
          <p class="about-caption mono">{esc(about["portraitCaption"])}</p>
        </div>
        <div class="about-main">
          <h2 class="about-heading" id="about-title">{esc(about["heading"])}</h2>
          <div class="about-copy">
{paragraphs}
          </div>
          <div class="about-block">
            <p class="label mono">Capabilities</p>
            <ol class="caps">
{caps}
            </ol>
          </div>
          <div class="about-block about-block--tight">
            <p class="label mono">{esc(about["toolsLabel"])}</p>
            <ul class="tools">{tools}</ul>
          </div>{clients_block}
        </div>
      </div>
    </section>
"""

    # ---- contact ---------------------------------------------------------
    head_lines = "<br>\n".join(esc(l) for l in contact["headingLines"])
    socials = "\n".join(
        f'            <li><a href="{esc(s["url"])}" target="_blank" rel="noopener">'
        f'<span>{esc(s["label"])}</span><span class="mono" aria-hidden="true">Open &#8599;</span></a></li>'
        for s in data["site"]["socials"]
    )
    contact_html = f"""
    <section class="section contact" id="contact" aria-labelledby="contact-title">
      <p class="label mono">{esc(contact["label"])}</p>
      <div class="contact-grid">
        <div class="contact-main">
          <h2 class="contact-title" id="contact-title">{head_lines}
<span class="accent-line">{esc(contact["headingAccent"])}</span></h2>
          <p class="contact-text">{esc(contact["text"])}</p>
        </div>
        <div class="contact-side">
          <a class="contact-mail" href="mailto:{esc(data["site"]["email"])}">{esc(data["site"]["email"])}<span class="arrow" aria-hidden="true">&#8599;</span></a>
          <ul class="contact-list">
            <li><a href="{esc(data["site"]["whatsapp"])}" target="_blank" rel="noopener"><span>WhatsApp</span><span class="mono" aria-hidden="true">Message &#8599;</span></a></li>
{socials}
          </ul>
        </div>
      </div>
    </section>
  </main>
"""
    body = work_html + about_html + contact_html
    title = f'{data["site"]["name"]} — {data["site"]["role"]}'
    return page_shell(data, title=title, description=data["site"]["metaDescription"], rel="", body=body,
                      canonical_path="/")


# ---------------------------------------------------------------------------
# project page
# ---------------------------------------------------------------------------
HERO_MAX_W, HERO_MAX_H = 860, 680   # hero card max box (px) — the image keeps its own ratio inside it
GALLERY_MAX = 16                     # gallery entries per project (2-column rows; "full": true = banner across both); + hero


def image_dimensions(path: Path) -> tuple[int, int]:
    """(width, height) from a JPEG / PNG / WebP file header — stdlib only, no Pillow needed."""
    try:
        data = path.read_bytes()
    except OSError:
        return (1600, 1200)
    try:
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big"))
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            chunk = data[12:16]
            if chunk == b"VP8X":
                return (1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little"))
            if chunk == b"VP8 ":
                return (int.from_bytes(data[26:28], "little") & 0x3FFF,
                        int.from_bytes(data[28:30], "little") & 0x3FFF)
            if chunk == b"VP8L":
                b = data[21:25]
                w = 1 + (((b[1] & 0x3F) << 8) | b[0])
                h = 1 + (((b[3] & 0x0F) << 10) | (b[2] << 2) | ((b[1] & 0xC0) >> 6))
                return (w, h)
        if data[:2] == b"\xff\xd8":
            i, n = 2, len(data)
            while i + 9 < n:
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    return (int.from_bytes(data[i + 7:i + 9], "big"),
                            int.from_bytes(data[i + 5:i + 7], "big"))
                if marker in (0xD8, 0xD9, 0x01) or 0xD0 <= marker <= 0xD7:
                    i += 2
                    continue
                seg_len = int.from_bytes(data[i + 2:i + 4], "big")
                if seg_len < 2:
                    break
                i += 2 + seg_len
    except Exception:
        pass
    return (1600, 1200)


def hero_display_size(w: int, h: int) -> tuple[int, int]:
    """Scales the natural size to fit HERO_MAX_W x HERO_MAX_H while keeping the image's own ratio."""
    if w <= 0 or h <= 0:
        return (1600, 1200)
    scale = min(HERO_MAX_W / w, HERO_MAX_H / h)
    return (max(1, round(w * scale)), max(1, round(h * scale)))


def mp4_dimensions(path: Path):
    """(width, height) from the first track header (tkhd) of an MP4/MOV file — no ffmpeg needed."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    i = data.find(b"tkhd")
    while i != -1:
        ver = data[i + 4]
        off = i + (92 if ver == 1 else 80)
        try:
            w, h = struct.unpack(">II", data[off:off + 8])
            if w and h:
                return (w >> 16, h >> 16)
        except Exception:
            pass
        i = data.find(b"tkhd", i + 4)
    return None


def video_source(url: str) -> str:
    """Plain URL or the src of a pasted <iframe> embed code. Returns "" when unusable."""
    raw = (url or "").strip()
    if not raw:
        return ""
    m = re.search(r'<iframe[^>]+src=["\']([^"\']+)["\']', raw, re.I)
    src = html.unescape(m.group(1)).strip() if m else raw
    if re.match(r"^(https?:)?//", src, re.I) or src.startswith("assets/"):
        return src
    return ""


def video_box_size(url: str) -> tuple[int, int]:
    """On-page size of a player: 1320 x 743 for 16:9 embeds, and for local files their own ratio
    fitted into a 1320 x 760 box (so vertical 9:16 reels become a tall centred card)."""
    src = video_source(url)
    if src.startswith("assets/") and re.search(r"\.(mp4|webm|mov)(?:[?#].*)?$", src, re.I):
        dims = mp4_dimensions(ROOT / src)
        if dims and dims[0] and dims[1]:
            w, h = dims
            scale = min(1320 / w, 760 / h)
            return (max(1, round(w * scale)), max(1, round(h * scale)))
    return (1320, 743)


def video_markup(url: str, title: str, poster: str) -> str:
    """YouTube / Vimeo / direct video link -> embed HTML.
    Accepts a plain URL or a pasted <iframe> embed code. Returns "" when unusable."""
    raw = (url or "").strip()
    if not raw:
        return ""
    # a pasted embed code is fine too: use its src URL
    m = re.search(r'<iframe[^>]+src=["\']([^"\']+)["\']', raw, re.I)
    src = html.unescape(m.group(1)).strip() if m else raw

    if re.match(r"^(https?:)?//", src, re.I) or src.startswith("assets/"):
        pass
    else:
        return ""

    yt = re.search(r"(?:youtube(?:-nocookie)?\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/|live/)|youtu\.be/)([A-Za-z0-9_-]{6,})", src)
    if yt:
        return (
            f'<iframe src="https://www.youtube-nocookie.com/embed/{yt.group(1)}" '
            f'title="{esc(title)} — video" loading="lazy" allowfullscreen '
            'allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; webkit-playsinline"></iframe>'
        )

    vm = re.search(r"vimeo\.com/(?:video/|channels/[^/]+/)?(\d+)", src)
    if vm:
        hm = re.search(r"[?&]h=([A-Za-z0-9]+)", src)          # unlisted videos need their h= hash
        query = f"?h={hm.group(1)}" if hm else ""
        return (
            f'<iframe src="https://player.vimeo.com/video/{vm.group(1)}{query}" '
            f'title="{esc(title)} — video" loading="lazy" allowfullscreen '
            'allow="autoplay; fullscreen; picture-in-picture; webkit-playsinline"></iframe>'
        )

    if re.search(r"\.(mp4|webm|mov)(?:[?#].*)?$", src, re.I):
        local = src.startswith("assets/")
        dims = mp4_dimensions(ROOT / src) if local else None
        size = f' width="{dims[0]}" height="{dims[1]}" style="aspect-ratio: {dims[0]} / {dims[1]}"' if dims else ""
        src_attr = "../" + src if local else src
        return (
            f'<video controls playsinline preload="metadata" poster="../{esc(poster)}"{size} '
            f'src="{esc(src_attr)}"></video>'
        )
    return ""


def render_project(data: dict, index: int) -> tuple[str, str]:
    site = data["site"]
    labels = category_labels(data)
    projects = data["projects"]
    p = projects[index]
    nxt = projects[(index + 1) % len(projects)]
    rel = "../"

    # ---- hero card: cover image (its own aspect ratio, capped size) or a video embed ----
    nat_w, nat_h = image_dimensions(ROOT / p["cover"])
    disp_w, disp_h = hero_display_size(nat_w, nat_h)
    video_html = video_markup(p.get("video", ""), p["title"], p.get("poster") or p["cover"])
    if video_html:
        vw, _vh = video_box_size(p.get("video", ""))
        hero_html = f"""<div class="hero-card hero-card--video" style="max-width: {vw}px">
        {video_html}
      </div>"""
        preload = ""
    else:
        hero_html = f"""<figure class="hero-card" style="max-width: {disp_w}px">
        <button class="shot" type="button" data-lightbox data-order="1" data-full="../{esc(p["cover"])}" data-caption="{esc(p["title"])} — cover" aria-label="View the cover image larger">
          <img src="../{esc(p["cover"])}" alt="{esc(p["coverAlt"])}" width="{disp_w}" height="{disp_h}" fetchpriority="high" decoding="async">
        </button>
      </figure>"""
        preload = p["cover"]

    # ---- more images: 2-column rows, max 16 entries incl. the hero ----
    # Items read left-to-right, then top-to-bottom (odd = left column, even = right column).
    # An item with "full": true spans both columns (e.g. a BREAKDOWN section banner).
    gallery_items = p.get("gallery", [])
    if len(gallery_items) > GALLERY_MAX:
        print(f"  note: {p['slug']} has {len(gallery_items)} gallery entries — using the first {GALLERY_MAX}")
    gallery_parts, run = [], []

    def flush_run() -> None:
        if not run:
            return
        left_col, right_col = run[0::2], run[1::2]
        gallery_parts.append(f"""
        <div class="gallery-cols">
          <div class="gallery-col">{''.join(left_col)}
          </div>
          <div class="gallery-col">{''.join(right_col)}
          </div>
        </div>""")
        run.clear()

    for n, g in enumerate(gallery_items[:GALLERY_MAX], start=2):
        full = bool(g.get("full"))
        full_cls = " shot-card--full" if full else ""
        vhtml = video_markup(g.get("video", ""), g.get("caption") or p["title"], g.get("poster") or p["cover"]) if g.get("video") else ""
        if vhtml:
            # a gallery entry can be a video player instead of an image
            vw, _vh = video_box_size(g.get("video", ""))
            tile = f"""
          <figure class="shot-card shot-card--video{full_cls}">
            <div class="video-card" style="max-width: {vw}px">{vhtml}</div>
          </figure>"""
        else:
            caption = g.get("caption") or g.get("alt", "")
            gw, gh = image_dimensions(ROOT / g["src"])   # real ratio: each image keeps its own shape
            tile = f"""
          <figure class="shot-card{full_cls}">
            <button class="shot" type="button" data-lightbox data-order="{n}" data-full="../{esc(g["src"])}" data-caption="{esc(caption)}" aria-label="View image {n:02d} larger">
              <img src="../{esc(g["src"])}" alt="{esc(g.get("alt", ""))}" width="{gw}" height="{gh}" loading="lazy" decoding="async">
            </button>
          </figure>"""
        if full:
            flush_run()
            gallery_parts.append(tile)
        else:
            run.append(tile)
    flush_run()

    gallery_block = ""
    if gallery_parts:
        gallery_block = f"""
    <section class="project-gallery" aria-label="More images">
      <div class="gallery-grid">{''.join(gallery_parts)}
      </div>
    </section>"""

    overview = "\n".join(f'          <p>{esc(t)}</p>' for t in p.get("overview", []))

    body = f"""
  <main id="main" class="project">
    <div class="project-bar mono">
      <a class="back-link" href="../index.html#work"><span aria-hidden="true">&#8592;</span> All work</a>
      <span class="project-count" aria-label="Project {index + 1} of {len(projects)}">{index + 1:02d} / {len(projects):02d}</span>
    </div>

    <header class="project-head">
      <p class="label mono"><span class="dot" aria-hidden="true"></span>{esc(labels.get(p["category"], p["category"]))} — {esc(p["year"])}</p>
      <h1 class="project-title">{esc(p["title"])}</h1>
      <p class="project-sub">{esc(p["subtitle"])}</p>
    </header>

    <section class="project-hero" aria-label="Hero">
      {hero_html}
    </section>

    <section class="project-desc" aria-label="About this project">
      <p class="label mono">Overview</p>
      <p class="project-intro">{esc(p["intro"])}</p>
      <div class="project-overview">
{overview}
      </div>
    </section>
{gallery_block}

    <nav class="project-next" aria-label="Next project">
      <a href="{esc(nxt["slug"])}.html">
        <span class="label mono">Next project</span>
        <span class="next-title">{esc(nxt["title"])} <span class="arrow" aria-hidden="true">&#8594;</span></span>
        <span class="next-sub">{esc(nxt["subtitle"])} — {esc(nxt["year"])}</span>
      </a>
    </nav>
  </main>

  <dialog class="lightbox" id="lightbox" aria-label="Image viewer">
    <button class="lb-btn lb-close" type="button" aria-label="Close image viewer">&#10005;</button>
    <button class="lb-btn lb-prev" type="button" aria-label="Previous image">&#8592;</button>
    <span class="lb-count mono"></span>
    <figure class="lightbox-stage">
      <img alt="">
      <figcaption class="lightbox-caption mono"></figcaption>
    </figure>
    <button class="lb-btn lb-next" type="button" aria-label="Next image">&#8594;</button>
  </dialog>
"""
    title = f'{p["title"]} — {p["subtitle"]} · {site["name"]}'
    description = p.get("intro") or site["metaDescription"]
    return page_shell(data, title=title, description=description, rel=rel, body=body,
                      body_class="page-project", preload_cover=preload,
                      canonical_path=f"/work/{p['slug']}.html"), title


# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------
def main() -> int:
    data = load_content()

    # clean output folder
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "work").mkdir(parents=True)

    # copy static assets
    shutil.copytree(ASSETS, OUT / "assets")

    # home
    (OUT / "index.html").write_text(render_home(data), encoding="utf-8")

    # project pages
    count = 0
    for i, p in enumerate(data["projects"]):
        html_text, _ = render_project(data, i)
        (OUT / "work" / f'{p["slug"]}.html').write_text(html_text, encoding="utf-8")
        count += 1

    # 404 -> back to home (handy on static hosts)
    not_found = page_shell(
        data, title=f'Page not found — {data["site"]["name"]}',
        description="Page not found.",
        rel="/",
        body="""
  <main id="main" class="not-found">
    <div class="not-found-inner">
      <p class="label mono">Error 404</p>
      <h1 class="not-found-title">Lost in <span class="accent">space.</span></h1>
      <p class="not-found-text">The page you are looking for does not exist or has been moved.</p>
      <a class="contact-mail" href="/index.html">Back to the portfolio <span class="arrow" aria-hidden="true">&#8594;</span></a>
    </div>
  </main>
""",
    )
    (OUT / "404.html").write_text(not_found, encoding="utf-8")

    # quick size report
    files = [f for f in OUT.rglob("*") if f.is_file()]
    total_kb = sum(f.stat().st_size for f in files) / 1024
    print(f"Built {count + 2} pages ({len(files)} files, {total_kb:,.0f} KB) -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
