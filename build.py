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
    content/about.json           About text, portrait, capabilities, tools, stats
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

    premise = work["premise"]
    premise_html = esc(premise)
    if premise.endswith("."):
        premise_html = esc(premise[:-1]) + '<span class="accent">.</span>'

    work_html = f"""
  <main id="main">
    <section class="section work" id="work" aria-labelledby="work-title">
      <header class="work-intro">
        <p class="label mono">{esc(work["label"])}</p>
        <h1 class="premise" id="work-title">{premise_html}</h1>
      </header>
      <div class="work-grid" id="work-grid">{''.join(cards)}
      </div>
      <p class="work-note mono">{esc(work["note"])}</p>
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
    stats = "\n".join(
        f'            <div class="stat"><span class="stat-value">{esc(s["value"])}</span>'
        f'<span class="stat-label mono">{esc(s["label"])}</span></div>'
        for s in about["stats"]
    )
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
          <div class="about-block">
            <p class="label mono">{esc(about["toolsLabel"])}</p>
            <ul class="tools">{tools}</ul>
          </div>
          <div class="stats">
{stats}
          </div>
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
def render_project(data: dict, index: int) -> tuple[str, str]:
    site = data["site"]
    labels = category_labels(data)
    projects = data["projects"]
    p = projects[index]
    nxt = projects[(index + 1) % len(projects)]
    rel = "../"

    meta_rows = [
        ("Client", p.get("client")),
        ("Year", p.get("year")),
        ("Category", labels.get(p["category"], p["category"])),
        ("Role", p.get("role")),
        ("Software", p.get("software")),
        ("Deliverables", p.get("deliverables")),
    ]
    meta_html = "\n".join(
        f'            <div><dt class="mono">{esc(k)}</dt><dd>{esc(v)}</dd></div>'
        for k, v in meta_rows if v
    )

    gallery = []
    for i, g in enumerate(p["gallery"], start=1):
        wide = " g-item--wide" if g.get("wide") else ""
        gallery.append(f"""
          <figure class="g-item{wide}">
            <img src="../{esc(g["src"])}" alt="{esc(g["alt"])}" width="1600" height="1200" loading="lazy" decoding="async">
            <figcaption class="mono"><span aria-hidden="true">{i:02d}</span>{esc(g["caption"])}</figcaption>
          </figure>""")

    overview = "\n".join(f'            <p>{esc(t)}</p>' for t in p.get("overview", []))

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

    <figure class="project-cover">
      <img src="../{esc(p["cover"])}" alt="{esc(p["coverAlt"])}" width="1600" height="1200" fetchpriority="high" decoding="async">
    </figure>

    <section class="project-body" aria-label="Project overview">
      <aside class="project-meta">
        <dl>
{meta_html}
        </dl>
      </aside>
      <div class="project-copy">
        <p class="label mono">Overview</p>
        <p class="project-intro">{esc(p["intro"])}</p>
{overview}
      </div>
    </section>

    <section class="project-gallery" aria-label="Project gallery">
      <div class="gallery-grid">{''.join(gallery)}
      </div>
    </section>

    <nav class="project-next" aria-label="Next project">
      <a href="{esc(nxt["slug"])}.html">
        <span class="label mono">Next project</span>
        <span class="next-title">{esc(nxt["title"])} <span class="arrow" aria-hidden="true">&#8594;</span></span>
        <span class="next-sub">{esc(nxt["subtitle"])} — {esc(nxt["year"])}</span>
      </a>
    </nav>
  </main>
"""
    title = f'{p["title"]} — {p["subtitle"]} · {site["name"]}'
    description = p.get("intro") or site["metaDescription"]
    return page_shell(data, title=title, description=description, rel=rel, body=body,
                      body_class="page-project", preload_cover=p["cover"],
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
