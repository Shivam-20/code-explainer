---
name: code-explainer
description: >-
  Reads code and produces rich, diagram-driven explanations in English with worked examples.
  Use whenever the user wants to understand, explain, document, or onboard to code —
  phrases like "explain this code", "how does X work", "walk me through", "make a diagram of",
  "document this function/module", "architecture overview", "onboarding doc", "what does this do".
  Produces flowcharts, sequence diagrams, class/state diagrams, call graphs, and a plain-English
  walkthrough, then exports to Markdown, Word (.docx), PDF, or standalone HTML. Always asks the
  user up front how deep to go (Beginner / Quick / Standard / Deep / Architecture-only) and which
  output format they want.
license: MIT
metadata:
  category: documentation
---

# code-explainer

Read code, explain it in plain English with diagrams and a worked example, then export to the
format the user picks.

## When to use

Trigger on any request to understand, document, or onboard to code. Examples of prompts that
should fire this skill:

- "explain this code" / "what does this function do"
- "how does the auth flow work"
- "walk me through `src/payments/charge.ts`"
- "make a diagram of the request lifecycle"
- "write an onboarding doc for new hires on this module"
- "architecture overview of the ingest pipeline"

If the user already gave a depth word (e.g. "ELI5", "deep dive", "architecture only"), still
confirm via Step 1 — they may want a different output format than you'd guess.

## Workflow

First check the **diagram-only escape hatch** (below). If it applies, follow that shorter
path. Otherwise run the four standard steps in order. Do not skip Step 1.

### Diagram-only mode (escape hatch)

If the user's prompt asks for *just* a diagram — phrases like "make a diagram of", "draw the
flow for", "flowchart of", "visualize", "architecture diagram of" — and gives no sign they
want prose, skip the depth+format menu. Instead:

1. Read just enough of the code to answer the diagram question (use `Read` for a file, an
   `Explore` subagent for a scope).
2. Ask **one** `AskUserQuestion` with a single-select **Diagram type**:
   `Flowchart` (control/data flow), `Sequence` (actor interaction), `Class` (type hierarchy),
   `State` (lifecycle), `ER` (data model), `Architecture` (modules & boundaries). Default
   recommendation: pick by the decision table in `references/diagram-patterns.md`.
3. Emit the diagram in a Markdown block (```` ```mermaid ````) directly in the chat. If the
   user asked for a file, write it to `output/explainer/<basename>.md` (or `.html`/`.pdf`).
4. Offer: *"Want me to add prose around this — full Standard-tier explanation?"*

Do not produce a full writeup unless asked. The whole point of this mode is to be fast.

### Step 1 — Ask up front (always, for the standard path)

Call `AskUserQuestion` with **two questions in a single call**:

1. **Depth** — single-select, five options: `Beginner (ELI5)`, `Quick`, `Standard`,
   `Deep`, `Architecture-only`. Mark `Standard` as recommended.
2. **Output format** — multi-select, four options: `Markdown (.md)`, `Word (.docx)`,
   `PDF`, `HTML`. Allow the user to pick several.

Why batch: one round-trip, less friction than two separate prompts. Why always: the user
asked for clickable buttons and predictability beats guessing.

If the user's original prompt already nailed both (e.g. "deep dive, export PDF"), you may skip
the call — but only when both axes are unambiguous. Default to asking.

### Step 2 — Read & analyze

- For a single file or small scope: use `Read` directly.
- For a module, package, or unknown tree: launch one `Explore` subagent to map entry points,
  call edges, data flow, and external dependencies. Give it the specific focus areas.
- Identify, in this order: entry points → happy-path data flow → error/edge paths →
  concurrency or I/O → external dependencies → anything surprising.

Take notes as you go. Cite real `file:line` references — never invent symbols.

### Step 3 — Build the explanation

Write the explanation at the chosen depth. See `references/depth-tiers.md` for the full
per-tier spec (audience, required sections, diagram budget, length target, anti-patterns).

**If this is your first run**, skim `references/quickstart-example.md` once — it's a tiny
end-to-end worked example (9-line function → Standard-tier output) that calibrates what
"good" looks like. Don't copy it; match its shape.

**If the scope is a module, package, or multi-file codebase**, follow the large-scope
playbook at the bottom of `references/depth-tiers.md` instead of the single-file structure.
It tells you when large-scope applies, how to delegate the file fan-out to an `Explore`
subagent, and how to structure the explanation around boundaries rather than files.

Pick diagram types by what the code actually does — use the decision table in
`references/diagram-patterns.md`. Default diagram language is **Mermaid**. Keep each diagram
to ≤12 nodes; split into multiple diagrams if larger.

A Standard-tier explanation always includes, at minimum:

1. One-paragraph plain-English overview.
2. A flowchart of the main control/data flow.
3. A per-symbol breakdown (function/class/important variable) with role + `file:line`.
4. A sequence diagram for any multi-actor or async flow.
5. One worked example: trace a concrete input through the code, step by step.
6. A short "Edge cases & errors" section.

### Step 4 — Render

Render to **every** format the user picked in Step 1. Never produce a format they didn't ask
for. See `references/output-formats.md` for the handoff recipe per format:

- **Markdown** — write `.md` directly with ` ```mermaid ` fences.
- **Word (.docx)** — hand off to the `document-skills:docx` skill (report scene); pre-render
  every Mermaid block to PNG via `scripts/render_mermaid.py` first.
- **PDF** — hand off to the `document-skills:pdf` Playwright route (`html2pdf-next.js`);
  Mermaid renders natively in HTML→vector-PDF.
- **HTML** — run `scripts/build_html.py` to emit a standalone `.html` with mermaid.js +
  highlight.js from CDN.

Write outputs under `output/explainer/<basename>.<ext>` relative to the workspace root. Tell
the user the final path(s) when done.

### Step 5 — Self-check before declaring done

Run the checklist in `references/quality-checklist.md`. The highest-value checks:
- **Every `file:line` citation is real** — re-Read the cited lines to confirm the symbol
  exists where you say it does. Never infer line numbers.
- **Every Mermaid block parses** — see the "Mermaid syntax gotchas" section in the same file
  for the failures you'll hit most.
- **For DOCX output: no diagram is the 1×1 placeholder PNG.** If `render_mermaid.py` returned
  exit code 2, either fix the diagram or tell the user explicitly and offer the PDF route.
- **Tier fit** — content matches the tier the user picked (e.g. Architecture-only has no
  per-line walkthrough).

Fix anything that fails before telling the user you're done.

## Depth tiers

Compact reference — full spec in `references/depth-tiers.md`.

| Tier          | Audience        | Diagrams                         | Length     |
|---------------|-----------------|----------------------------------|------------|
| Beginner      | New to the lang | 1 high-level flow                | ~½ page    |
| Quick         | Busy dev        | 1 flowchart                      | ~1 page    |
| Standard      | Default         | flow + sequence (+ class/state)  | 2–4 pages  |
| Deep          | Senior, reviewer| + call graph, ER, complexity     | 4+ pages   |
| Architecture  | Staff/architect | component map, data flow         | 1–2 pages  |

If the user picked a tier but their prompt clearly needs more or less, finish the chosen tier
first, then offer to go deeper/shallower.

## Diagrams

Default: **Mermaid**. Pick the type by what the code does (full cookbook in
`references/diagram-patterns.md`):

| Code shape                       | Diagram                  |
|----------------------------------|--------------------------|
| branches, loops, decisions       | `flowchart TD`           |
| two+ actors/ services talk       | `sequenceDiagram`        |
| types, inheritance, composition  | `classDiagram`           |
| object changes state over time   | `stateDiagram-v2`        |
| tables / records / relations     | `erDiagram`              |
| modules & boundaries             | `flowchart` with subgraphs (C4-style) |

Keep diagrams readable: ≤12 nodes, short labels, left-to-right or top-to-down consistently.
If a diagram would exceed 12 nodes, split it into an overview + per-subsystem detail diagrams.

## Output formats

Compact reference — full handoff recipes in `references/output-formats.md`.

| Format | How                                                   | Mermaid renders via        |
|--------|-------------------------------------------------------|----------------------------|
| .md    | write directly, ` ```mermaid ` fences                 | host renderer (GitHub/VS Code) |
| .docx  | `document-skills:docx` (report scene)                 | pre-rendered PNG (see scripts) |
| .pdf   | `document-skills:pdf` `html2pdf-next.js`              | native HTML→vector PDF     |
| .html  | `scripts/build_html.py`                               | mermaid.js CDN, client-side|

## Tone & language

- **English**, plain prose. Short sentences win.
- **Worked examples over abstractions.** Trace a concrete input through the code.
- **No jargon without a one-line gloss.** First use of a term → define it inline.
- **Cite real code** as `path/to/file.ts:42`. Never invent symbols or line numbers.
- Imperative tone in instructions, conversational tone in explanations.

## File map

- `SKILL.md` — this file (workflow + compact references).
- `references/depth-tiers.md` — full per-tier content spec + large-scope playbook.
- `references/diagram-patterns.md` — Mermaid cookbook + decision table.
- `references/output-formats.md` — handoff recipes per output format.
- `references/quality-checklist.md` — pre-delivery self-check + Mermaid gotchas.
- `references/quickstart-example.md` — worked example (tiny function → Standard output).
- `scripts/render_mermaid.py` — `.mmd` → PNG/SVG (mmdc → kroki → placeholder), single + batch.
- `scripts/build_html.py` — standalone HTML builder (markdown lib + mermaid + highlight.js).
- `install.sh` — install / uninstall / list / selfcheck.
- `start.sh` — launcher: verify install, prep output dir, print prompt.
- `tests/sample/auth.py` — tiny sample codebase for end-to-end checks.
- `tests/check_output.py` — structure checker for generated explanations.
- `README.md` — overview + file map + install/discovery notes.
