#!/usr/bin/env python3
"""Build arjd.cc into ./docs from src/posts and src/pages.

Run: python3 build.py
"""
import html
import re
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).parent
SRC = ROOT / "src"
OUT = ROOT / "docs"
SITE = "https://www.arjd.cc"
NAME = "arjd.cc"
AUTHOR = "arjd-cc"


def read_source(path):
    text = path.read_text(encoding="utf-8")
    head, _, body = text.partition("\n\n")
    meta = {}
    for line in head.splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    return meta, body.strip()


def inline(text):
    """Light inline markup: **bold**, *italic*. Raw HTML passes through."""
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
    return text


RAW_START = ("<div", "<figure", "<p", "<ul", "<ol", "<h", "<blockquote", "<table", "<iframe")


def render_post_body(body):
    out = []
    for block in re.split(r"\n\s*\n", body):
        block = block.strip()
        if not block:
            continue
        if block.startswith(RAW_START):
            out.append(block)
        elif block == "---":
            out.append("<hr>")
        elif block.startswith("## "):
            out.append(f"<h2>{inline(block[3:].strip())}</h2>")
        elif block.startswith("### "):
            out.append(f"<h3>{inline(block[4:].strip())}</h3>")
        elif block.startswith("> "):
            lines = [l[2:] if l.startswith("> ") else l for l in block.splitlines()]
            out.append(f"<blockquote><p>{inline(' '.join(lines))}</p></blockquote>")
        elif all(l.startswith("- ") for l in block.splitlines()):
            items = "".join(f"<li>{inline(l[2:])}</li>" for l in block.splitlines())
            out.append(f"<ul>{items}</ul>")
        else:
            out.append(f"<p>{inline('<br>'.join(block.splitlines()))}</p>")
    return "\n".join(out)


def plain_text(rendered):
    text = re.sub(r"<[^>]+>", " ", rendered)
    return html.unescape(re.sub(r"\s+", " ", text)).strip()


def snippet(rendered, n=170):
    text = plain_text(rendered)
    if len(text) <= n:
        return text
    return text[:n].rsplit(" ", 1)[0] + "…"


def long_date(dt):
    return f"{dt:%A}, {dt:%B} {dt.day}, {dt.year}"


def short_date(dt):
    return f"{dt:%b} {dt.day}, {dt.year}"


def esc(s):
    return html.escape(s, quote=True)


def page(title, path, description, content, kind="website", image=None, published=None):
    full_title = NAME if title == NAME else f"{title} | {NAME}"
    url = SITE + path
    extra = []
    if image:
        extra.append(f'<meta property="og:image" content="{esc(image)}">')
    if published:
        extra.append(f'<meta property="article:published_time" content="{published.isoformat()}">')
    extra = "\n".join(extra)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="{kind}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{url}">
<meta property="og:site_name" content="{NAME}">
{extra}
<link rel="alternate" type="application/atom+xml" title="{NAME}" href="/feed.xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/style.css">
</head>
<body>
<header class="site-header">
<a class="logo" href="/">{NAME}</a>
<nav class="site-nav">
<a href="/">Home</a>
<a href="/p/media.html">Media</a>
<a href="/p/store.html">Store</a>
<a href="/p/buy-me-coffee.html">Support</a>
</nav>
</header>
<main class="wrap">
{content}
</main>
<footer class="site-footer">
<nav>
<a href="/p/about.html">About</a>
<a href="/p/privacy-policy.html">Privacy Policy</a>
<a href="/p/contact.html">Contact</a>
</nav>
<p>© 2026 {NAME}.</p>
</footer>
</body>
</html>
"""


def write(path, text):
    target = OUT / path.lstrip("/")
    if path.endswith("/"):
        target = target / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def post_list(posts, with_snippet=True):
    rows = []
    for p in posts:
        snip = f'<p class="snippet">{esc(p["snippet"])}</p>' if with_snippet else ""
        rows.append(
            f'<li><a href="{p["path"]}"><span class="date">{short_date(p["date"])}</span>'
            f'<span class="item-title">{esc(p["title"])}</span>{snip}</a></li>'
        )
    return '<ul class="post-list">\n' + "\n".join(rows) + "\n</ul>"


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    (OUT / ".nojekyll").write_text("")
    (OUT / "assets").mkdir()
    shutil.copy(SRC / "style.css", OUT / "assets" / "style.css")

    posts = []
    for f in sorted((SRC / "posts").glob("*.txt")):
        meta, body = read_source(f)
        rendered = render_post_body(body)
        posts.append({
            "title": meta["title"],
            "date": datetime.fromisoformat(meta["date"]),
            "path": meta["path"],
            "image": meta.get("image"),
            "body": rendered,
            "snippet": snippet(rendered),
            "words": len(plain_text(rendered).split()),
        })
    posts.sort(key=lambda p: p["date"], reverse=True)

    for i, p in enumerate(posts):
        newer = posts[i - 1] if i > 0 else None
        older = posts[i + 1] if i + 1 < len(posts) else None
        nav = []
        if newer:
            nav.append(f'<a href="{newer["path"]}">← {esc(newer["title"])}</a>')
        if older:
            nav.append(f'<a class="older" href="{older["path"]}">{esc(older["title"])} →</a>')
        content = f"""<article class="post">
<h1>{esc(p["title"])}</h1>
<p class="post-meta">{long_date(p["date"])} · {AUTHOR}</p>
<div class="post-body">
{p["body"]}
</div>
</article>
<nav class="post-nav">{"".join(nav)}</nav>"""
        write(p["path"], page(p["title"], p["path"], p["snippet"], content,
                              kind="article", image=p["image"], published=p["date"]))

    pages = []
    for f in sorted((SRC / "pages").glob("*.html")):
        meta, body = read_source(f)
        body = body.replace("{{POST_LIST}}", post_list(posts, with_snippet=False))
        content = f'<article class="page">\n<h1>{esc(meta["title"])}</h1>\n{body}\n</article>'
        write(meta["path"], page(meta["title"], meta["path"], meta["description"], content))
        pages.append(meta["path"])

    # Archives
    groups, year = [], None
    for p in posts:
        if p["date"].year != year:
            year = p["date"].year
            groups.append(f'<h2 class="year">{year}</h2>')
            groups.append(post_list([q for q in posts if q["date"].year == year], with_snippet=False))
    content = f'<article class="page">\n<h1>Archives</h1>\n<p class="page-note">{len(posts)} posts</p>\n' + "\n".join(groups) + "\n</article>"
    write("/p/archives.html", page("Archives", "/p/archives.html", "Every post published on arjd.cc, by year.", content))
    pages.append("/p/archives.html")

    # Home
    tiles = """<div class="tiles">
<a href="https://voice.arjd.cc"><span class="badge live">Live</span><span class="item-title">Voice AI</span><span class="meta">voice.arjd.cc</span></a>
<a href="https://quiz.arjd.cc"><span class="badge live">Live</span><span class="item-title">Quizzes</span><span class="meta">quiz.arjd.cc</span></a>
<a href="/p/media.html"><span class="badge">All Work</span><span class="item-title">More Projects</span><span class="meta">arjd.cc/media</span></a>
</div>"""
    intro = ('<p class="intro">Essays and notes by Adnil Rey J. Diocampo, a Registered Librarian '
             'writing about learning, focus, AI, and building things.</p>')
    content = f'{intro}\n{tiles}\n<h2 class="section-label">Latest</h2>\n{post_list(posts)}\n<p><a class="arrow" href="/p/archives.html">View all posts →</a></p>'
    write("/", page(NAME, "/", "Essays and notes on learning, focus, AI, and building things, by Adnil Rey J. Diocampo.", content))

    # Old Blogger home page address points to the new home page.
    write("/p/home.html", f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{NAME}</title>
<link rel="canonical" href="{SITE}/"><meta http-equiv="refresh" content="0; url=/">
<meta name="robots" content="noindex"></head>
<body><p><a href="/">{NAME}</a></p></body></html>
""")

    # 404
    content = '<article class="page">\n<h1>Page not found</h1>\n<p>That page has moved or does not exist.</p>\n<p><a href="/">Go to the home page</a> or <a href="/p/archives.html">browse all posts</a>.</p>\n</article>'
    write("/404.html", page("Page not found", "/404.html", "Page not found.", content))

    # Sitemap
    urls = [("/", posts[0]["date"])] + [(p["path"], p["date"]) for p in posts] + [(x, None) for x in pages]
    entries = []
    for path, dt in urls:
        lastmod = f"<lastmod>{dt.date().isoformat()}</lastmod>" if dt else ""
        entries.append(f"<url><loc>{SITE}{path}</loc>{lastmod}</url>")
    (OUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(entries) + "\n</urlset>\n", encoding="utf-8")

    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")

    # Atom feed
    items = []
    for p in posts:
        items.append(f"""<entry>
<title>{esc(p["title"])}</title>
<link href="{SITE}{p["path"]}"/>
<id>{SITE}{p["path"]}</id>
<published>{p["date"].isoformat()}</published>
<updated>{p["date"].isoformat()}</updated>
<summary>{esc(p["snippet"])}</summary>
</entry>""")
    (OUT / "feed.xml").write_text(f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
<title>{NAME}</title>
<link href="{SITE}/"/>
<link rel="self" href="{SITE}/feed.xml"/>
<id>{SITE}/</id>
<updated>{posts[0]["date"].isoformat()}</updated>
<author><name>{AUTHOR}</name></author>
{chr(10).join(items)}
</feed>
""", encoding="utf-8")

    print(f"Built {len(posts)} posts and {len(pages) + 1} pages into {OUT}")
    for p in sorted(posts, key=lambda p: p["words"]):
        print(f'{p["words"]:5d} words  {p["title"]}')


if __name__ == "__main__":
    main()
