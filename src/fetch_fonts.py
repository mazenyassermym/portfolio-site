"""Downloads the Latin woff2 subsets for the self-hosted fonts (run once)."""
import os
import re
import urllib.request

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
FAMILIES = {
    "archivo": "https://fonts.googleapis.com/css2?family=Archivo:ital,wdth,wght@0,62..125,100..900;1,62..125,100..900&display=swap",
    "jetbrains-mono": "https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400..700&display=swap",
}

os.makedirs(OUT, exist_ok=True)
for name, url in FAMILIES.items():
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    css = urllib.request.urlopen(req, timeout=30).read().decode()
    blocks = re.split(r"/\*\s*", css)
    latin = [b for b in blocks if b.startswith("latin */")]
    print(name, "-> latin blocks:", len(latin))
    for b in latin:
        m = re.search(r"url\((https://[^)]+\.woff2)\)", b)
        style = re.search(r"font-style:\s*(\w+)", b)
        if not m:
            continue
        fname = name + "-latin" + ("-italic" if style and style.group(1) == "italic" else "") + ".woff2"
        dest = os.path.join(OUT, fname)
        r2 = urllib.request.Request(m.group(1), headers={"User-Agent": UA})
        data = urllib.request.urlopen(r2, timeout=30).read()
        with open(dest, "wb") as fh:
            fh.write(data)
        print("   saved", fname, len(data), "bytes")
