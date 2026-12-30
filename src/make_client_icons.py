"""
Builds the black monochrome client marks used in the About -> Clients row.

Sources (downloaded from the clients' own sites, kept in src/client_logos/):
  bloom_og.png      Bloom Perfumes  -> deer glyph only
  aromatic.svg      Aromatic        -> flower emblem paths only (vector, ink colour)
  rasma_favicon.png Rasma           -> Arabic calligraphy mark only
  terra_og.png      Terra Perfumes  -> geometric emblem only

Output: assets/img/clients/{bloom.png, aromatic.svg, rasma.png, terra.png}

Run:  python src/make_client_icons.py
"""
import re
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "client_logos"
OUT = ROOT / "assets" / "img" / "clients"
OUT.mkdir(parents=True, exist_ok=True)

INK = (13, 13, 11)  # --ink


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def ink_from_image(path: Path) -> np.ndarray:
    """Logo mask 0..1: uses the transparency channel when the file has one,
    otherwise treats darkness as ink (dark logo on a white/light background)."""
    im = Image.open(path).convert("RGBA")
    arr = np.asarray(im).astype(np.float32) / 255.0
    a = arr[..., 3]
    if (a < 0.5).mean() > 0.05:          # transparent background -> alpha channel is the mask
        return np.clip(a, 0, 1)
    lum = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
    return np.clip((1.0 - lum - 0.06) / 0.82, 0, 1)


def row_blocks(alpha: np.ndarray, thresh: float = 0.06, min_gap: int = 4) -> list[tuple[int, int]]:
    """Finds vertical groups of non-empty rows (logo parts separated by white space)."""
    rows = (alpha > thresh).sum(axis=1) > 0
    blocks, start, gap = [], None, 0
    for y, on in enumerate(rows):
        if on:
            if start is None:
                start = y
            gap = 0
        elif start is not None:
            gap += 1
            if gap >= min_gap:
                blocks.append((start, y - gap + 1))
                start, gap = None, 0
    if start is not None:
        blocks.append((start, len(rows)))
    return blocks


def trim(alpha: np.ndarray) -> np.ndarray:
    ys, xs = np.where(alpha > 0.04)
    return alpha[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def save_ink(alpha: np.ndarray, out: Path, canvas: int = 160, pad: float = 0.04) -> None:
    """Writes a transparent PNG: ink-coloured pixels, alpha from the logo scan."""
    alpha = trim(alpha)
    h, w = alpha.shape
    scale = (canvas * (1 - 2 * pad)) / max(w, h)
    nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
    a = np.asarray(Image.fromarray((alpha * 255).astype(np.uint8)).resize((nw, nh), Image.LANCZOS)).astype(np.float32) / 255.0
    full = np.zeros((canvas, canvas), np.float32)
    x0, y0 = (canvas - nw) // 2, (canvas - nh) // 2
    full[y0:y0 + nh, x0:x0 + nw] = a
    rgba = np.zeros((canvas, canvas, 4), np.uint8)
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = INK
    rgba[..., 3] = (np.clip(full, 0, 1) * 255).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(out, optimize=True)
    print(f"  -> {out.relative_to(ROOT)}  {canvas}x{canvas}  ({out.stat().st_size} bytes)")


# ---------------------------------------------------------------------------
# 1. Bloom — deer glyph (top block of the logo lockup)
# ---------------------------------------------------------------------------
alpha = ink_from_image(SRC / "bloom_og.png")
letter_rows = (alpha[:, 60:320] > 0.06).any(axis=1)      # the "B" columns contain only the wordmark
letter_start = int(np.argmax(letter_rows))
print("bloom: wordmark starts at row", letter_start)
deer = alpha[50:letter_start - 2, :].copy()
deer[:, :380] = 0                                          # keep only the deer glyph, no stray marks
save_ink(deer, OUT / "bloom.png")

# ---------------------------------------------------------------------------
# 2. Terra — emblem (top block of the lockup)
# ---------------------------------------------------------------------------
alpha = ink_from_image(SRC / "terra_og.png")
blocks = row_blocks(alpha)
print("terra blocks:", blocks)
top, bottom = blocks[0]
save_ink(alpha[top:bottom], OUT / "terra.png")

# ---------------------------------------------------------------------------
# 3. Rasma — Arabic calligraphy mark (top block of the favicon)
# ---------------------------------------------------------------------------
alpha = ink_from_image(SRC / "rasma_favicon.png")
blocks = row_blocks(alpha, thresh=0.08, min_gap=3)
print("rasma blocks:", blocks)
top, bottom = blocks[0]
save_ink(alpha[top:bottom], OUT / "rasma.png", pad=0.02)

# ---------------------------------------------------------------------------
# 4. Aromatic — flower emblem (the first 6 paths of the official SVG)
# ---------------------------------------------------------------------------
svg = (SRC / "aromatic.svg").read_text(encoding="utf-8")
paths = re.findall(r"<path[^>]*\bd=\"([^\"]+)\"", svg)
print("aromatic paths:", len(paths))
emblem = paths[:6]
icon_svg = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="250 18 346 260" role="img" aria-label="Aromatic">\n'
    f'  <g fill="#0d0d0b">\n' + "".join(f'    <path d="{d}"/>\n' for d in emblem) + "  </g>\n</svg>\n"
)
(OUT / "aromatic.svg").write_text(icon_svg, encoding="utf-8")
print(f"  -> {(OUT / 'aromatic.svg').relative_to(ROOT)}  ({(OUT / 'aromatic.svg').stat().st_size} bytes)")
