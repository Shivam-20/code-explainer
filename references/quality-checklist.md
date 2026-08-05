# Quality checklist & Mermaid gotchas

Run this checklist on the explanation **before** you tell the user you're done. It catches the
most common failure modes: hallucinated references, broken diagrams, placeholders slipping
through, and prose that doesn't match the chosen depth tier.

## Pre-delivery checklist

### References (highest-value check — do this first)
- [ ] Every `file:line` citation points at a real line in a real file. Re-Read the cited lines
      to confirm the symbol exists where you say it does. **Never infer line numbers** — open
      the file and check.
- [ ] Every symbol name in prose/diagrams matches the code verbatim (case, spelling).
- [ ] No invented function/class/variable names. If you're unsure a symbol exists, either
      verify it or rephrase to avoid naming it.

### Diagrams
- [ ] Each Mermaid block parses. Run `scripts/render_mermaid.py` on each, or paste into the
      [Mermaid Live Editor](https://mermaid.live). See "Gotchas" below for common breakage.
- [ ] Every node label is a real name from the code (no placeholder text like `Step1`).
- [ ] Each diagram ≤12 nodes. Larger → split.
- [ ] Error/success terminals colored in flowcharts.
- [ ] For DOCX output: no diagram is the 1×1 placeholder PNG. If `render_mermaid.py` returned
      exit code 2 (placeholder), either fix the diagram or tell the user explicitly and offer
      the PDF route (which renders Mermaid natively).

### Worked example (Standard / Deep tiers)
- [ ] The traced input is concrete (real values, not "some input").
- [ ] Every step of the trace shows the intermediate state, not just the final result.
- [ ] The trace actually matches what the code does — walk through the code as you read it.

### Tier fit
- [ ] Content matches the tier the user picked (see `depth-tiers.md`).
      - Beginner: no per-line walkthrough, has analogy + glossary.
      - Quick: ≤1 page, no sequence/class diagrams.
      - Architecture-only: **no** per-symbol/per-line walkthrough.
- [ ] If the user picked multiple output formats, you produced every one.

### Output hygiene
- [ ] Files written under `output/explainer/<basename>.<ext>`.
- [ ] Temp `.mmd` files and per-page PNGs cleaned up.
- [ ] Told the user the final path(s).

---

## Mermaid syntax gotchas

Mermaid is picky. These are the failures you'll hit most often:

### 1. Special characters in labels break parsing
Wrap any label containing spaces, commas, colons, parentheses, or quotes in double quotes:

```mermaid
%% breaks — colon and parens confuse the parser
flowchart TD
    A --> B[if x > 0: doThing()]

%% works
flowchart TD
    A --> B["if x > 0: doThing()"]
```

### 2. `end` without semicolon is fine in v10+, but be consistent
Modern Mermaid accepts both `end` and `end;`. Don't mix styles within one diagram — pick one.

### 3. Reserved words as node IDs
`end`, `subgraph`, `graph`, `flowchart`, `class`, `click` cannot be node IDs. Rename:

```mermaid
%% breaks — 'end' is reserved
flowchart TD
    start --> end

%% works
flowchart TD
    start --> finish
```

### 4. Arrow types
- `-->` solid arrow
- `-.->` dotted arrow
- `==>` thick arrow
- `-- text -->` labeled arrow (note the spaces around the text)
- `---` line, no arrowhead

### 5. `sequenceDiagram` activation and rect
`activate A` / `deactivate A` (or `A->>B: msg\nactivate B`) draws lifelines. Group with:
```
rect rgb(240, 240, 240)
    A->>B: ...
end
```

### 6. `classDiagram` relation arrows
- `<|--` inheritance
- `*--` composition
- `o--` aggregation
- `-->` association
Multi-target: `Animal <|-- Dog` and `Animal <|-- Cat` — don't try `Animal <|-- Dog, Cat`.

### 7. `erDiagram` cardinality syntax
```
USER ||--o{ ORDER : places     %% one-to-many
USER ||--|| PROFILE : has       %% one-to-one
ORDER ||--|{ LINE_ITEM : has    %% one-to-many (mandatory child)
```
The cardinality goes between the two entity names, with the colon-text being the relation label.

### 8. Comments and titles
`%%` is a comment in `flowchart`/`sequenceDiagram`/etc. Use `title: My Diagram` on its own
line for a title. Don't use `#` or `//` for comments.

### 9. C4-style `subgraph` gotchas
- `subgraph` names must be unique within the diagram.
- Closing `end` is required for every `subgraph`.
- To style a subgraph: `style subgraphId fill:#f9f,stroke:#333`.

### 10. Quoting the whole diagram source for renderers
When passing Mermaid to `render_mermaid.py` via stdin or a `.mmd` file, **don't** wrap it in
backticks or a Markdown fence — the renderer wants raw Mermaid, not Markdown.

### 11. Theme / background for render
`render_mermaid.py` accepts `--theme dark|light|default` and `--bg white|transparent|<hex>`.
Default is `default` theme + white background (matches most docs). For dark-theme PDFs, pass
`--theme dark --bg "#1f2328"`.

### 12. Quick sanity test
When in doubt, render to SVG first (small, instant, vector-accurate) to check layout, then
re-render to PNG at the final size:
```bash
python3 scripts/render_mermaid.py diag.mmd -o diag.svg      # quick check
python3 scripts/render_mermaid.py diag.mmd -o diag.png --scale 2  # final, retina
```
