# code-explainer

A skill that reads code and produces rich, diagram-driven explanations in English with worked
examples. It asks the user up front (via clickable buttons) how deep to go and which output
format they want, then renders to Markdown, Word, PDF, or standalone HTML.

## What it does

- Reads a file, module, or codebase you point it at.
- Always asks two questions up front via `AskUserQuestion`:
  1. **Depth** — Beginner (ELI5) / Quick / Standard / Deep / Architecture-only
  2. **Output format** — Markdown / Word (.docx) / PDF / HTML (pick one or several)
- Builds a plain-English explanation with Mermaid diagrams (flowchart, sequence, class, state,
  ER, C4-style architecture) and a worked example tracing a concrete input through the code.
- Exports to every format you picked.

## Example prompts

- "explain `src/auth/login.ts`"
- "how does the ingest pipeline work? deep dive, PDF"
- "ELI5 the retry logic in `lib/retry.ts`"
- "architecture overview of the payments service, HTML"
- "document this module for new hires"

## File map

| Path                              | Purpose                                                     |
|-----------------------------------|-------------------------------------------------------------|
| `SKILL.md`                        | Main skill — workflow + compact references.                 |
| `install.sh`                      | Install / uninstall / list / selfcheck.                     |
| `start.sh`                        | Verify install, prep output dir, show the prompt to run.    |
| `references/depth-tiers.md`       | Per-tier spec (5 tiers) + large-scope playbook.             |
| `references/diagram-patterns.md`  | Mermaid cookbook + decision table.                          |
| `references/output-formats.md`    | Handoff recipes per output format (md/docx/pdf/html).       |
| `references/quality-checklist.md` | Pre-delivery self-check + Mermaid syntax gotchas.           |
| `references/quickstart-example.md`| Worked example: tiny function → Standard-tier output.       |
| `scripts/render_mermaid.py`       | `.mmd` → PNG/SVG (mmdc → kroki → placeholder), single+batch.|
| `scripts/build_html.py`           | Standalone HTML builder (markdown lib + mermaid + hljs).    |
| `tests/sample/auth.py`            | Tiny sample codebase for end-to-end checks.                 |
| `tests/check_output.py`           | Structure checker for generated explanations.               |

## Quick start

```bash
cd code-explainer
chmod +x install.sh start.sh     # one-time, if not already executable
./install.sh                     # installs into ~/.agents/skills/ (default)
./start.sh                       # verifies install, preps output/, prints the prompt
```

Then in your LLM session:

```
/skill code-explainer explain src/auth/login.ts
```

The skill replies with clickable buttons for **depth** (Beginner / Quick / Standard / Deep /
Architecture-only) and **output format** (Markdown / Word / PDF / HTML).

## Install

`install.sh` is the canonical installer. Default target is `~/.agents/skills/code-explainer/`,
the cross-tool standard (ZCode, Claude Code, Codex, Copilot CLI, Cline, Continue, OpenCode…).

```bash
./install.sh                     # default: copy into ~/.agents/skills/
./install.sh --link              # symlink instead of copy (edits to source go live)
./install.sh --zcode             # ~/.zcode/skills/ — highest ZCode priority (overrides)
./install.sh --project           # ./.agents/skills/ — current project only
./install.sh --target DIR        # custom directory
./install.sh --all               # every detected LLM root on this machine
./install.sh --force             # overwrite an existing install without prompting
./install.sh --list              # show where the skill is currently installed
./install.sh --selfcheck         # validate source: frontmatter, files, scripts
./install.sh --help
```

Combine flags freely, e.g. `./install.sh --all --link --force`.

`--selfcheck` validates the **source** tree before installing: confirms every required file
exists, the SKILL.md frontmatter parses with `name` matching the directory, and the Python
scripts respond to `--help` without crashing. It also warns about non-executable scripts. Run
it after any edit to the skill.

### Which LLM roots are detected

The installer auto-detects and will install into any of these that exist (or whose parent
config dir exists, so it can `mkdir -p` into it):

- `~/.agents/skills/`  — **default**, cross-tool standard
- `~/.zcode/skills/`   — ZCode, highest priority (overrides same-name skills)
- `~/.claude/skills/`  — Claude Code
- `~/.codex/skills/`   — Codex CLI
- `~/.copilot/skills/` — GitHub Copilot
- `~/.continue/skills/`— Continue
- `~/.cline/skills/`   — Cline
- `~/.roo/skills/`     — Roo
- `~/.opencode/skills/`— OpenCode
- `~/.antigravity/skills/`
- `./.agents/skills/`  — current project

### Manual install (no script)

```bash
ln -s "$PWD" ~/.agents/skills/code-explainer     # symlink (live edits)
# …or…
cp -r "$PWD" ~/.agents/skills/code-explainer     # copy (frozen snapshot)
```

## Uninstall

```bash
./install.sh --uninstall          # remove from every root where it's installed
./install.sh --uninstall --zcode  # remove from ~/.zcode/skills/ only
rm -rf ~/.agents/skills/code-explainer   # or do it by hand
```

## Testing

After editing the skill, sanity-check that it still produces well-formed output:

```bash
# 1. Validate the source tree itself.
./install.sh --selfcheck

# 2. Generate an explanation for the bundled sample, then check its structure.
#    (Run inside your LLM session, force-loading the skill:)
#      /skill code-explainer explain tests/sample/auth.py
#    …pick Standard + Markdown, then:
python3 tests/check_output.py output/explainer/auth.md --root .
```

`check_output.py` asserts the Standard-tier **structure** (required sections present, ≥1
mermaid block, every `file:line` citation resolvable, no leaked placeholder diagrams). It's a
shape check, not a golden-file diff, so it won't break on harmless wording changes.## Discovery order (when installed in multiple places)

ZCode resolves same-name skills by path priority (highest first):

1. `<project>/.zcode/skills/code-explainer/`
2. `<project>/.agents/skills/code-explainer/`
3. `~/.zcode/skills/code-explainer/`
4. `~/.agents/skills/code-explainer/`

So `~/.zcode/skills/` is the place to **override** an installed copy, and
`~/.agents/skills/` is the standard place to **install** one.

## Output formats at a glance

| Format | How it's produced                              | Mermaid rendered by           |
|--------|------------------------------------------------|-------------------------------|
| .md    | Written directly with ` ```mermaid ` fences.   | Host renderer (GitHub/VS Code)|
| .docx  | `document-skills:docx` (report scene).         | Pre-rendered PNGs (script).   |
| .pdf   | `document-skills:pdf` HTML→vector-PDF route.   | Native HTML→PDF.              |
| .html  | `scripts/build_html.py`.                       | mermaid.js from CDN.          |

Outputs land under `output/explainer/` relative to the workspace root.

## Dependencies

- **Markdown / HTML outputs:** none beyond Python 3.9+ stdlib (the bundled scripts use only
  `argparse`, `urllib`, `pathlib`). Internet is needed on first open of an HTML file (CDN
  fetch for mermaid.js + highlight.js).
- **DOCX output:** hands off to the `document-skills:docx` skill; `scripts/render_mermaid.py`
  will use local `mmdc` if available (via `npx`), else falls back to kroki.io, else writes a
  labeled placeholder so the doc still builds.
- **PDF output:** hands off to the `document-skills:pdf` skill's Playwright route.

## License

MIT.
