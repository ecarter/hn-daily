"""Card images: the page's own preview image, else a headless Chrome screenshot.

Everything ends up as a JPEG re-encoded by `sips`, so no downloaded bytes are served as-is.
"""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import signal
import subprocess
import time
from pathlib import Path

import httpx
import websocket

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
MAX_IMAGE_BYTES = 10_000_000
MIN_WIDTH = 400


def _width(path: Path) -> int:
    try:
        out = subprocess.run(["sips", "-g", "pixelWidth", str(path)], capture_output=True, text=True, timeout=20).stdout
        return int(out.strip().split()[-1])
    except Exception:
        return 0


def _blank(path: Path) -> bool:
    """True for a near-uniform image: a WebGL app that drew nothing, a page that hadn't painted yet."""
    small = path.with_suffix(".probe.bmp")
    try:
        subprocess.run(["sips", "-z", "32", "32", "-s", "format", "bmp", str(path), "--out", str(small)],
                       capture_output=True, timeout=20, check=True)
        data = small.read_bytes()
        offset = int.from_bytes(data[10:14], "little")
        bpp = int.from_bytes(data[28:30], "little") // 8
        px = data[offset:]
        lum = [px[i] + px[i + 1] + px[i + 2] for i in range(0, len(px) - 2, bpp)]
        return not lum or max(lum) - min(lum) < 36
    except Exception:
        return False
    finally:
        small.unlink(missing_ok=True)


def _to_jpeg(src: Path, dest: Path, max_dim: int = 1400) -> bool:
    try:
        subprocess.run(
            ["sips", "-s", "format", "jpeg", "-s", "formatOptions", "80", "-Z", str(max_dim), str(src), "--out", str(dest)],
            capture_output=True,
            timeout=30,
            check=True,
        )
        return dest.exists() and dest.stat().st_size > 0
    except Exception:
        return False


def preview_image(client: httpx.Client, url: str, dest: Path, tmp: Path) -> bool:
    raw = tmp / f"{dest.stem}.download"
    try:
        with client.stream("GET", url) as r:
            ctype = r.headers.get("content-type", "").lower()
            if r.status_code >= 400 or not ctype.startswith("image/") or "svg" in ctype:
                return False
            size = 0
            with raw.open("wb") as f:
                for chunk in r.iter_bytes():
                    size += len(chunk)
                    if size > MAX_IMAGE_BYTES:
                        return False
                    f.write(chunk)
    except Exception:
        return False
    if _width(raw) < MIN_WIDTH or not _to_jpeg(raw, dest):
        return False
    if _blank(dest):
        dest.unlink(missing_ok=True)
        return False
    return True


# Bot walls and challenge pages render fine and are not blank, so they are caught by their text.
WALL = re.compile(
    r"verify you are (a )?human|performing security verification|just a moment\.\.\.|are you a robot"
    r"|suspect that you.?re a robot|you have been blocked|access denied|attention required"
    r"|enable javascript and cookies|quick check|captcha|unusual traffic|checking your browser"
    r"|request unsuccessful|pardon our interruption"
    # challenge providers that draw the wall inside an iframe (DataDome, Cloudflare, hCaptcha); plain
    # reCAPTCHA is left out on purpose, it sits quietly on many ordinary pages
    r"|captcha-delivery\.com|challenges\.cloudflare\.com|hcaptcha\.com",
    re.I,
)
TEXT_JS = ("(document.title + '\\n' + (document.body ? document.body.innerText : '')).slice(0, 1500) + '\\n' + "
           "[...document.querySelectorAll('iframe')].map(f => f.src).filter(s => !/recaptcha/.test(s)).join(' ')")


# Why the last screenshot of each image name failed, so the caller can retry timeouts but not bot walls.
FAILED: dict[str, str] = {}


def _why(dest: Path, reason: str) -> None:
    """One log line per failed screenshot, so a bad night says why instead of just counting fewer images."""
    FAILED[dest.stem] = reason
    print(f"{time.strftime('%H:%M:%S')} no screenshot {dest.stem}: {reason[:160]}", flush=True)


def screenshot(url: str, dest: Path, tmp: Path, *, width: int = 1280, height: int = 800, scale: float = 1,
               css: str = "", wait: float = 6, timeout: float = 60) -> bool:
    """Screenshot a page in real time over the DevTools protocol.

    Chrome's own `--screenshot` with `--virtual-time-budget` never runs animation frames, so WebGL pages came
    out black; here the page gets `wait` seconds of real time and software WebGL (SwiftShader). The page's text
    is read before the capture so bot walls and challenge pages are rejected instead of shown as the story.
    `css` is injected before the capture (used to hide HN's header and comment box on text posts).
    """
    if not url.startswith(("http://", "https://")):
        return False
    profile = tmp / f"chrome-{dest.stem}"
    shutil.rmtree(profile, ignore_errors=True)  # a retry must not read the last run's DevToolsActivePort
    profile.mkdir(parents=True)
    FAILED.pop(dest.stem, None)
    png = tmp / f"{dest.stem}.png"
    cmd = [
        CHROME, "--headless=new", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--hide-scrollbars",
        "--mute-audio", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
        f"--user-data-dir={profile}", f"--window-size={width},{height}", "--remote-debugging-port=0", "about:blank",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    deadline = time.time() + timeout
    ws = None
    try:
        port_file = profile / "DevToolsActivePort"
        while not port_file.exists() and time.time() < deadline:
            time.sleep(0.2)
        port = int(port_file.read_text().split()[0])
        page = next(t for t in httpx.get(f"http://127.0.0.1:{port}/json", timeout=10).json() if t["type"] == "page")
        ws = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=30, suppress_origin=True)
        seq = 0

        def call(method: str, **params) -> dict:
            nonlocal seq
            seq += 1
            ws.send(json.dumps({"id": seq, "method": method, "params": params}))
            while time.time() < deadline:
                msg = json.loads(ws.recv())
                if msg.get("id") == seq:
                    return msg.get("result", {})
            raise TimeoutError(method)

        def text() -> str:
            return call("Runtime.evaluate", expression=TEXT_JS, returnByValue=True).get("result", {}).get("value", "")

        call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=scale, mobile=False)
        call("Page.navigate", url=url)
        time.sleep(wait)
        if WALL.search(text()):
            time.sleep(wait)  # some challenges clear themselves after a few seconds
            if WALL.search(text()):
                _why(dest, "bot wall")
                return False
        if css:
            call("Runtime.evaluate", expression=f"document.head.append(Object.assign("
                 f"document.createElement('style'),{{textContent:{json.dumps(css)}}}))")
            time.sleep(0.3)
        shot = call("Page.captureScreenshot", format="png")
        png.write_bytes(base64.b64decode(shot["data"]))
    except Exception as e:
        _why(dest, f"{type(e).__name__} after {time.time() - deadline + timeout:.0f} s: {e}")
        return False
    finally:
        if ws:
            ws.close()
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()
    if not _to_jpeg(png, dest):
        _why(dest, "jpeg conversion failed")
        return False
    if _blank(dest):
        _why(dest, "blank frame")
        dest.unlink(missing_ok=True)
        return False
    return True


def probe(path: Path) -> dict:
    """Size and an accent colour taken from the image itself, for layout and per-card glow.

    The accent is the most vivid of 64 sampled colours, moved to a fixed lightness so it reads on a
    dark page; a grey image gives a grey accent.
    """
    import colorsys

    info = {"w": 16, "h": 10, "accent": "#8b8f97"}
    try:
        out = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)],
                             capture_output=True, text=True, timeout=20).stdout.split()
        info["w"], info["h"] = int(out[out.index("pixelWidth:") + 1]), int(out[out.index("pixelHeight:") + 1])
    except Exception:
        pass
    small = path.with_suffix(".accent.bmp")
    try:
        subprocess.run(["sips", "-z", "8", "8", "-s", "format", "bmp", str(path), "--out", str(small)],
                       capture_output=True, timeout=20, check=True)
        data = small.read_bytes()
        offset = int.from_bytes(data[10:14], "little")
        bpp = int.from_bytes(data[28:30], "little") // 8
        px = data[offset:]
        best, score = None, -1.0
        for i in range(0, len(px) - 2, bpp):
            b, g, r = px[i] / 255, px[i + 1] / 255, px[i + 2] / 255
            h, l, s = colorsys.rgb_to_hls(r, g, b)
            sc = s * (1 - abs(l - 0.5) * 1.7)
            if sc > score:
                best, score = (h, s), sc
        if best:
            h, s = best
            s = 0.08 if score < 0.12 else min(max(s, 0.38), 0.72)
            r, g, b = colorsys.hls_to_rgb(h, 0.66, s)
            info["accent"] = "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))
    except Exception:
        pass
    finally:
        small.unlink(missing_ok=True)
    return info
