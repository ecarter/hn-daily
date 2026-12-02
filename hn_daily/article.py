"""Fetch a linked page: readable text for the summary, and its preview image URL."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from urllib.parse import urljoin

import httpx

MAX_BYTES = 3_000_000
SKIP_ALWAYS = {"script", "style", "noscript", "svg", "template", "iframe"}
SKIP_CHROME = {"nav", "footer", "header", "aside", "form"}
BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article", "pre"}


class _Page(HTMLParser):
    def __init__(self, skip: set[str]) -> None:
        super().__init__(convert_charrefs=True)
        self.skip = skip
        self.depth = 0
        self.text: list[str] = []
        self.meta: dict[str, str] = {}
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "meta":
            key = (a.get("property") or a.get("name") or "").lower()
            if key and a.get("content") and key not in self.meta:
                self.meta[key] = a["content"].strip()
        elif tag == "link" and "image_src" in a.get("rel", "") and a.get("href"):
            self.meta.setdefault("image_src", a["href"])
        if tag == "title":
            self._in_title = True
        if tag in self.skip:
            self.depth += 1
        elif tag in BLOCK and not self.depth:
            self.text.append("\n")

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in self.skip and self.depth:
            self.depth -= 1

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self.depth:
            self.text.append(data)


def _readable(markup: str, skip: set[str]) -> _Page:
    page = _Page(skip)
    try:
        page.feed(markup)
        page.close()
    except Exception:
        pass
    return page


def _squash(parts: list[str]) -> str:
    text = "".join(parts)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def fetch(client: httpx.Client, url: str, limit: int = 12000) -> dict:
    """Return {kind, text, description, image, final_url}; never raises."""
    out = {"kind": "none", "text": "", "description": "", "image": None, "final_url": url}
    try:
        with client.stream("GET", url) as r:
            out["final_url"] = str(r.url)
            if r.status_code >= 400:
                out["kind"] = f"http {r.status_code}"
                return out
            ctype = r.headers.get("content-type", "").lower()
            if "pdf" in ctype:
                out["kind"] = "pdf"
                return out
            if "html" not in ctype and "xml" not in ctype:
                out["kind"] = ctype.split(";")[0] or "unknown"
                return out
            body = bytearray()
            for chunk in r.iter_bytes():
                body.extend(chunk)
                if len(body) > MAX_BYTES:
                    break
            markup = body.decode(r.encoding or "utf-8", errors="replace")
    except Exception as exc:
        out["kind"] = f"error {type(exc).__name__}"
        return out

    page = _readable(markup, SKIP_ALWAYS | SKIP_CHROME)
    text = _squash(page.text)
    if len(text) < 600:
        # An unclosed <nav> or <header> can swallow the whole body; retry without them.
        loose = _squash(_readable(markup, SKIP_ALWAYS).text)
        if len(loose) > len(text):
            text = loose
    m = page.meta
    image = m.get("og:image") or m.get("og:image:url") or m.get("twitter:image") or m.get("twitter:image:src") or m.get("image_src")
    out.update(
        kind="html",
        text=text[:limit],
        description=m.get("og:description") or m.get("description") or "",
        image=urljoin(out["final_url"], image) if image else None,
    )
    return out
