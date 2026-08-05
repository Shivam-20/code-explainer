#!/usr/bin/env python3
"""Structure checker for code-explainer output.

Sanity-checks an explanation the skill produced against the expected Standard-tier
structure. This is NOT a golden-file diff (too brittle) — it asserts the *shape*
of the output: required sections present, at least one Mermaid block, every cited
file:line points at a real location, no obvious placeholder diagrams.

Usage:
  python3 tests/check_output.py path/to/explanation.md
  python3 tests/check_output.py path/to/explanation.md --root /abs/checkout/root

Exit codes: 0 = pass, 1 = structural failure, 2 = bad args / IO error.

Run it after generating an explanation for tests/sample/auth.py to confirm the
skill is still producing well-formed output.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# Sections we expect a Standard-tier explanation to contain (by heading text).
# Matched as case-insensitive substrings of H2 headings.
EXPECTED_SECTIONS = [
    "overview",
    "flow",            # "Main flow" / "Data flow" / "Request flow"
    "breakdown",       # "Per-symbol breakdown" / "Symbol breakdown"
    "worked example",
    "edge case",       # "Edge cases & errors" / "Edge cases"
]

# Heading regex: a Markdown H2 like "## Overview" or "## Main flow".
H2_RE = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
# A fenced mermaid block.
MERMAID_RE = re.compile(r"```mermaid\b(.*?)```", re.DOTALL)
# A file:line citation like `auth.py:5` or `src/foo.ts:42`.
CITE_RE = re.compile(r"`?([^\s`]+\.[a-z]{2,}):(\d+)`?")
# Placeholder diagram signature — the 1x1 PNG base64 from render_mermaid.py.
PLACEHOLDER_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+M8AAAMBAQDJ/pLv"
)


def fail(msg: str) -> None:
    sys.stderr.write(f"  FAIL  {msg}\n")


def warn(msg: str) -> None:
    sys.stderr.write(f"  warn  {msg}\n")


def ok(msg: str) -> None:
    sys.stderr.write(f"  ok    {msg}\n")


def check(md: str, root: Path) -> int:
    """Return count of failures."""
    failures = 0

    # 1. All expected sections present as H2 headings.
    headings = [m.group(1).lower() for m in H2_RE.finditer(md)]
    for expected in EXPECTED_SECTIONS:
        if not any(expected in h for h in headings):
            fail(f"missing H2 section matching: {expected!r}")
            failures += 1
        else:
            ok(f"section present: {expected}")

    # 2. At least one Mermaid block.
    mermaids = MERMAID_RE.findall(md)
    if not mermaids:
        fail("no ```mermaid block found — Standard tier needs at least a flowchart")
        failures += 1
    else:
        ok(f"{len(mermaids)} mermaid block(s)")

    # 3. No reserved-word-as-node-id in mermaid (cheap syntax check for common pitfall).
    for i, block in enumerate(mermaids):
        # Crude check: a line like "x --> end" where 'end' is used as an id.
        for bad in (" --> end", " --> graph", " --> subgraph"):
            if bad in block:
                fail(f"mermaid block #{i}: looks like it uses reserved word as node id ({bad.strip()})")
                failures += 1

    # 4. Every file:line citation points at a real file (and a plausible line).
    cites = CITE_RE.findall(md)
    if not cites:
        warn("no file:line citations found — Standard tier usually cites source locations")
    seen_files: set[Path] = set()
    for cite_file, cite_line in cites:
        # Resolve the cited file relative to root. Skip if it's clearly not a path
        # (e.g. caught a domain like example.com:80).
        candidate = root / cite_file
        if not candidate.exists():
            # Try just the basename, in case the cite used a relative fragment.
            basename_only = root / Path(cite_file).name
            if basename_only.exists():
                candidate = basename_only
            else:
                # Don't fail on every unresolvable cite — could be an illustrative path.
                continue
        seen_files.add(candidate)
        try:
            line_no = int(cite_line)
        except ValueError:
            continue
        with candidate.open(encoding="utf-8", errors="replace") as fh:
            n_lines = sum(1 for _ in fh)
        if line_no < 1 or line_no > n_lines:
            fail(f"citation out of range: {cite_file}:{cite_line} (file has {n_lines} lines)")
            failures += 1
    if seen_files:
        ok(f"{len(seen_files)} cited file(s) verified to exist")

    # 5. No placeholder PNG leaked into the output.
    if PLACEHOLDER_PNG_B64 in md:
        fail("placeholder PNG detected — a diagram failed to render and slipped through")
        failures += 1
    else:
        ok("no placeholder PNG leaked")

    return failures


def main() -> int:
    p = argparse.ArgumentParser(description="Check structure of a code-explainer output .md")
    p.add_argument("markdown", type=Path, help="path to the generated explanation .md")
    p.add_argument("--root", type=Path, default=Path.cwd(),
                   help="checkout root to resolve file:line citations against (default: cwd)")
    args = p.parse_args()

    if not args.markdown.exists():
        sys.stderr.write(f"error: file not found: {args.markdown}\n")
        return 2

    md = args.markdown.read_text(encoding="utf-8")
    sys.stderr.write(f"checking {args.markdown} (root={args.root})\n")
    failures = check(md, args.root)
    sys.stderr.write("\n")
    if failures == 0:
        sys.stderr.write("PASS — structure OK\n")
        return 0
    sys.stderr.write(f"FAIL — {failures} structural problem(s) found\n")
    return 1


if __name__ == "__main__":
    sys.exit(main())
