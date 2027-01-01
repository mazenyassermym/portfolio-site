import re, json, sys, urllib.request, html
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"}
codes = ["C-28wiMNN8O","C-28tMXNC-0","C-28kiIte9h","C8pgjWZv-We","C8pgf-2v2rB","C8pgaeRPMrZ"]
for c in codes:
    url = f"https://www.instagram.com/p/{c}/embed/captioned/"
    try:
        req = urllib.request.Request(url, headers=UA)
        page = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    except Exception as e:
        print(c, "ERR", e); continue
    open(f"src/bloom_dl/embed_{c}.html", "w", encoding="utf-8").write(page)
    has_video = ("video_url" in page) or ('"is_video":true' in page) or ("VideoObject" in page)
    print(f"== {c}: {len(page)} chars | video markers: {has_video} | display_url: {'display_url' in page}")
    m = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', page) or re.search(r'<meta[^>]+content="([^"]+)"[^>]+property="og:image"', page)
    if m: print("   og:image:", html.unescape(m.group(1))[:130])
    m = re.search(r'<meta[^>]+property="og:video"[^>]+content="([^"]+)"', page)
    if m: print("   og:video:", html.unescape(m.group(1))[:130])
    mt = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]*)"', page)
    if mt: print("   og:title:", html.unescape(mt.group(1))[:110])
