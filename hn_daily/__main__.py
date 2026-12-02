"""Build one day's digest: python -m hn_daily [--direct] [--no-llm] [--no-notify] [--date YYYY-MM-DD]."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from . import article, config, hn, media, net, render

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
STATE = SITE / "_state" / "shown.json"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"


def log(msg: str) -> None:
    print(f"{dt.datetime.now():%H:%M:%S} {msg}", flush=True)


def env_key(name: str) -> str | None:
    """Read one variable from ~/.env by name. The value is never printed."""
    try:
        for line in (Path.home() / ".env").read_text().splitlines():
            m = re.match(rf"^\s*(?:export\s+)?{re.escape(name)}=(.*)$", line)
            if m:
                return m.group(1).strip().strip("'\"") or None
    except OSError:
        pass
    return None


def notify(command: list[str], text: str, photo: Path | None = None) -> None:
    """Run the configured notify command with the message text and, if there is one, a photo path."""
    exe = os.path.expanduser(command[0])
    if not (shutil.which(exe) or Path(exe).exists()):
        log(f"notify command {command[0]} missing; no notification")
        return
    args = [exe, *command[1:], text] + ([str(photo)] if photo and photo.exists() else [])
    subprocess.run(args, timeout=60)


# A text post with no link is shown as its HN thread: header bar and comment box hidden, zoomed to stay legible.
HN_CSS = "#hnmain>tbody>tr:first-child,#pagespace,form{display:none!important}body{margin:0!important}"
LINK = re.compile(r"https?://[^\s<>\"')\]]+")


def shot_target(s: dict) -> tuple[str, dict]:
    """What to screenshot for a story without a preview image: the article, a text post's first link, or the thread."""
    if s["url"]:
        return s["url"], {}
    m = LINK.search(s.get("text") or "")
    if m:
        return m.group(0).rstrip(".,;:"), {}
    return f"https://news.ycombinator.com/item?id={s['id']}", {"width": 760, "height": 475, "scale": 2,
                                                                "css": HN_CSS, "wait": 2}


def shoot_all(stories: list[dict], img_dir: Path, tmp: Path, retry_budget: float = 360) -> None:
    """Screenshot each story (3 Chrome instances at a time); a failure clears any earlier image.

    Software-rendered Chrome is slow, and when other nightly jobs load the machine many pages time out (6 of 23
    on 2026-11-10 at 05:00, against 21 of 23 at noon). Those are tried again one at a time with twice the time,
    within `retry_budget` seconds overall. Bot walls and blank frames are not retried: they would fail again.
    """
    def shoot(s: dict, slow: bool = False) -> None:
        dest = img_dir / f"{s['id']}.jpg"
        url, opts = shot_target(s)
        if slow:
            opts = {**opts, "timeout": 120}
        if net.public_url(url) and media.screenshot(url, dest, tmp, **opts):
            s["image"], s["image_source"] = f"img/{dest.name}", "screenshot"
        else:
            dest.unlink(missing_ok=True)
            s["image"], s["image_source"] = None, None

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(shoot, stories))

    again = [s for s in stories if not s["image"] and str(s["id"]) in media.FAILED
             and media.FAILED[str(s["id"])] not in ("bot wall", "blank frame")]
    if not again:
        return
    stop = time.time() + retry_budget
    for s in again:
        if time.time() > stop:
            log(f"screenshot retries stopped at the {retry_budget:.0f} s budget")
            break
        shoot(s, slow=True)
    log(f"screenshot retries: {sum(1 for s in again if s['image'])}/{len(again)} recovered")


def reshoot(day: str) -> int:
    """Redo every screenshot of a saved day (and try stories with no image), then re-render. No API calls."""
    out = SITE / day
    data = json.loads((out / "data.json").read_text())
    todo = [s for s in data["stories"] if s.get("image_source") != "preview"]
    tmp = Path(tempfile.mkdtemp(prefix="hn-daily-"))
    shoot_all(todo, out / "img", tmp)
    shutil.rmtree(tmp, ignore_errors=True)
    got = sum(1 for s in todo if s["image"])
    log(f"reshoot {day}: {got}/{len(todo)} screenshots")
    (out / "data.json").write_text(json.dumps(data))
    cache = out / "imginfo.json"
    cache.unlink(missing_ok=True)  # images changed under the same names
    write_pages(dt.date.fromisoformat(day), data)
    write_archive(day_dirs())
    return 0


DEPLOY_LOG = Path.home() / "Library" / "Logs" / "hn-daily" / "deploy.log"


def deploy(attempts: int = 2, timeout: int = 300) -> bool:
    """Upload site/ to Cloudflare Pages through tools/deploy.sh (staged, checked). True on success.

    The script reads the Pages project and token file from the config, using this same Python.

    The script's full output goes to DEPLOY_LOG, so a hang still leaves a record of the phase it stopped in.
    A normal upload takes under 30 s; on a timeout the whole process group (bash, npx, wrangler) is killed
    and the upload is tried once more.
    """
    DEPLOY_LOG.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, attempts + 1):
        with DEPLOY_LOG.open("a") as out:
            out.write(f"\n=== {dt.datetime.now():%Y-%m-%d %H:%M:%S} attempt {attempt}/{attempts}\n")
            out.flush()
            start = out.tell()
            proc = subprocess.Popen([str(ROOT / "tools" / "deploy.sh")], stdout=out, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, start_new_session=True,
                                    env={**os.environ, "HN_DAILY_PYTHON": sys.executable})
            try:
                code = proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
                out.write(f"=== killed after {timeout} s\n")
                code = None
        with DEPLOY_LOG.open(errors="replace") as f:
            f.seek(start)
            this_run = f.read()
        tail = " | ".join([l for l in this_run.splitlines() if l.strip()][-4:])
        # Exit 0 alone is not proof: on 2026-11-11 the script exited 0 without uploading (unreadable token).
        if code == 0 and "Deployment complete!" not in this_run:
            code = -1
        if code == 0:
            log(f"deploy ok (attempt {attempt}): {tail}")
            return True
        log(f"deploy {'timed out' if code is None else 'FAILED (exit 0 but no upload)' if code == -1 else f'FAILED ({code})'} (attempt {attempt}): {tail}")
    return False


def day_dirs() -> list[str]:
    return sorted(p.name for p in SITE.glob("????-??-??") if (p / "index.html").exists())


def write_pages(day: dt.date, data: dict) -> list[str]:
    """Render one day from its data.json contents."""
    days = sorted(set(day_dirs()) | {day.isoformat()})
    out = SITE / day.isoformat()
    data["summaries"] = {int(k): v for k, v in data["summaries"].items()}
    cache = out / "imginfo.json"
    infos = json.loads(cache.read_text()) if cache.exists() else {}
    for s in data["stories"]:
        if s.get("image") and s["image"] not in infos and (out / s["image"]).exists():
            infos[s["image"]] = media.probe(out / s["image"])
    cache.write_text(json.dumps(infos))
    try:
        run = json.loads((out / "run.json").read_text())
    except (OSError, ValueError):
        run = {}
    for variant, name in render.VARIANTS.items():
        page = render.page(day, data["stories"], data["summaries"], data["layout"], data["missed_ids"],
                           data["earlier"], days, data["stats"], infos, variant, run)
        (out / name).write_text(page)
    return days


def archive_entry(day: str) -> dict | None:
    """One row of the archive page: counts, themes, every story id (for unread counts) and up to 8 thumbnails."""
    out = SITE / day
    try:
        data = json.loads((out / "data.json").read_text())
    except (OSError, ValueError):
        return None
    cache = out / "imginfo.json"
    infos = json.loads(cache.read_text()) if cache.exists() else {}
    stories = data["stories"]
    pinned = {p["id"] for p in data["layout"].get("pinned", [])}
    # Pinned stories first, then real preview images over screenshots, then by points.
    ranked = sorted((s for s in stories if s.get("image")),
                    key=lambda s: (s["id"] not in pinned, s.get("image_source") != "preview", -s["points"]))
    return {
        "day": day,
        "stories": len(stories),
        "themes": [t["name"] for t in data["layout"].get("themes", [])],
        "ids": [s["id"] for s in stories],
        "thumbs": [{"id": s["id"], "image": s["image"], "title": s["title"],
                    "accent": infos.get(s["image"], {}).get("accent", render.NEUTRAL)} for s in ranked[:8]],
    }


def write_archive(days: list[str]) -> None:
    entries = [e for d in reversed(days) if (e := archive_entry(d))]
    (SITE / "index.html").write_text(render.archive(entries))


def rerender_all() -> int:
    """Re-render every day that has a data.json, e.g. after a style change. Costs nothing."""
    for d in day_dirs():
        f = SITE / d / "data.json"
        if f.exists():
            write_pages(dt.date.fromisoformat(d), json.loads(f.read_text()))
            log(f"re-rendered {d}")
    write_archive(day_dirs())
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="hn_daily")
    ap.add_argument("--render-only", action="store_true", help="re-render saved days, no fetching or API calls")
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--direct", action="store_true", help="regular API calls instead of the Batch API")
    ap.add_argument("--no-llm", action="store_true", help="skip summaries and grouping")
    ap.add_argument("--no-notify", action="store_true")
    ap.add_argument("--key-env", help="~/.env variable holding the API key (overrides config)")
    ap.add_argument("--top", type=int, help="front-page stories to cover (overrides config)")
    ap.add_argument("--reshoot", action="store_true", help="redo the --date day's screenshots and re-render, free")
    ap.add_argument("--deploy", action="store_true", help="only upload site/ to Cloudflare Pages")
    ap.add_argument("--no-deploy", action="store_true", help="build without uploading")
    args = ap.parse_args()
    if args.deploy:
        return 0 if deploy() else 1
    if args.reshoot:
        return reshoot(args.date)
    if args.render_only:
        return rerender_all()

    started = time.time()
    cfg = config.load()
    day = dt.date.fromisoformat(args.date)
    key = day.isoformat()
    out = SITE / key
    img_dir = out / "img"
    img_dir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="hn-daily-"))

    shown: dict[str, str] = json.loads(STATE.read_text()) if STATE.exists() else {}
    cutoff = (day - dt.timedelta(days=cfg["repeat_days"])).isoformat()
    shown = {k: v for k, v in shown.items() if v >= cutoff}
    prior = {int(k) for k, v in shown.items() if v < key}  # a re-run of today covers today's stories again

    with httpx.Client(timeout=20, follow_redirects=True, headers={"User-Agent": UA},
                      event_hooks={"request": [net.guard]}) as client:
        top = hn.top_ids(client, args.top or cfg["top_n"])
        fresh_ids = [i for i in top if i not in prior]
        earlier_ids = [i for i in top if i in prior]
        recent = hn.recent_high_scorers(client, cfg["missed_window_hours"], cfg["missed_min_points"])
        missed_ids = [i for i in recent if i not in top and i not in prior][: cfg["missed_max"]]
        stories = hn.stories(client, fresh_ids + missed_ids)
        earlier = hn.stories(client, earlier_ids)
        missed_ids = [s["id"] for s in stories if s["id"] in set(missed_ids)]
        log(f"{len(stories)} stories ({len(missed_ids)} missed), {len(earlier)} already covered")

        def enrich(s: dict) -> None:
            s["thread"] = hn.comment_digest(client, s)
            s["image"] = None
            s["image_source"] = None
            if not s["url"]:
                s["article_kind"] = "text post"
                return
            page = article.fetch(client, s["url"])
            s["article_text"] = page["text"]
            s["article_kind"] = page["kind"]
            s["description"] = page["description"]
            dest = img_dir / f"{s['id']}.jpg"
            if page["image"] and media.preview_image(client, page["image"], dest, tmp):
                s["image"], s["image_source"] = f"img/{dest.name}", "preview"

        with ThreadPoolExecutor(10) as pool:
            list(pool.map(enrich, stories))

    need_shot = [s for s in stories if not s["image"]]
    shoot_all(need_shot, img_dir, tmp)
    n_preview = sum(s["image_source"] == "preview" for s in stories)
    n_shot = sum(s["image_source"] == "screenshot" for s in stories)
    log(f"images: {n_preview} previews, {n_shot} screenshots, {len(stories) - n_preview - n_shot} none")

    summaries: dict[int, dict] = {}
    layout: dict = {"themes": [], "pinned": []}
    usage = None
    problems: list[str] = []
    if not args.no_llm:
        import anthropic

        from . import summarize as sz

        key_name = args.key_env or cfg["key_env"]
        api_key = env_key(key_name)
        if not api_key:
            problems.append(f"no {key_name} in ~/.env, page has no summaries")
            log(problems[-1])
        else:
            claude = anthropic.Anthropic(api_key=api_key, max_retries=3)
            usage = sz.Usage(cfg["model"])
            try:
                summaries = sz.summarize(claude, stories, cfg["model"], cfg["effort"], usage, not args.direct, log)
                layout = sz.group(claude, stories, summaries, cfg["interests"], cfg["model"], usage, log)
            except anthropic.APIError as exc:
                problems.append(f"Claude API: {type(exc).__name__}")
                log(f"{problems[-1]}: {exc}")
            log(f"summaries {len(summaries)}/{len(stories)}, {len(layout['themes'])} themes, "
                f"{len(layout['pinned'])} pinned, ${usage.dollars():.2f}")

    # Gates: each of these can fail, and a failure reaches the notification instead of a quiet half-page.
    with_url = len(stories) or 1  # text posts get a screenshot too (their first link, or the thread)
    if len(stories) < 20:
        problems.append(f"only {len(stories)} stories")
    if not args.no_llm and len(summaries) < 0.85 * len(stories):
        problems.append(f"summaries {len(summaries)}/{len(stories)}")
    if (n_preview + n_shot) < 0.7 * with_url:
        problems.append(f"images {n_preview + n_shot}/{with_url}")
    if not args.no_llm and not layout["themes"]:
        problems.append("no theme grouping")
    if not args.no_llm and not layout["pinned"]:
        problems.append("no For you picks, page has no hero")

    stats = f"{len(stories)} new stories · {len(missed_ids)} you might have missed · built {dt.datetime.now():%H:%M}"
    slim = [{k: v for k, v in s.items() if k not in ("thread", "article_text", "kids")} for s in stories]
    data = {"stories": slim, "summaries": summaries, "layout": layout, "missed_ids": missed_ids,
            "earlier": earlier, "stats": stats}
    (out / "data.json").write_text(json.dumps(data))
    # run.json first: the page footer shows the run's counts, model, cost and problems.
    report = {
        "date": key,
        "stories": len(stories),
        "missed": len(missed_ids),
        "earlier": len(earlier),
        "summarized": len(summaries),
        "images": {"preview": n_preview, "screenshot": n_shot, "none": len(stories) - n_preview - n_shot},
        "themes": [t["name"] for t in layout["themes"]],
        "pinned": layout["pinned"],
        "model": None if args.no_llm else cfg["model"],
        "usage": usage.as_dict() if usage else None,
        "problems": problems,
        "seconds": round(time.time() - started),
    }
    (out / "run.json").write_text(json.dumps(report, indent=2))
    days = write_pages(day, data)
    # The previous day's page was rendered before today existed; give it its "next" link.
    earlier_days = [d for d in days if d < key]
    if earlier_days and (SITE / earlier_days[-1] / "data.json").exists():
        prev = earlier_days[-1]
        write_pages(dt.date.fromisoformat(prev), json.loads((SITE / prev / "data.json").read_text()))
    write_archive(days)

    for s in stories:
        shown[str(s["id"])] = key
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(shown))
    shutil.rmtree(tmp, ignore_errors=True)
    log(f"wrote {out / 'index.html'} in {report['seconds']} s; problems: {problems or 'none'}")

    if cfg.get("deploy") and not args.no_deploy:
        if not deploy():
            problems.append("deploy to Cloudflare failed, the page is only local")
            report["problems"] = problems
            (out / "run.json").write_text(json.dumps(report, indent=2))
            write_pages(day, data)  # so the local page's footer shows the failed upload

    if cfg.get("notify") and not args.no_notify:
        base = cfg["urls"][0] if cfg.get("urls") else f"http://localhost:{cfg['port']}"
        url = f"{base.rstrip('/')}/{key}/"
        by_id = {s["id"]: s for s in stories}
        picks = [by_id[p["id"]] for p in layout["pinned"] if p["id"] in by_id][:3]
        lines = [f"HN Daily, {day:%a %b} {day.day}: {len(stories)} stories"]
        if problems:
            lines.append("Problems: " + "; ".join(problems))
        lines += [f"• {s['title']}" for s in picks]
        if usage:
            lines.append(f"${usage.dollars():.2f}")
        lines.append(url)
        photo = next((out / s["image"] for s in picks if s.get("image")), None)
        notify(cfg["notify"], "\n".join(lines), photo)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
