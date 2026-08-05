#!/usr/bin/env python3
"""Render Mermaid diagram(s) to PNG (default) or SVG.

Used by the code-explainer skill to pre-render Mermaid blocks into images for the
DOCX output path (the document-skills:docx skill has no native Mermaid pipeline).

Resolution cascade — first method that works wins:
  1. Local `mmdc` (npx -y @mermaid-js/mermaid-cli) if Node is available.
  2. POST the source to https://kroki.io/mermaid/<fmt> (free, no auth).
  3. Write a placeholder PNG + a .txt note so the doc still builds.

Two modes:
  Single-file  — render one .mmd file (or stdin) to one output.
  Batch        --input-dir DIR --output-dir DIR2  renders every *.mmd in DIR to DIR2.

Exit codes:
  0   success on all inputs
  1   bad arguments / IO error before any render attempted
  2   all renderers failed for ≥1 file; placeholder written (partial success)
  3   all renderers failed AND placeholder could not be written

Usage:
  python3 render_mermaid.py diag.mmd -o diag.png
  cat diag.mmd | python3 render_mermaid.py - -o diag.svg --format svg
  python3 render_mermaid.py diag.mmd -o diag.png --theme dark --bg "#1f2328"
  python3 render_mermaid.py --input-dir mmd/ --output-dir png/ --scale 2
"""

from __future__ import annotations

import argparse
import base64
import dataclasses
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

KROKI_URL = "https://kroki.io/mermaid/{fmt}"
VALID_THEMES = ("default", "dark", "forest", "neutral")


@dataclasses.dataclass
class RenderOpts:
    """Per-render options shared by single-file and batch modes."""
    fmt: str = "png"            # png | svg
    theme: str = "default"      # default | dark | forest | neutral
    bg: str = "white"           # white | transparent | #rrggbb
    width: int | None = None    # px (mmdc only)
    scale: float = 1.0          # device scale (mmdc only; kroki ignores)
    css: Path | None = None     # optional CSS file (mmdc only)
    config: Path | None = None  # optional mermaid JSON config (mmdc only)


def read_source(src: Path) -> str:
    if str(src) == "-":
        return sys.stdin.read()
    if not src.exists():
        sys.stderr.write(f"error: input file not found: {src}\n")
        sys.exit(1)
    return src.read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# Backend 1: local mmdc
# --------------------------------------------------------------------------- #
def try_mmdc(source: str, out: Path, opts: RenderOpts) -> bool:
    """Try rendering with the local mermaid CLI (mmdc) via npx."""
    if shutil.which("npx") is None:
        return False
    with tempfile.NamedTemporaryFile("w", suffix=".mmd", delete=False, encoding="utf-8") as f:
        f.write(source)
        mmd_path = f.name
    # mmdc takes a JSON config file with theme + look; build one if not supplied.
    config_path = str(opts.config) if opts.config else None
    if config_path is None:
        cfg = {
            "theme": opts.theme,
            "themeVariables": _theme_vars(opts.bg),
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as cf:
            import json
            json.dump(cfg, cf)
            config_path = cf.name
    try:
        cmd = [
            "npx", "-y", "@mermaid-js/mermaid-cli",
            "-i", mmd_path,
            "-o", str(out),
            "-c", config_path,
            "-b", "transparent" if opts.bg == "transparent" else opts.bg,
        ]
        if opts.width:
            cmd += ["-w", str(opts.width)]
        if opts.scale and opts.scale != 1.0:
            cmd += ["--scale", str(opts.scale)]
        if opts.css:
            cmd += ["-C", str(opts.css)]
        # mmdc uses puppeteer; give it room. Fail loudly so we fall through.
        subprocess.run(cmd, check=True, capture_output=True, timeout=180)
        return out.exists() and out.stat().st_size > 0
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
        return False
    finally:
        Path(mmd_path).unlink(missing_ok=True)
        if opts.config is None:
            Path(config_path).unlink(missing_ok=True)


def _theme_vars(bg: str) -> dict:
    """Best-effort background color carried into the mermaid theme."""
    bg = bg.strip()
    if bg in ("transparent",):
        return {}  # transparent is set via mmdc -b flag, not themeVariables
    if bg.startswith("#") and len(bg) in (4, 7):
        return {"mainBkg": bg}
    return {}


# --------------------------------------------------------------------------- #
# Backend 2: kroki.io
# --------------------------------------------------------------------------- #
def try_kroki(source: str, out: Path, opts: RenderOpts) -> bool:
    """POST the source to kroki.io and save the response.
    Kroki accepts query params for theme/scale/bg where supported."""
    url = KROKI_URL.format(fmt=opts.fmt)
    params = []
    if opts.theme in VALID_THEMES:
        params.append(f"theme={opts.theme}")
    if opts.bg and opts.bg != "white":
        params.append(f"backgroundColor={urllib.parse.quote(opts.bg)}")
    if params:
        url += "?" + "&".join(params)
    try:
        req = urllib.request.Request(
            url,
            data=source.encode("utf-8"),
            headers={"Content-Type": "text/plain"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            body = resp.read()
        if not body:
            return False
        out.write_bytes(body)
        return True
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError):
        return False


# --------------------------------------------------------------------------- #
# Backend 3: placeholder
# --------------------------------------------------------------------------- #
def write_placeholder(out: Path, source: str) -> bool:
    """Last resort: a tiny valid PNG + a .txt note."""
    # 1x1 transparent PNG (valid header so docx skill accepts it).
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+M8AAAMBAQDJ/pLvAAAAAElFTkSuQmCC"
    )
    try:
        out.write_bytes(png)
        out.with_suffix(out.suffix + ".txt").write_text(
            f"[diagram could not render]\n\nMermaid source:\n\n{source}\n",
            encoding="utf-8",
        )
        return True
    except OSError:
        return False


# --------------------------------------------------------------------------- #
# Render one input with the full cascade
# --------------------------------------------------------------------------- #
def render_one(src: Path, out: Path, opts: RenderOpts) -> int:
    """Return 0 on clean success, 2 on placeholder fallback, 3 on hard failure."""
    source = read_source(src)
    if not source.strip():
        sys.stderr.write(f"error: empty mermaid source: {src}\n")
        return 3

    out.parent.mkdir(parents=True, exist_ok=True)

    if try_mmdc(source, out, opts):
        sys.stderr.write(f"rendered via mmdc  -> {out}\n")
        return 0
    if try_kroki(source, out, opts):
        sys.stderr.write(f"rendered via kroki  -> {out}\n")
        return 0
    if write_placeholder(out, source):
        sys.stderr.write(
            f"warning: renderers failed for {src}; placeholder -> {out}\n"
        )
        return 2
    sys.stderr.write(f"error: renderers failed for {src} and placeholder unwritable\n")
    return 3


# --------------------------------------------------------------------------- #
# Arg parsing & dispatch
# --------------------------------------------------------------------------- #
def parse_opts(args: argparse.Namespace) -> RenderOpts:
    # Format: explicit --format wins; else infer from output suffix.
    fmt = args.format
    if fmt == "png" and args.output and args.output.suffix.lower() == ".svg":
        fmt = "svg"
    if args.theme not in VALID_THEMES:
        sys.stderr.write(f"error: --theme must be one of {VALID_THEMES}, got {args.theme!r}\n")
        sys.exit(2)
    return RenderOpts(
        fmt=fmt,
        theme=args.theme,
        bg=args.bg,
        width=args.width,
        scale=args.scale,
        css=args.css,
        config=args.config,
    )


def main() -> int:
    p = argparse.ArgumentParser(
        description="Render Mermaid diagram(s) to PNG/SVG (mmdc -> kroki -> placeholder).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("input", type=Path, nargs="?", default=None,
                   help="path to .mmd file, or '-' for stdin (single-file mode)")
    p.add_argument("-o", "--output", type=Path, default=None,
                   help="output file path (single-file mode)")
    p.add_argument("--input-dir", type=Path, default=None,
                   help="batch mode: render every *.mmd in this directory")
    p.add_argument("--output-dir", type=Path, default=None,
                   help="batch mode: write outputs here (mirrors input filenames)")
    # Render options.
    p.add_argument("--format", choices=["png", "svg"], default="png",
                   help="output format (default: png)")
    p.add_argument("--theme", choices=VALID_THEMES, default="default",
                   help="mermaid theme (default: 'default')")
    p.add_argument("--bg", default="white",
                   help='background: white | transparent | #rrggbb (default: white)')
    p.add_argument("--width", type=int, default=None,
                   help="width in px (mmdc only)")
    p.add_argument("--scale", type=float, default=1.0,
                   help="device pixel scale, e.g. 2 for retina (mmdc only)")
    p.add_argument("--css", type=Path, default=None,
                   help="optional CSS file to style the diagram (mmdc only)")
    p.add_argument("--config", type=Path, default=None,
                   help="optional mermaid JSON config file, overrides --theme (mmdc only)")
    args = p.parse_args()

    # Validate mode.
    batch = args.input_dir is not None
    single = args.input is not None
    if batch and single:
        sys.stderr.write("error: pass either an input file OR --input-dir, not both\n")
        return 2
    if not batch and not single:
        p.print_help(sys.stderr)
        return 2

    opts = parse_opts(args)

    # Batch mode.
    if batch:
        if args.output_dir is None:
            sys.stderr.write("error: --input-dir requires --output-dir\n")
            return 2
        if not args.input_dir.is_dir():
            sys.stderr.write(f"error: not a directory: {args.input_dir}\n")
            return 1
        args.output_dir.mkdir(parents=True, exist_ok=True)
        mmds = sorted(args.input_dir.glob("*.mmd"))
        if not mmds:
            sys.stderr.write(f"warning: no .mmd files found in {args.input_dir}\n")
            return 0
        worst = 0
        for mmd in mmds:
            ext = ".svg" if opts.fmt == "svg" else ".png"
            out = args.output_dir / (mmd.stem + ext)
            rc = render_one(mmd, out, opts)
            worst = max(worst, rc)
        n_ok = sum(1 for m in mmds) - (1 if worst >= 2 else 0)
        sys.stderr.write(
            f"batch: {len(mmds)} input(s); worst exit {worst}\n"
        )
        return worst

    # Single-file mode.
    if args.output is None:
        sys.stderr.write("error: -o/--output is required in single-file mode\n")
        return 2
    return render_one(args.input, args.output, opts)


if __name__ == "__main__":
    sys.exit(main())
