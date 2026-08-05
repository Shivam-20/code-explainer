#!/usr/bin/env python3
"""Assemble a standalone HTML file from a Markdown body.

Uses the pure-Python `markdown` library when available (full support: tables,
fenced code, inline code, bold/italic, nested lists, links). Falls back to a
stdlib-only mini-parser so the script never hard-fails on a missing dep.

Mermaid fences render client-side via mermaid.js from CDN; non-mermaid code
blocks get syntax highlighting via highlight.js from CDN.

Used by the code-explainer skill to produce a shareable single-file HTML preview.

Usage:
  python3 build_html.py --title "Explainer: auth flow" \\
      --body output/explainer/auth.md \\
      --out  output/explainer/auth.html

  python3 build_html.py --title "X" --body in.md --out out.html --theme dark
"""

from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

try:
    import markdown as _md  # type: ignore
    _HAS_MD = True
except ImportError:
    _HAS_MD = False


HTML_TEMPLATE = """\
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  :root {{
    --fg:#1f2328; --bg:#ffffff; --muted:#57606a;
    --code-bg:#f6f8fa; --border:#d0d7de;
  }}
  body.dark {{
    --fg:#c9d1d9; --bg:#0d1117; --muted:#8b949e;
    --code-bg:#161b22; --border:#30363d;
  }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
    color: var(--fg); background: var(--bg);
    max-width: 880px; margin: 0 auto; padding: 2rem 1.25rem 6rem;
    line-height: 1.6; font-size: 16px;
  }}
  h1, h2, h3 {{ line-height: 1.25; }}
  h1 {{ border-bottom: 1px solid var(--border); padding-bottom: .3em; }}
  h2 {{ border-bottom: 1px solid var(--border); padding-bottom: .3em; margin-top: 2em; }}
  code, pre {{ font-family: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace; }}
  code {{ background: var(--code-bg); padding: .15em .35em; border-radius: 4px; font-size: .92em; }}
  pre {{ background: var(--code-bg); padding: 1em; border-radius: 6px; overflow:auto; }}
  pre code {{ background: transparent; padding: 0; }}
  pre.mermaid {{ background: transparent; text-align: center; }}
  blockquote {{ color: var(--muted); border-left: 3px solid var(--border); margin: 0; padding: 0 1em; }}
  table {{ border-collapse: collapse; margin: 1em 0; }}
  th, td {{ border: 1px solid var(--border); padding: .4em .7em; }}
  th {{ background: var(--code-bg); }}
  a {{ color: #0969da; }}
  body.dark a {{ color: #58a6ff; }}
</style>
<link rel="stylesheet" id="hljs-css"
      href="https://cdn.jsdelivr.net/npm/@highlightjs/cdn-assets@11.9.0/styles/github.min.css">
<script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/@highlightjs/cdn-assets@11.9.0/highlight.min.js"></script>
</head>
<body class="{body_class}">
<h1>{title_esc}</h1>
{body_html}
<script>
  mermaid.initialize({{ startOnLoad: true, securityLevel: 'loose', theme: '{mermaid_theme}' }});
  window.addEventListener('DOMContentLoaded', () => {{
    document.querySelectorAll('pre code:not(.mermaid)').forEach(el => {{
      try {{ hljs.highlightElement(el); }} catch (e) {{}}
    }});
  }});
</script>
</body>
</html>
"""


# --------------------------------------------------------------------------- #
# Markdown -> HTML
# --------------------------------------------------------------------------- #
def md_to_html_full(md: str) -> str:
    """Use the `markdown` library. Tables + fenced_code + nested lists."""
    extensions = ["tables", "fenced_code", "nl2br", "sane_lists", "toc"]
    # Pull fenced ```mermaid blocks out BEFORE markdown touches them so they
    # survive as <pre class="mermaid"> rather than <pre><code class="mermaid">.
    placeholders: list[str] = []
    def _stash(m: re.Match) -> str:
        body = m.group(1)
        ph = f"\x00MERMAID{len(placeholders)}\x00"
        placeholders.append(
            f'<pre class="mermaid">{html.escape(body)}</pre>'
        )
        return ph
    protected = re.sub(
        r"```mermaid\n(.*?)```",
        _stash,
        md,
        flags=re.DOTALL,
    )
    rendered = _md.markdown(protected, extensions=extensions, output_format="html5")
    # Restore mermaid blocks.
    for i, block in enumerate(placeholders):
        rendered = rendered.replace(f"\x00MERMAID{i}\x00", block)
    return rendered


def md_to_html_fallback(md: str) -> str:
    """Tiny structural Markdown -> HTML for when the `markdown` lib is missing.
    Handles headings, fenced code (incl. mermaid), blockquotes, ordered and
    unordered lists (flat), paragraphs, and tables (GFM pipe syntax)."""
    lines = md.splitlines()
    out: list[str] = []
    i = 0
    in_ul = False
    in_ol = False
    in_table = False
    table_rows: list[list[str]] = []

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>"); in_ul = False
        if in_ol:
            out.append("</ol>"); in_ol = False

    def close_table() -> None:
        nonlocal in_table, table_rows
        if in_table and table_rows:
            out.append("<table>")
            for idx, cells in enumerate(table_rows):
                tag = "th" if idx == 0 else "td"
                row = "".join(f"<{tag}>{html.escape(c.strip())}</{tag}>" for c in cells)
                out.append(f"<tr>{row}</tr>")
            out.append("</table>")
        in_table = False
        table_rows = []

    while i < len(lines):
        line = lines[i]

        # Fenced code block (```lang)
        fence = re.match(r"^```(\w*)\s*$", line)
        if fence:
            close_lists(); close_table()
            lang = fence.group(1)
            block: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                block.append(lines[i])
                i += 1
            i += 1  # consume closing fence
            content = html.escape("\n".join(block))
            if lang.lower() == "mermaid":
                out.append(f'<pre class="mermaid">{content}</pre>')
            else:
                cls = f' class="language-{lang}"' if lang else ""
                out.append(f"<pre><code{cls}>{content}</code></pre>")
            continue

        # GFM table row
        if "|" in line and re.match(r"^\s*\|.*\|\s*$", line):
            close_lists()
            # Skip the alignment separator row (|---|---|).
            if re.match(r"^\s*\|?[\s:|-]+\|\s*$", line) and set(line) <= set("|:- "):
                i += 1
                continue
            cells = [c for c in line.strip().strip("|").split("|")]
            table_rows.append(cells)
            in_table = True
            i += 1
            continue
        elif in_table:
            close_table()

        # Heading
        h = re.match(r"^(#{1,6})\s+(.*)$", line)
        if h:
            close_lists()
            level = len(h.group(1))
            out.append(f"<h{level}>{html.escape(h.group(2))}</h{level}>")
            i += 1
            continue

        # Blockquote
        if line.startswith(">"):
            close_lists()
            out.append(f"<blockquote>{html.escape(line[1:].strip())}</blockquote>")
            i += 1
            continue

        # Unordered list
        if re.match(r"^\s*[-*+]\s+", line):
            if not in_ul:
                close_lists(); out.append("<ul>"); in_ul = True
            out.append(f"<li>{html.escape(re.sub(r'^\s*[-*+]\s+', '', line))}</li>")
            i += 1
            continue

        # Ordered list
        if re.match(r"^\s*\d+\.\s+", line):
            if not in_ol:
                close_lists(); out.append("<ol>"); in_ol = True
            out.append(f"<li>{html.escape(re.sub(r'^\s*\d+\.\s+', '', line))}</li>")
            i += 1
            continue

        # Blank line
        if not line.strip():
            close_lists()
            i += 1
            continue

        # Paragraph
        close_lists()
        out.append(f"<p>{html.escape(line)}</p>")
        i += 1

    close_lists()
    close_table()
    return "\n".join(out)


def md_to_html(md: str) -> str:
    if _HAS_MD:
        return md_to_html_full(md)
    sys.stderr.write(
        "warning: 'markdown' library not installed; using built-in fallback parser. "
        "Install with: pip install markdown\n"
    )
    return md_to_html_fallback(md)


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main() -> int:
    p = argparse.ArgumentParser(
        description="Assemble a standalone HTML doc (mermaid + highlight.js) from Markdown.",
    )
    p.add_argument("--title", required=True, help="document title (also shown as H1)")
    p.add_argument("--body", type=Path, required=True, help="path to the Markdown body")
    p.add_argument("--out", type=Path, required=True, help="output .html path")
    p.add_argument("--theme", choices=["light", "dark"], default="light",
                   help="page theme (default: light)")
    args = p.parse_args()

    if not args.body.exists():
        sys.stderr.write(f"error: body file not found: {args.body}\n")
        return 1

    md = args.body.read_text(encoding="utf-8")
    body_html = md_to_html(md)
    body_class = "" if args.theme == "light" else "dark"
    # mermaid theme aligns with page theme for visual consistency.
    mermaid_theme = "default" if args.theme == "light" else "dark"

    page = HTML_TEMPLATE.format(
        title=html.escape(args.title),
        title_esc=html.escape(args.title),
        body_html=body_html,
        body_class=body_class,
        mermaid_theme=mermaid_theme,
    )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(page, encoding="utf-8")
    sys.stderr.write(f"wrote {args.out} (theme={args.theme}, markdown_lib={_HAS_MD})\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
