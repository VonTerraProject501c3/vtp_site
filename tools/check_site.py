#!/usr/bin/env python3
"""Static checks for the VTP website. No dependencies, no build step.

Run locally before pushing:
    python3 tools/check_site.py

Exit 0 = clean. Exit 1 = at least one ERROR. Warnings never fail the build.

Every check here exists because the problem it catches was actually found on this site.
`main` is production — GitHub Pages rebuilds vonterraproject.org on every push — so there is
no staging environment to catch these later.
"""

from __future__ import annotations

import html
import json
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr"}
SKIP_DIRS = {".git", ".github", "build", "node_modules", "tools"}

# Brand rule (vtp_voice guidelines/voice-and-tone.md, Punctuation): no arrows in copy, ever.
# A link says where it goes; "Read the announcement ->" is decoration. Founder, 2026-10-19.
# Covers the arrow block, the arrow dingbats, guillemets and angle quotes used as arrows, the
# small triangles used as carets, and their HTML entities and CSS escapes.
ARROW_CHARS = "\u2190-\u21ff\u27f0-\u27ff\u2794-\u27bf\u2b00-\u2b2f\u00ab\u00bb\u2039\u203a\u25b2-\u25c5"
ARROWS = re.compile(
    "[" + ARROW_CHARS + "]"
    r"|&(?:[lrudh]arr|[lrudh]Arr|[lr]aquo|[lr]saquo|[lr]arrw|[lr]arrhk|xrarr|xlarr|blacktriangle(?:down|left|right)?|triangle(?:down|left|right)?);"
    r"|&#(?:x(?:21[9a-f][0-9a-f]|27[9a-f][0-9a-f]|2b[0-2][0-9a-f]|203[9a]|a[b]|bb|25b[2-9a-f]|25c[0-5])|8592|8593|8594|8595|8596|8249|8250|171|187);",
    re.I)
CSS_ARROWS = re.compile(r"[" + ARROW_CHARS + r"]|\\(?:0{0,2}21[9a-f][0-9a-f]|0{0,2}27[9a-f][0-9a-f]|0{0,2}25b[2-9a-f]|0{0,2}25c[0-5]|0{0,2}203[9a]|0{0,4}a[b]|0{0,4}bb)\b", re.I)


def blank(text: str, pattern: str) -> str:
    """Blank out matches of `pattern` (comments) but keep their newlines, so line numbers hold."""
    return re.sub(pattern, lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)

errors: list[str] = []
warnings: list[str] = []


def err(page: Path, msg: str) -> None:
    errors.append(f"{page.relative_to(ROOT)}: {msg}")


def warn(page: Path, msg: str) -> None:
    warnings.append(f"{page.relative_to(ROOT)}: {msg}")


def pages() -> list[Path]:
    out = []
    for p in sorted(ROOT.rglob("*.html")):
        if any(part in SKIP_DIRS for part in p.relative_to(ROOT).parts):
            continue
        out.append(p)
    return out


class Doc(HTMLParser):
    """Collects structure while checking nesting."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, tuple[int, int]]] = []
        self.nesting: list[str] = []
        self.ids: dict[str, int] = {}
        self.imgs: list[tuple[dict, int]] = []
        self.links: list[tuple[dict, int]] = []
        self.headings: list[tuple[int, int]] = []
        self.title = ""
        self.metas: list[dict] = []
        self.has_lang = False
        self.has_charset = False
        self.has_viewport = False
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        line = self.getpos()[0]

        if tag == "html":
            self.has_lang = bool(a.get("lang"))
        if tag == "meta":
            self.metas.append(a)
            if "charset" in a:
                self.has_charset = True
            if a.get("name") == "viewport":
                self.has_viewport = True
        if tag == "title":
            self._in_title = True
        if tag == "img":
            self.imgs.append((a, line))
        if tag == "a":
            self.links.append((a, line))
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.headings.append((int(tag[1]), line))
        if "id" in a:
            self.ids[a["id"]] = self.ids.get(a["id"], 0) + 1

        if tag not in VOID:
            self.stack.append((tag, self.getpos()))

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in VOID:
            return
        if not self.stack:
            self.nesting.append(f"stray </{tag}> at line {self.getpos()[0]}")
            return
        if self.stack[-1][0] == tag:
            self.stack.pop()
            return
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                for unclosed, pos in self.stack[i + 1:]:
                    self.nesting.append(f"unclosed <{unclosed}> opened line {pos[0]}")
                del self.stack[i:]
                return
        self.nesting.append(f"stray </{tag}> at line {self.getpos()[0]}")

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def resolve(page: Path, href: str) -> Path | None:
    """Map an href to a file on disk, or None if it isn't a local file ref."""
    u = urlparse(href)
    if u.scheme or u.netloc:
        return None
    path = unquote(u.path)
    if not path:
        return None
    base = ROOT if path.startswith("/") else page.parent
    target = (base / path.lstrip("/")).resolve()
    if target.is_dir():
        target = target / "index.html"
    return target


# --- articles (ARTICLES.md) ---
# Every page in the Articles menu carries the same parts: label, byline with the author's
# headshot, name and role, dates, methods, author box, corrections line, sources, and Article
# JSON-LD. The parts come from the Trust Project's Trust Indicators and Google's Article
# structured data; ARTICLES.md lists them. The byline is checked against the author's team page,
# so a role typed by hand cannot drift from the one the site already renders from the record.
SITE = "https://vonterraproject.org/"
ARTICLE_LD_TYPES = {"Article", "NewsArticle", "Report", "AnalysisNewsArticle", "BlogPosting"}
ARTICLE_LABELS = {"News", "Guide", "Report", "Analysis", "Opinion"}
ARTICLE_LD_KEYS = ("headline", "description", "datePublished", "dateModified", "author", "publisher")
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}$")
ARTICLE_INDEX = "articles/index.html" # the listing every article appears on, newest first
# An article lives at articles/<slug>/index.html, so its address is /articles/<slug>/.
ARTICLE_PATH = re.compile(r"articles/[a-z0-9-]+/index\.html$")


def text(fragment: str) -> str:
    """Visible text of an HTML fragment, entities decoded, whitespace collapsed."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def block(raw: str, cls: str) -> str | None:
    """Inner HTML of the first element whose class list includes `cls`, or None."""
    m = re.search(r'<([a-z0-9]+)\b[^>]*\bclass="(?:[^"]*\s)?' + re.escape(cls) + r'(?:\s[^"]*)?"[^>]*>', raw)
    if not m:
        return None
    tag = m.group(1)
    if tag in VOID:
        return ""
    depth = 1
    for t in re.finditer(r"<(/?)" + tag + r"\b[^>]*>", raw[m.end():], re.I):
        depth += -1 if t.group(1) else 1
        if depth == 0:
            return raw[m.end():m.end() + t.start()]
    return None


def h1_text(raw: str) -> str:
    m = re.search(r"<h1\b[^>]*>(.*?)</h1>", raw, re.S)
    return text(m.group(1)) if m else ""


def ld_nodes(raw: str):
    for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', raw, re.S):
        try:
            data = json.loads(m.group(1))
        except Exception:
            continue                                  # syntax is reported by main()
        stack = [data]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                yield node
                stack.extend(node.values())
            elif isinstance(node, list):
                stack.extend(node)


# In-text citations link to their source (ARTICLES.md, Citations). A citation is matched to its
# entry in the Sources list by author and year; when that entry gives a web address, the citation
# must be a link, so a reader goes from the sentence to the source in one step. A source with no
# public address (a VTP record, an interview) stays plain text.
CITE_YEAR = r"(?:\b(?:19|20)\d{2}[a-z]?(?![-\d])|\bn\.d\.(?:-[a-z])?)"


def cite_author(s: str) -> str:
    """An author as written in a citation or a reference, reduced for comparison."""
    s = re.sub(r"\[[^\]]*\]", "", html.unescape(s))
    return re.sub(r"\s+", " ", s).strip(" .,;").casefold()


def source_index(sources: str) -> list[tuple[str, str, str | None]]:
    """(author, year, url or None) for each entry in the Sources list."""
    out = []
    for li in re.findall(r"<li\b[^>]*>(.*?)</li>", sources, re.S):
        m = re.match(r"(.*?)\.?\s*\((" + CITE_YEAR + r")[^)]*\)", text(li))
        if m:
            href = re.search(r'href="(https?://[^"]+)"', li)
            out.append((cite_author(m.group(1)), m.group(2), href.group(1) if href else None))
    return out


def unlinked_citations(body: str, index: list[tuple[str, str, str | None]]) -> list[str]:
    """Plain-text citations in `body` whose source has a web address."""
    plain = text(re.sub(r"<a\b[^>]*>.*?</a>", " ", body, flags=re.S))
    found = []
    for m in re.finditer(r"\(([^()]*)\)", plain):
        author = ""
        for seg in m.group(1).split(";"):
            years = list(re.finditer(CITE_YEAR, seg))
            if not years:
                continue
            author = cite_author(seg[:years[0].start()]) or author
            for y in years:
                before = plain[:m.start()].rstrip().casefold()
                for src_author, src_year, url in index:
                    named = author == src_author or (not author and before.endswith(src_author))
                    if named and y.group(0) == src_year and url:
                        found.append(f"{src_author}, {src_year}")
    return found


def page_of(href: str) -> str:
    """The page file an on-site href points at: 'articles/x/' and '/articles/x/' are articles/x/index.html."""
    path = href.split("#")[0].lstrip("/")
    return path + "index.html" if path.endswith("/") or not path else path


def menu_articles() -> list[str]:
    """Pages linked from the Articles menu in _partials.js, the generator for every page's nav."""
    src = (ROOT / "_partials.js").read_text(encoding="utf-8")
    m = re.search(r">Articles</a>.*?</div>", src, re.S)
    found = re.findall(r'href=\\?"([^"\\]+)\\?"', m.group(0)) if m else []
    return [p for p in map(page_of, found) if p != ARTICLE_INDEX]   # the listing page is not an article


def listed_articles() -> dict[str, str]:
    """Headline by page, as written on the listing page (articles/index.html)."""
    idx = ROOT / ARTICLE_INDEX
    if not idx.exists():
        return {}
    raw = idx.read_text(encoding="utf-8")
    return {page_of(href): text(title) for href, title in
            re.findall(r'<li class="article-item">.*?<h2><a href="([^"]+)">(.*?)</a></h2>', raw, re.S)}


def check_articles(all_pages: list[Path]) -> None:
    menu = menu_articles()
    listed = listed_articles()
    team_cards = (ROOT / "team.html").read_text(encoding="utf-8")
    for page in all_pages:
        raw = page.read_text(encoding="utf-8", errors="replace")
        is_article = re.search(r'<meta[^>]+property="og:type"[^>]+content="article"', raw)
        name = str(page.relative_to(ROOT))
        if name in menu and not is_article:
            err(page, 'in the Articles menu but not marked <meta property="og:type" content="article">, '
                      "so the article standard (ARTICLES.md) is not being checked on it")
        if not is_article:
            continue

        def need(ok, msg):
            if not ok:
                err(page, f"article standard (ARTICLES.md): {msg}")

        need(ARTICLE_PATH.match(name),
             "an article lives at articles/<slug>/index.html, so its address is /articles/<slug>/")
        address = SITE + name[:-len("index.html")]
        need(f'<link rel="canonical" href="{address}">' in raw, f"the canonical link must be {address}")
        need(name in menu, "not listed in the Articles menu in _partials.js")
        arts = [n for n in ld_nodes(raw) if n.get("@type") in ARTICLE_LD_TYPES]
        need(len(arts) == 1, f"needs exactly one JSON-LD Article node, found {len(arts)}")
        if len(arts) != 1:
            continue
        art = arts[0]
        for key in ARTICLE_LD_KEYS:
            need(art.get(key), f"JSON-LD Article has no {key!r}")
        published, modified = str(art.get("datePublished", "")), str(art.get("dateModified", ""))
        need(ISO_DATE.match(published) and ISO_DATE.match(modified),
             "datePublished and dateModified must be YYYY-MM-DD")
        need(modified >= published, "dateModified is before datePublished")
        need((art.get("publisher") or {}).get("@id") == SITE + "#organization",
             f'publisher must be {{"@id": "{SITE}#organization"}}')
        need(h1_text(raw) == art.get("headline"), "the <h1> and the JSON-LD headline differ")
        need(name in listed, "not listed on the Articles page (articles/index.html)")
        need(name not in listed or listed[name] == h1_text(raw),
             "the headline on the Articles page (articles/index.html) differs from the <h1>")

        label = block(raw, "article-label")
        need(label is not None and text(label) in ARTICLE_LABELS,
             f"needs a <p class=\"article-label\"> reading one of {sorted(ARTICLE_LABELS)}")
        for part in ("sub-lede", "lead", "article-methods", "article-author", "article-feedback", "sources"):
            need(block(raw, part) is not None, f'no element with class "{part}"')
        sources = block(raw, "sources") or ""
        need("<li" in sources, "the sources section has no entries")
        main = raw[raw.find("<main"):]
        cut = re.search(r'<section\b[^>]*\bclass="(?:[^"]*\s)?sources(?:\s[^"]*)?"', main)
        for cite in sorted(set(unlinked_citations(main[:cut.start()] if cut else main, source_index(sources)))):
            need(False, f"citation ({cite}) is plain text; link it to the source's address from the Sources list")
        need("contact@vonterraproject.org" in (block(raw, "article-feedback") or ""),
             "the corrections section does not give contact@vonterraproject.org")

        byline = block(raw, "byline")
        need(byline is not None, 'no <div class="byline">')
        byline = (byline or "").replace('href="/', 'href="').replace('src="/', 'src="')
        need(f'datetime="{published}"' in byline, f"the byline does not show the published date {published}")
        if modified != published:
            need(f'datetime="{modified}"' in byline, f"the byline does not show the updated date {modified}")

        authors = art.get("author")
        authors = authors if isinstance(authors, list) else [authors] if authors else []
        about = (block(raw, "article-author") or "").replace('href="/', 'href="').replace('src="/', 'src="')
        for a in authors:
            if not isinstance(a, dict) or a.get("@type") != "Person":
                need(False, "every JSON-LD author must be a Person with a team page")
                continue
            for key in ("name", "jobTitle", "url", "image"):
                need(a.get(key), f"JSON-LD author has no {key!r}")
            url = str(a.get("url", ""))
            slug = url[len(SITE):] if url.startswith(SITE) else ""
            team = ROOT / slug
            if not (slug.startswith("team-") and team.exists()):
                need(False, f"author url {url!r} is not a team page on this site")
                continue
            tp = team.read_text(encoding="utf-8")
            role = block(tp, "sub-lede")
            avatar = re.search(r'<img class="bio-band-avatar" src="([^"]+)"', tp)
            need(h1_text(tp) == a.get("name"), f"author name {a.get('name')!r} differs from {slug}")
            need(role is not None and text(role) == a.get("jobTitle"),
                 f"author role {a.get('jobTitle')!r} differs from the one on {slug}")
            need(avatar and unquote(urlparse(str(a.get("image", ""))).path).lstrip("/") == avatar.group(1),
                 f"author image differs from the headshot on {slug}")
            card = re.search(r'<p class="bio">((?:(?!</p>).)*)</p>\s*<a href="' + re.escape(slug) + '"', team_cards, re.S)
            for where, frag in (("byline", byline), ("about-the-author section", about)):
                need(f'href="{slug}"' in frag, f"the {where} does not link to {slug}")
                need(avatar and f'src="{avatar.group(1)}"' in frag, f"the {where} does not show the headshot from {slug}")
                need(a.get("name", "") in text(frag), f"the {where} does not name {a.get('name')!r}")
                need(a.get("jobTitle", "") in text(frag), f"the {where} does not give the role {a.get('jobTitle')!r}")
            need(card and text(card.group(1)) in text(about),
                 f"the about-the-author section does not carry the one-line bio from the team.html card")


def main() -> int:
    all_pages = pages()
    if not all_pages:
        print("no pages found", file=sys.stderr)
        return 1

    titles: dict[str, list[str]] = {}
    linked_to: set[Path] = set()

    for page in all_pages:
        raw = page.read_text(encoding="utf-8", errors="replace")
        doc = Doc()
        doc.feed(raw)
        for tag, pos in doc.stack:
            doc.nesting.append(f"unclosed <{tag}> opened line {pos[0]}")

        # --- structure ---
        for n in doc.nesting:
            err(page, f"malformed HTML: {n}")
        for elem_id, count in doc.ids.items():
            if count > 1:
                err(page, f'duplicate id="{elem_id}" ({count}x) — invalid, breaks anchors and a11y')

        # --- arrows (brand rule) ---
        for m in ARROWS.finditer(blank(raw, r"<!--.*?-->")):
            line = raw.count("\n", 0, m.start()) + 1
            err(page, f"arrow {m.group(0)!r} at line {line}: the brand bans arrows in copy (vtp_voice voice-and-tone, Punctuation)")

        if not raw.lstrip().lower().startswith("<!doctype html>"):
            err(page, "missing <!DOCTYPE html>")
        if not doc.has_lang:
            err(page, "<html> missing lang attribute — screen readers guess the language")
        if not doc.has_charset:
            err(page, "missing <meta charset>")
        if not doc.has_viewport:
            err(page, "missing <meta name=viewport> — page will not scale on mobile")

        # --- light/dark theme ---
        # js/theme.js must load in <head>, before the stylesheet. Without it the page ignores the
        # reader's light setting and the theme switch in the shared header stays hidden; loaded
        # later, a reader who chose light sees the page flash dark first.
        css_at = raw.find("css/style.css")
        if css_at != -1:
            js_at = raw.find("js/theme.js")
            if js_at == -1 or js_at > css_at:
                err(page, "js/theme.js missing or after the stylesheet: copy the <script> line above "
                          "<link rel=\"stylesheet\"> from any other page")

        # --- title / description ---
        t = doc.title.strip()
        if not t:
            err(page, "missing or empty <title>")
        else:
            titles.setdefault(t, []).append(str(page.relative_to(ROOT)))
        if not any(m.get("name") == "description" for m in doc.metas):
            warn(page, "no meta description — search engines and link previews invent one")

        # --- headings ---
        h1s = [ln for lvl, ln in doc.headings if lvl == 1]
        if len(h1s) == 0:
            warn(page, "no <h1>")
        elif len(h1s) > 1:
            warn(page, f"{len(h1s)} <h1> elements (lines {h1s}) — expected exactly one")
        prev = 0
        for lvl, line in doc.headings:
            if prev and lvl > prev + 1:
                warn(page, f"heading jumps h{prev} to h{lvl} at line {line} — skipped level")
            prev = lvl

        # --- images ---
        for a, line in doc.imgs:
            if "alt" not in a:
                err(page, f'<img> missing alt at line {line} (src={a.get("src","?")})')
            src = a.get("src", "")
            target = resolve(page, src)
            if target is not None and not target.exists():
                err(page, f"image not found at line {line}: {src}")

        # --- links ---
        for a, line in doc.links:
            href = a.get("href")
            if href is None:
                continue
            if href == "#":
                warn(page, f'dead placeholder href="#" at line {line}')
                continue
            if a.get("target") == "_blank":
                rel = (a.get("rel") or "").lower()
                if "noopener" not in rel:
                    err(page, f'target="_blank" without rel="noopener" at line {line} — tabnabbing risk')
            target = resolve(page, href.split("#")[0]) if not href.startswith("#") else None
            if target is not None:
                if target.exists():
                    linked_to.add(target)
                else:
                    err(page, f"broken link at line {line}: {href}")

    # --- JSON-LD validity ---
    # Structured data is consumed by machines without a human reading the page, so a
    # syntactically broken block fails silently and invisibly.
    import json as _json
    for page in all_pages:
        raw = page.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', raw, re.S):
            try:
                _json.loads(m.group(1))
            except Exception as exc:
                err(page, f"invalid JSON-LD: {exc}")

    check_articles(all_pages)

    # --- shell drift ---
    # Superseded by tools/sync_shell.mjs --check, which diffs the ACTUAL rendered
    # shell against _partials.js instead of probing for a handful of strings. The
    # probe version passed while the generator still carried the pre-restructure
    # ribbon, which is exactly the drift it was meant to catch.

    # --- gitignored but tracked ---
    gi = ROOT / ".gitignore"
    if gi.exists():
        import subprocess
        try:
            tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True,
                                     text=True, timeout=20).stdout.split()
            for pat in [l.strip().rstrip("/") for l in gi.read_text().splitlines()
                        if l.strip() and not l.startswith("#")]:
                if "*" in pat or "." == pat:
                    continue
                hits = [t for t in tracked if t == pat or t.startswith(pat + "/")]
                if hits:
                    warnings.append(
                        f".gitignore: '{pat}' is ignored but {len(hits)} file(s) are still "
                        f"tracked — edits to them will be committed while new files are not")
        except Exception:
            pass

    # --- duplicate titles ---
    for t, where in titles.items():
        if len(where) > 1:
            warn(ROOT / "sitemap.xml", f'duplicate <title> "{t}" on: {", ".join(where)}')

    # --- arrows in stylesheets: a CSS `content:` arrow is still an arrow on the page ---
    for css in sorted(ROOT.rglob("*.css")):
        if any(part in SKIP_DIRS for part in css.relative_to(ROOT).parts):
            continue
        text = css.read_text(encoding="utf-8", errors="replace")
        for m in CSS_ARROWS.finditer(blank(text, r"/\*.*?\*/")):
            line = text.count("\n", 0, m.start()) + 1
            err(css, f"arrow {m.group(0)!r} at line {line}: the brand bans arrows (vtp_voice voice-and-tone, Punctuation)")

    # --- orphans ---
    # A noindex redirect stub is unlinked ON PURPOSE: it exists to catch inbound
    # links from outside the site after a URL changes, so nothing here should
    # point at it. Same reasoning as the sitemap exemption below. Flagging these
    # trains people to ignore the orphan warning, which is worth keeping sharp.
    entry = {"index.html", "404.html"}
    for page in all_pages:
        if page.name in entry or page in linked_to:
            continue
        body = page.read_text(encoding="utf-8", errors="replace")
        is_noindex = re.search(r'<meta[^>]+name=["\']robots["\'][^>]+noindex', body, re.I)
        redirects = re.search(r'<meta[^>]+http-equiv=["\']refresh["\']', body, re.I)
        if is_noindex and redirects:
            continue
        warn(page, "orphan — no other page links to it")

    # --- sitemap consistency ---
    sm = ROOT / "sitemap.xml"
    if not sm.exists():
        warn(ROOT / "sitemap.xml", "no sitemap.xml")
    else:
        listed = set(re.findall(r"<loc>\s*([^<]+?)\s*</loc>", sm.read_text(encoding="utf-8")))
        def _norm(u):
            q = urlparse(u).path.lstrip("/")
            if q == "" or q.endswith("/"):
                q += "index.html"
            return q
        listed_paths = {_norm(u) for u in listed}
        actual = {str(p.relative_to(ROOT)) for p in all_pages} - {"404.html"}
        for missing in sorted(listed_paths - actual):
            cand = ROOT / missing
            if not cand.exists() and not (cand / "index.html").exists():
                errors.append(f"sitemap.xml: lists a page that does not exist: {missing}")
        # A page that declares robots=noindex SHOULD be absent from the sitemap — listing it
        # would contradict the page's own directive. Only flag indexable pages.
        for absent in sorted(actual - listed_paths):
            body = (ROOT / absent).read_text(encoding="utf-8", errors="replace")
            if re.search(r'<meta[^>]+name=["\']robots["\'][^>]+noindex', body, re.I):
                continue
            warnings.append(f"sitemap.xml: {absent} is not listed")

    # --- report ---
    for w in warnings:
        print(f"WARN  {w}")
    if warnings and errors:
        print()
    for e in errors:
        print(f"ERROR {e}")

    print()
    print(f"{len(all_pages)} pages checked — {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
