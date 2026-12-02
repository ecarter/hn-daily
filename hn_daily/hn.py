"""Stories and comment threads from the Hacker News Firebase API and Algolia."""

from __future__ import annotations

import html
import re
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

import httpx

FIREBASE = "https://hacker-news.firebaseio.com/v0"
ALGOLIA = "https://hn.algolia.com/api/v1"


def get_json(client: httpx.Client, url: str, params: dict | None = None, tries: int = 3):
    for attempt in range(tries):
        try:
            r = client.get(url, params=params)
            r.raise_for_status()
            return r.json()
        except (httpx.HTTPError, ValueError):
            if attempt == tries - 1:
                raise
            time.sleep(1.5 * (attempt + 1))


def domain_of(url: str | None) -> str:
    if not url:
        return "news.ycombinator.com"
    host = urlparse(url).hostname or ""
    return host.removeprefix("www.")


def _story(raw: dict) -> dict | None:
    if not raw or raw.get("deleted") or raw.get("dead") or raw.get("type") not in ("story", "job", "poll"):
        return None
    return {
        "id": int(raw["id"]),
        "title": raw.get("title") or "(untitled)",
        "url": raw.get("url"),
        "domain": domain_of(raw.get("url")),
        "points": int(raw.get("score") or 0),
        "comments": int(raw.get("descendants") or 0),
        "by": raw.get("by") or "",
        "time": int(raw.get("time") or 0),
        "text": clean_html(raw.get("text") or "", 6000),
        "kids": list(raw.get("kids") or []),
    }


def stories(client: httpx.Client, ids: list[int]) -> list[dict]:
    """Items for these ids in the same order, skipping deleted or non-story items."""
    with ThreadPoolExecutor(16) as pool:
        raws = list(pool.map(lambda i: _safe(get_json, client, f"{FIREBASE}/item/{i}.json"), ids))
    return [s for s in (_story(r) for r in raws) if s]


def top_ids(client: httpx.Client, n: int) -> list[int]:
    return [int(i) for i in get_json(client, f"{FIREBASE}/topstories.json")[:n]]


def recent_high_scorers(client: httpx.Client, hours: float, min_points: int) -> list[int]:
    """Story ids from the last `hours` with at least `min_points`, highest first."""
    since = int(time.time() - hours * 3600)
    data = get_json(
        client,
        f"{ALGOLIA}/search_by_date",
        {
            "tags": "story",
            "numericFilters": f"created_at_i>{since},points>={min_points}",
            "hitsPerPage": 200,
        },
    )
    hits = sorted(data.get("hits", []), key=lambda h: h.get("points") or 0, reverse=True)
    return [int(h["objectID"]) for h in hits]


_TAG = re.compile(r"<[^>]+>")
_ANCHOR = re.compile(r'<a\s[^>]*href="([^"]+)"[^>]*>.*?</a>', re.S | re.I)


def clean_html(text: str, limit: int) -> str:
    """HN comment HTML to plain text, keeping link targets visible."""
    if not text:
        return ""
    text = _ANCHOR.sub(lambda m: html.unescape(m.group(1)), text)
    text = re.sub(r"<p>", "\n", text, flags=re.I)
    text = html.unescape(_TAG.sub("", text)).strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def comment_digest(client: httpx.Client, story: dict, max_chars: int = 14000) -> str:
    """The thread as HN ranks it: top-level comments in rank order, each with a few replies."""
    if not story["comments"]:
        return ""
    data = _safe(get_json, client, f"{ALGOLIA}/items/{story['id']}") or {}
    children = data.get("children") or []
    # Algolia's order is not HN's ranking; Firebase's `kids` list is.
    rank = {k: i for i, k in enumerate(story["kids"])}
    children.sort(key=lambda c: rank.get(c.get("id"), 10**9))
    parts: list[str] = []
    total = 0
    for c in children:
        if not c.get("text"):
            continue
        lines = [f"[{c.get('author') or '?'}] {clean_html(c['text'], 900)}"]
        replies = [r for r in (c.get("children") or []) if r.get("text")][:3]
        for r in replies:
            lines.append(f"    reply [{r.get('author') or '?'}] {clean_html(r['text'], 450)}")
        block = "\n".join(lines)
        if total + len(block) > max_chars:
            break
        parts.append(block)
        total += len(block)
    return "\n\n".join(parts)


def _safe(fn, *args):
    try:
        return fn(*args)
    except Exception:
        return None
