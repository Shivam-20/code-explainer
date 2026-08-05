# Depth tiers

Full spec for each tier of the `code-explainer` skill. The main `SKILL.md` has the compact
table; this file tells you exactly what sections, diagrams, and tone each tier needs.

The user picks one of these in Step 1 of the workflow. Build the explanation to match — then
offer to go deeper or shallower if the prompt clearly wanted more or less.

---

## Beginner (ELI5)

**Audience:** someone new to the language or the domain. Assume no prior context.

**Goal:** make them say "oh, that's what this does" — not teach them to write it.

**Sections:**
1. One-paragraph plain-English summary. If you can't explain it without code, use an analogy
   first, then the code.
2. A **real-world analogy** (e.g. "a function is like a recipe", "a queue is like a line at
   the coffee shop").
3. **Term glossary** — every technical term you do use, defined in one line.
4. One **high-level flow diagram** (Mermaid `flowchart LR`, ≤6 nodes). Boxes are concepts,
   not function names.
5. "What goes in / what comes out" — inputs and outputs in plain words.

**Diagram budget:** 1 diagram.

**Length target:** ~½ page.

**Anti-patterns to avoid:**
- Per-line code walkthrough. Skip it.
- Type signatures, generics, error codes.
- More than one diagram — it overwhelms.

---

## Quick

**Audience:** a busy dev who needs the gist in under a minute.

**Goal:** enough to know what the code does, where it lives, and whether it's relevant.

**Sections:**
1. One-paragraph overview (3–5 sentences).
2. One **flowchart** of the main flow (`flowchart TD`, ≤8 nodes).
3. **Key symbols table** — columns: `Name`, `Role`, `Location (file:line)`. 5–10 rows max.

**Diagram budget:** 1 diagram.

**Length target:** ~1 page.

**Anti-patterns to avoid:**
- Going deep on any one function.
- Sequence diagrams, class diagrams — too much for Quick.
- Worked examples — save for Standard.

---

## Standard

**Default tier** if the user is ambiguous after Step 1.

**Audience:** a competent dev who needs to actually use or modify this code.

**Goal:** full mental model — flow, symbols, one concrete trace, edge cases.

**Sections (in order):**
1. **Overview** — 1–2 paragraphs. What it does, why it exists, where it fits.
2. **Main flow diagram** — `flowchart TD` of the happy path.
3. **Per-symbol breakdown** — for each non-trivial function/class/constant: one short
   paragraph (role + side effects + return). Cite `file:line`.
4. **Interaction diagram** — `sequenceDiagram` if there are ≥2 actors/services/async boundaries.
5. **Type model** — `classDiagram` or `erDiagram` if there are interesting types or data
   shapes. Skip if the code is purely procedural with no interesting types.
6. **Worked example** — pick one concrete input, trace it through every step of the flow,
   showing intermediate state. This is the most valuable section; do not skip it.
7. **Edge cases & errors** — what happens on bad input, empty collections, network failure,
   concurrent access. Bullet list.

**Diagram budget:** 2–3 diagrams (flow + sequence, optional class/ER).

**Length target:** 2–4 pages.

**Anti-patterns to avoid:**
- Skipping the worked example. It's the heart of Standard.
- Rewriting the code in English. Explain, don't transliterate.
- Diagrams with >12 nodes — split them.

---

## Deep

**Audience:** senior dev, reviewer, or someone about to refactor/extend this code.

**Goal:** everything Standard gives, plus the stuff that only matters when you're changing it.

**Sections — everything in Standard, plus:**
8. **Call graph** — which symbols call which. Mermaid `flowchart` with arrows = "calls".
   If the graph is large, show it as two diagrams: incoming (who calls X) and outgoing (what
   X calls).
9. **State model** — `stateDiagram-v2` if any object has meaningful lifecycle states.
10. **Complexity** — time and space per public function, in Big-O, with a one-line
    justification. Skip if trivial (O(1) lookups etc.).
11. **Concurrency & I/O** — locks, channels, async boundaries, file/network I/O, retries,
    timeouts. Call out race risks explicitly.
12. **Security notes** — auth checks, input validation, secret handling, injection surface.
    Only if relevant; don't pad.
13. **Design trade-offs** — what the author chose and what they gave up. Alternatives considered
    (if inferable from comments or obviously).
14. **Test coverage gaps** — what's tested, what isn't, what should be.

**Diagram budget:** up to 5 diagrams. Each must earn its place.

**Length target:** 4+ pages; as long as it needs to be.

**Anti-patterns to avoid:**
- Padding with generic advice ("use meaningful names"). Only say something specific.
- Repeating the Standard-tier content. Add to it.
- Speculating about authorial intent beyond what's inferable from the code.

---

## Architecture-only

**Audience:** staff engineer, architect, or tech lead who wants the system shape, not the
implementation.

**Goal:** component map, data flow across boundaries, dependency directions — full stop.

**Sections:**
1. **System map** — one `flowchart` with `subgraph` per module/service (C4-style). Show
   boundaries and the direction of dependencies. ≤12 top-level nodes.
2. **Data flow** — trace a request or event as it crosses component boundaries. Use
   `sequenceDiagram` if multi-actor, otherwise a numbered list.
3. **Dependency directions** — who depends on whom. Call out cycles (they're usually bugs).
4. **Runtime / deployment notes** — processes, queues, datastores, config the code assumes.
   Only what's visible from the code or standard conventions.

**Diagram budget:** 1–2 diagrams (system map + optional data flow sequence).

**Length target:** 1–2 pages.

**Anti-patterns to avoid:**
- Per-symbol or per-line walkthrough. Explicitly skip it.
- Implementation details (function bodies, algorithms) unless they're architecturally
  load-bearing (e.g. "this is O(n²) and runs on the hot path").

---

## If the user picked the wrong tier

After delivering the chosen tier, if the prompt clearly wanted more or less, offer a one-line
upgrade/downgrade: *"Want me to go deeper on the auth module? I can re-run at Deep."* Don't
re-ask via `AskUserQuestion` for this follow-up — a plain chat question is fine.

---

## Large-scope playbook (module, package, or multi-file codebase)

When the user points at a directory, a package, or "the X service" rather than a single file,
the per-symbol walkthrough that Standard tier assumes becomes unreadable. Use this playbook
instead. It layers on top of whatever tier the user picked — it changes *how you gather and
structure*, not the depth itself.

### Step 0 — Decide if this is large-scope

Treat it as large-scope if **any** of these are true:
- The target is a directory, glob, or "the whole module/service".
- There are more than ~3 entry points (CLI commands, HTTP handlers, exported public functions
  that callers actually use).
- The code spans more than ~5 files, or has clear sub-modules / packages.
- Data crosses a process, filesystem, or network boundary inside the scope.

If none of those, use the normal single-file flow — don't over-engineer a 2-file helper.

### Step 1 — Map before you read (use a subagent)

Launch one `Explore` subagent with a focused brief: *"map the entry points, public surface,
sub-module boundaries, and external dependencies of `<scope>`. For each entry point, give me
file:line and a one-line description. Don't dump file contents."* Take that map as your
skeleton — you'll fill in the prose around it, not the other way around.

Why a subagent: reading every file in scope yourself burns context you'll need for the
explanation. Delegate the fan-out.

### Step 2 — Structure the explanation around boundaries, not files

Use this section order for large-scope (it replaces the single-file Standard ordering):

1. **System map** — one C4-style `flowchart` with `subgraph` per sub-module/package. ≤12
   top-level nodes. This is the diagram the reader will reference most.
2. **Entry points** — table: name, kind (CLI / HTTP / exported function / queue consumer),
   file:line, one-line purpose. Usually 3–8 rows.
3. **Per-sub-module breakdown** — for each subgraph in the system map: 1 short paragraph on
   its responsibility + its public interface. Do **not** walk through every function inside.
4. **Cross-boundary data flow** — `sequenceDiagram` for the canonical request/event as it
   crosses sub-module boundaries. This is the large-scope equivalent of the worked example.
5. **Shared state & contracts** — shared data structures, DB schema, message/event formats,
   config. `erDiagram` if there's a data model.
6. **Edge cases & errors** — what happens when a sub-module is unavailable, slow, or returns
   bad data. Failure modes are more important at this scale than at single-file.

### Step 3 — Diagram discipline at scale

- **Always lead with the system map.** It orients everything else.
- **One diagram per sub-system** for detail, not one giant diagram. If a sub-module's internal
  flow is interesting, give it its own flowchart under that sub-module's section.
- **Cap any single diagram at 12 nodes.** At large scope this is non-negotiable — a 40-node
  diagram is a wall, not a map.
- **Label arrows with the data that flows**, not just an arrow: `User svc --"POST /login"--> Auth svc`.
- **Call-graphs go in their own section** (Deep tier), split incoming/outgoing per entry point.

### Step 4 — What to skip at large scope

- Per-line walkthrough of any file. Even at Deep tier, go to the function level, not the line.
- Every private helper. Mention them only if they're load-bearing (e.g. a retry loop that all
  entry points depend on).
- Re-explaining things the system map already shows. Trust the map; reference it by name.

### Tier interaction

- **Beginner / Quick at large scope** → essentially just the system map + a paragraph. That's
  fine; don't pad.
- **Architecture-only at large scope** → this playbook *is* the Architecture tier. The system
  map + data flow + dependency directions are the whole deliverable.
- **Deep at large scope** → add the call graph and per-sub-module complexity, but still resist
  the pull to go line-by-line.
