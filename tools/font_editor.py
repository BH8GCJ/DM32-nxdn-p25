#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 The RadioFoundry Authors
"""A tiny local glyph editor for the DM-32UV Chinese font.

Type channel names or UI text, see which characters are missing from the 16x16 bitmap,
add them, and rebuild the firmware. The server listens on 127.0.0.1 only.

    ./font-editor.sh [--port 8765]
    ./font-editor.py [--port 8765]

The quick build reuses build/current after one normal `tools/build_current.py` run.
"完整重建" runs the normal build, which resets the tree and folds tools/font_editor_chars.txt
through tools/build_current.py's apply_font_editor_extras().

The compile-options panel maps to tools/build_current.py --without/--with, and the server
remembers the options in build/current/.font_editor_build.json so an unchanged set can reuse
the prepared tree for a quick incremental build.
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys
import shutil
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
TREE = ROOT / "build/current"
TABLE = TREE / "core/ui/cjk_font_data.c"
NAMES = TREE / "tools/cjk_names_zh.txt"
EXTRAS = ROOT / "tools/font_editor_chars.txt"
HTML = ROOT / "tools/font_editor.html"
ARTIFACT = TREE / "build/dm32/rfoundry_dm32.bin"
MARKER = TREE / ".font_editor_build.json"
FONT = Path(os.environ.get("FONT_EDITOR_FONT", "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc"))
JOBS = str(min(os.cpu_count() or 4, 8))

# Keep this in step with tools/build_current.py's --without/--with choices.
MODULES = [
    ("p25", "P25"), ("nxdn", "NXDN"), ("ysf", "YSF"), ("m17", "M17"),
    ("dstar", "D-STAR"), ("aprs", "APRS"), ("mdc1200", "MDC-1200"),
    ("rssi-graph", "RSSI 曲线"),
    ("monitor-scan", "Monitor Scan"), ("cw", "CW"), ("pocsag-tx", "POCSAG TX"),
]
EXPERIMENTAL = [
    ("satellite", "卫星跟踪"),
]
GEN = [sys.executable, "tools/cjkfont.py",
       "--font", str(FONT), "--font-index", "2",
       "--font-name", "Noto Sans CJK SC 2.004 (NotoSansCJK-Regular.ttc, index 2)",
       "--copyright", "2014-2021 Adobe (http://www.adobe.com/), with Reserved Font Name 'Source'.",
       "--license", "LICENSES/OFL-1.1.txt", "--spdx", "OFL-1.1",
       "--po", "core/ui/lang/zh.po", "--chars-file", "tools/cjk_names_zh.txt",
       "--out-c", "core/ui/cjk_font_data.c"]
LOCK = threading.Lock()


def cps():
    if not TABLE.exists():
        return []
    text = TABLE.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"const\s+uint16_t\s+cjk_font_cp\[\]\s*=\s*\{(.*?)\};", text, re.S)
    if not match:
        return []
    return [int(value, 0) for value in re.findall(r"0x[0-9A-Fa-f]+", match.group(1))]


def state():
    points = cps()
    extras = ""
    if EXTRAS.exists():
        extras = "".join(ch for ch in EXTRAS.read_text(encoding="utf-8") if ord(ch) >= 0x80)
    return {
        "prepared": TABLE.exists(),
        "count": len(points),
        "artifact": str(ARTIFACT),
        "artifact_rel": str(ARTIFACT.relative_to(ROOT)) if ARTIFACT.exists() else "",
        "artifact_name": ARTIFACT.name,
        "artifact_size": ARTIFACT.stat().st_size if ARTIFACT.exists() else 0,
        "artifact_mtime": ARTIFACT.stat().st_mtime if ARTIFACT.exists() else 0,
        "extras": "".join(dict.fromkeys(extras)),
        "font": str(FONT),
        "font_ok": FONT.exists(),
        "tree": str(TREE),
        "options": read_marker(),
        "options_default": default_options(),
    }


def analyze(text):
    points = set(cps())
    chars = list(dict.fromkeys(ch for ch in text if ord(ch) >= 0x80))
    return [{"char": ch, "cp": "U+%04X" % ord(ch), "missing": ord(ch) not in points} for ch in chars]


def append_extra(chars):
    old = ""
    if EXTRAS.exists():
        old = EXTRAS.read_text(encoding="utf-8")
    missing = [ch for ch in dict.fromkeys(chars) if ch not in old]
    if missing:
        with open(EXTRAS, "a", encoding="utf-8") as f:
            if not old:
                f.write("# Characters added with tools/font_editor.py; folded into the build by tools/build_current.py.\n")
            f.write("".join(missing) + "\n")


def prepare_tree(chars):
    """Write the characters into the prepared tree and regenerate cjk_font_data.c."""
    if not TABLE.exists():
        raise RuntimeError("build/current is not prepared; run 完整重建 once")
    append_extra(chars)
    existing = "".join(chr(cp) for cp in cps() if cp >= 0x80)
    old = NAMES.read_text(encoding="utf-8", errors="replace") if NAMES.exists() else ""
    base = old.split("# Current glyph table")[0].rstrip()
    NAMES.write_text(
        base + "\n\n# Current glyph table\n" + existing
        + "\n# Font editor additions\n" + "".join(chars) + "\n",
        encoding="utf-8",
    )
    subprocess.run(GEN, cwd=TREE, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def default_options():
    return {
        "modules": {key: True for key, _ in MODULES},
        "experimental": {key: False for key, _ in EXPERIMENTAL},
    }


def read_marker():
    if not MARKER.exists():
        return None
    try:
        value = json.loads(MARKER.read_text(encoding="utf-8"))
        return normalize(value)
    except (OSError, ValueError):
        return None


def normalize(raw):
    raw = raw or {}
    raw_modules = raw.get("modules") or {}
    raw_exp = raw.get("experimental") or {}
    options = {
        "modules": {key: bool(raw_modules.get(key, raw_exp.get(key, True))) for key, _ in MODULES},
        "experimental": {key: bool(raw_exp.get(key, False)) for key, _ in EXPERIMENTAL},
    }
    modules = options["modules"]
    experimental = options["experimental"]
    if experimental["satellite"]:
        modules["m17"] = False
        modules["dstar"] = False
    if not modules["aprs"]:
        modules["mdc1200"] = False
    if not modules["p25"]:
        modules["dstar"] = False
    if not any(modules[key] for key in ("p25", "nxdn", "ysf")):
        modules["m17"] = False
        modules["pocsag-tx"] = False
    return options


def option_description():
    current = read_marker()
    return {
        "modules": [{"key": key, "label": label} for key, label in MODULES],
        "experimental": [{"key": key, "label": label} for key, label in EXPERIMENTAL],
        "current": current,
        "default": default_options(),
    }


def build_args(options, full):
    command = [sys.executable, str(ROOT / "tools/build_current.py"), "--jobs", JOBS]
    for key, enabled in options["modules"].items():
        if not enabled:
            command += ["--without", key]
    for key, enabled in options["experimental"].items():
        if enabled:
            command += ["--with", key]
    if not full:
        command.append("--no-prepare")
    return command


def run_build(options, full):
    command = build_args(options, full)
    proc = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, timeout=1800)
    lines = proc.stdout.splitlines()
    return proc.returncode, "\n".join(lines[-160:])


def compile_firmware(text, raw_options, reset):
    options = normalize(raw_options)
    chars = [ch for ch in dict.fromkeys(text) if ord(ch) >= 0x80]
    full = bool(reset) or read_marker() != options
    if full:
        if TREE.exists():
            shutil.rmtree(TREE)
        if chars:
            append_extra(chars)
    elif chars:
        prepare_tree(chars)
    code, log = run_build(options, full)
    if code == 0 and TREE.exists():
        MARKER.write_text(json.dumps(options, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return code, log, full


def glyph_png(ch):
    size = 16
    scale = 10
    font = ImageFont.truetype(str(FONT), size, index=2)
    mask = font.getmask(ch, mode="L")
    image = Image.new("RGBA", (size, size), (14, 17, 22, 255))
    ink = Image.new("L", mask.size, 0)
    ink.putdata(list(mask))
    image.paste((255, 255, 255, 255), (0, max(0, (mask.size[1] - size) // 2)), ink)
    image = image.resize((size * scale, size * scale), Image.Resampling.NEAREST)
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send_json(self, status, value):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            body = HTML.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path == "/api/state":
            self.send_json(200, state())
            return
        if parsed.path == "/api/options":
            self.send_json(200, option_description())
            return
        if parsed.path == "/api/download":
            if not ARTIFACT.exists():
                self.send_error(404)
                return
            body = ARTIFACT.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", 'attachment; filename="%s"' % ARTIFACT.name)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path == "/api/glyph":
            ch = (parse_qs(parsed.query).get("ch") or [""])[0]
            if len(ch) != 1 or ord(ch) < 0x80 or not FONT.exists():
                self.send_error(400)
                return
            try:
                body = glyph_png(ch)
            except Exception as exc:  # noqa: BLE001 - show the browser what failed
                self.send_error(500, str(exc))
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_error(404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self.send_json(400, {"error": "bad JSON"})
            return
        text = str(data.get("text") or "")
        if self.path == "/api/analyze":
            self.send_json(200, {"chars": analyze(text)})
            return
        if self.path not in ("/api/compile", "/api/build", "/api/fullbuild"):
            self.send_error(404)
            return
        if not LOCK.acquire(blocking=False):
            self.send_json(409, {"error": "another build is running"})
            return
        try:
            if self.path == "/api/compile":
                options = data.get("options") or default_options()
                reset = bool(data.get("reset"))
            else:
                options = data.get("options") or default_options()
                reset = self.path == "/api/fullbuild"
            code, log, full = compile_firmware(text, options, reset)
            result = state()
            result.update({"ok": code == 0, "log": log, "full": full})
            self.send_json(200, result)
        except subprocess.CalledProcessError as exc:
            output = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
            self.send_json(500, {"error": str(exc), "log": output[-160:]})
        except Exception as exc:  # noqa: BLE001 - the local page shows it
            self.send_json(500, {"error": str(exc)})
        finally:
            LOCK.release()


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    if not HTML.exists():
        raise SystemExit("missing %s" % HTML)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print("font editor: http://127.0.0.1:%d/" % args.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
