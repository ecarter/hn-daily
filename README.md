# hn-daily

A daily visual digest of the Hacker News front page: one card per story with a big image, a short summary,
what the thread thinks, and links commenters shared. Stories that fit the interests in the config are pinned
at the top; stories that scored well overnight but already left the front page get their own strip.

![The index page, with demo stories and generated images: one band per day, bento grid of story cards](docs/screenshot.jpg)

## How a run works

1. The top 50 stories from the HN Firebase API, plus high scorers from the last 30 hours (Algolia) that are no
   longer in the top 50. Stories covered in the last 7 days are listed at the bottom, not covered again.
2. For each story: the linked page's text and preview image, and the comment thread in HN's own ranking.
3. No preview image: a screenshot in headless Chrome, driven in real time over the DevTools protocol so
   WebGL pages draw (software GL). Text posts are shot as their first link, or as the HN thread itself.
   Bot walls and challenge pages are recognised by their text and dropped (the card becomes a text card).
   Every failed shot logs its reason; ones that timed out (common while other nightly jobs load the machine)
   are retried one at a time with twice the time, within a 6-minute budget.
   All images are re-encoded to JPEG with `sips`.
4. One Sonnet 5.5 request per story through the Batch API (half price), then one call that groups the day into
   themes and picks the pinned stories.
5. `site/<date>/` gets three layouts of the same day (`index.html` bento, `masonry.html`, `scan.html`, switchable in the header), plus `data.json`, `run.json` and `imginfo.json` (image sizes and the accent colour each card takes from its own image); `site/index.html` is the archive: one row per day with its themes, unread count and eight thumbnails that open the story.
6. Optionally, an upload to Cloudflare Pages (see Deploying).
7. Optionally, a notification with the link and the pinned headlines, through any command you set as `notify`.

`run.json` records coverage and cost. A run exits 1 and the notification says so when it covers fewer than
20 stories, summarizes under 85% of them, has images for under 70% of linked stories, gets no theme grouping
or no pinned picks, or fails to upload.

## Reading

Bento places each theme as its own section, a full-width header (title left, story count right) over a grid sized to fill whole rows (a 2x2 lead when there is room, then double-width tiles, photos and higher scores first), so no story is left stretched across a row alone. Masonry shows uncropped images with summaries, each card tagged with its theme. Scan is the dense skim: every story in one grid (no hero or overnight strip; those become its first two groups), about six columns, headlines only with the summary on hover, and a theme tag on the first card of each group.

The title in the top bar goes back to `/`, the archive of all days. Tap or click a card for the story panel. Keyboard: `J`/`K` or arrows move a cursor over the cards (up/down follow the grid), `Enter` opens the panel, `O` the article, `C` the HN thread, `[` `]` the previous or next day, `1` `2` `3` the layouts, `P` pauses the hero, `T` goes to the top, `N` moves to the next unread story. In the panel, arrows flip stories, `[` `]` jump themes, `N` goes to the next unread one, `Esc` closes. `?` shows all of them.

Stories you open (the panel, the article or the thread) are dimmed and marked Read, and the header and the archive count what is left. This is kept in the browser, so each device has its own. An open story's address ends in `#s-<id>`, and opening a day page at that address opens the story.

Every page ends in a footer: what the digest is, the run's facts (stories, overnight, summaries, themes, build
time, model, cost, and any problems the run reported), links to the other days and layouts, and a note that the
summaries are written by Claude and can be wrong.

## Safety

- Everything taken from HN, linked pages or the model is escaped before it reaches a page; links must be http(s).
- Story links come from strangers and the build usually runs inside a private network, so every fetch
  (`hn_daily/net.py`, an httpx request hook that also sees redirects) and every screenshot target must resolve only
  to public addresses. Loopback, private, link-local and carrier-grade NAT addresses are refused.
- Article text and comments go to Claude marked as untrusted data, and only structured output comes back.
- Screenshots run in headless Chrome with a throwaway profile; images are re-encoded with `sips` before serving.
- Secrets are never in the repo or the config: the API key is read from `~/.env` by name, the Cloudflare token from
  the file named by `pages_token_file`. On macOS keep that file outside iCloud Drive: cloud-only placeholders there
  can't be read by launchd jobs.

## Setup

Needs Python 3.12+, [uv](https://docs.astral.sh/uv/), Google Chrome in `/Applications` (for screenshots) and macOS (`sips` re-encodes
images; the schedule uses launchd).

```sh
uv sync
echo 'ANTHROPIC_API_KEY=sk-ant-...' >> ~/.env   # the name is `key_env` in the config
```

## Configuration

`config.toml` holds the defaults: model, how many stories, the port, sample interests, and deploy and notification
switched off. Put your own settings in `config.local.toml` next to it. That file is gitignored, and every key in it
replaces the same key in `config.toml` (lists such as `interests` are replaced whole). For example:

```toml
key_env = "MY_HN_DAILY_KEY"
interests = ["databases", "type systems", "retro computing"]
notify = ["~/bin/notify-phone"]       # called with the message text, then a JPEG path when there is one
urls = ["https://digest.example.com"] # the link in the notification; default http://localhost:<port>
```

Both files are read at the start of every run, so changes need no restart (except `port`, which `serve.py` reads
when it starts).

## Commands

```sh
.venv/bin/python -m hn_daily                 # build today (Batch API)
.venv/bin/python -m hn_daily --direct        # regular API calls: faster, twice the price
.venv/bin/python -m hn_daily --no-llm        # no Claude calls, free; for testing fetching and images
.venv/bin/python -m hn_daily --no-notify --no-deploy   # build without the notification or the upload
.venv/bin/python -m hn_daily --render-only   # re-render saved days after a style change, free
.venv/bin/python -m hn_daily --reshoot --date 2026-11-09   # redo a day's screenshots, free
.venv/bin/python -m hn_daily --deploy        # only upload site/
.venv/bin/python serve.py                    # http://localhost:3233
```

The API key is read from `~/.env` by the name in `key_env` (default `ANTHROPIC_API_KEY`), never from the
inherited environment. `--key-env NAME` overrides it for one run.

## Deploying (optional)

With `deploy = true`, each build uploads `site/` to a direct-upload Cloudflare Pages project through
`tools/deploy.sh`. Set `pages_project` to the project's name and `pages_token_file` to a file that sets
`CLOUDFLARE_API_TOKEN` (a token with Pages edit rights; the script sources it, so it can be a plain
`CLOUDFLARE_API_TOKEN=...` line). The script needs Node for `npx wrangler`; it loads nvm when present.

The script stages the tree, leaves out `_state/`, and refuses to upload anything but html, jpg and json
(`DRY_RUN=1 tools/deploy.sh` stops after staging). Its full output goes to `~/Library/Logs/hn-daily/deploy.log`
with a timestamp per phase; an upload that hangs for 5 minutes is killed with everything it started and tried
once more. An upload only counts when wrangler prints "Deployment complete!". A failed upload is reported in the
page footer and the notification, and the local server stays up as a fallback.

A Pages project is public by default. To keep the digest private, put every hostname, including the
`*.<project>.pages.dev` preview addresses, behind a Cloudflare Access application.

## Schedule

`launchd/` holds two LaunchAgent templates: `local.hn-daily` builds at 05:00, `local.hn-daily-serve` keeps the
pages up on the configured port. To install them from the checkout:

```sh
mkdir -p ~/Library/Logs/hn-daily
for f in launchd/*.plist.example; do
  name="$(basename "$f" .example)"
  sed -e "s|__REPO__|$PWD|g" -e "s|__HOME__|$HOME|g" "$f" > ~/Library/LaunchAgents/"$name"
  launchctl bootstrap gui/"$(id -u)" ~/Library/LaunchAgents/"$name"
done
```

Logs are in `~/Library/Logs/hn-daily/`: `build.log` for the run, `serve.log` for the server, `deploy.log` for the
upload's full output.

The build runs as a `Standard` process: as `Background`, its headless Chromes are throttled behind other nightly
jobs and most screenshots time out. The build exits 1 when its run has any problem, so a job monitor sees a failed
upload or a day with too few images. launchd forgets a job's last exit status on a reload or restart; to keep a
record, put a wrapper that logs each run's exit in front of the Python in `ProgramArguments`.

## License

MIT. See [LICENSE](LICENSE).
