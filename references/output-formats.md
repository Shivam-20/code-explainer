# Output formats

For each format the user can pick in Step 1: the exact render path, where Mermaid gets
rendered, and where to write the file.

Output base dir is always `output/explainer/` relative to the workspace root. Create it if it
does not exist. Use the source file's basename (or a slug of the topic) as the output name.

---

## Markdown (.md)

**Mermaid renders via:** the host renderer (GitHub, VS Code preview, Obsidian, etc.).

**Steps:**
1. Assemble the explanation as a single Markdown string with ` ```mermaid ` fenced blocks for
   every diagram.
2. Write to `output/explainer/<basename>.md`.

**Example block in the .md:**

````markdown
## Request flow

```mermaid
flowchart TD
    A([Request in]) --> B{Valid?}
    B -- yes --> C[Handle]
    B -- no --> D[400]
```
````

**Notes:**
- Don't escape the backticks. Keep fences on their own lines.
- This is the cheapest path and a common intermediate — if the user picks multiple formats,
  write the Markdown first, then derive the others from it.

---

## Word (.docx)

**Mermaid renders via:** pre-rendered PNG images (the `document-skills:docx` skill has no
native Mermaid pipeline).

**Steps:**
1. Write the Markdown version first (you'll reuse the prose).
2. For every Mermaid block, extract the source into a `.mmd` file under a temp dir and run
   `scripts/render_mermaid.py` to produce a PNG. Replace the fenced block in the doc with the
   image.
3. Hand off to the `document-skills:docx` skill, **report scene**:
   - Content: your prose + the rendered PNGs.
   - Cover: pick a recipe (R1–R7) appropriate for a technical doc (R3 or R5 usually fit).
   - TOC: required for any doc >2 pages.
4. After generation, run the validator:
   ```bash
   python3 "$DOCX_SCRIPTS/postcheck.py" output/explainer/<basename>.docx
   ```
   where `DOCX_SCRIPTS=/home/system04/.zcode/cli/plugins/cache/zcode-plugins-official/document-skills/0.1.0/skills/docx/scripts`.
5. Fix any failures the postcheck reports, then re-run.

**Notes:**
- `render_mermaid.py` cascades `mmdc` → kroki.io → placeholder. If it falls back to
  placeholder, tell the user the diagrams didn't render and offer the PDF route instead (which
  renders Mermaid natively).

---

## PDF

**Mermaid renders via:** native HTML→vector PDF through the `document-skills:pdf` Playwright
route. Best fidelity for complex diagrams.

**Steps:**
1. Build a single HTML document containing the prose + inline ` ```mermaid ` blocks. Use
   `scripts/build_html.py` (or hand-write equivalent HTML) — it loads mermaid.js from CDN.
2. Convert HTML → PDF with the pdf skill's multi-page renderer:
   ```bash
   PDF_SKILL_DIR=/home/system04/.zcode/cli/plugins/cache/zcode-plugins-official/document-skills/0.1.0/skills/pdf
   node "$PDF_SKILL_DIR/scripts/html2pdf-next.js" \
        output/explainer/<basename>.html \
        --output output/explainer/<basename>.pdf \
        --width 210mm --height 297mm
   ```
3. Run QA:
   ```bash
   python3 "$PDF_SKILL_DIR/scripts/poster_validate.py" check-html output/explainer/<basename>.html
   python3 "$PDF_SKILL_DIR/scripts/pdf_qa.py" output/explainer/<basename>.pdf
   ```

**Notes:**
- The PDF route keeps diagrams as vector art — they stay sharp at any zoom. Prefer this format
  when the user cares about diagram legibility or plans to print.
- Set PDF metadata Title/Author/Creator (`meta.brand` from the pdf skill) before finalizing.

---

## HTML

**Mermaid renders via:** mermaid.js from CDN, client-side.

**Steps:**
1. Write the Markdown body to a temp file.
2. Run:
   ```bash
   python3 scripts/build_html.py \
       --title "Explainer: <topic>" \
       --body  output/explainer/<basename>.md \
       --out   output/explainer/<basename>.html
   ```
3. Tell the user to open it in any browser; diagrams render on load.

**Notes:**
- Requires internet on first open (CDN fetch). For an offline single-file build, swap the CDN
  `<script>` tags for inlined mermaid.min.js — but default to CDN, it's much smaller.
- Syntax highlighting uses highlight.js from the same CDN.

---

## When the user picks multiple formats

Render Markdown first, then derive the others:

```
Markdown ──▶ HTML   (build_html.py reads the .md)
         └─▶ PDF    (HTML → html2pdf-next.js)
         └─▶ DOCX   (per-block PNG render + docx skill)
```

Tell the user every final path when done. Don't leave intermediates (temp `.mmd`, per-page
PNGs) lying around — clean up the temp dir at the end.
