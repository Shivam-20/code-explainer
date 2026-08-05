#!/usr/bin/env bash
# install.sh — install the code-explainer skill into one or more LLM skill roots.
#
# Default target: ~/.agents/skills/code-explainer/
#   (the cross-tool standard; works for ZCode, Claude Code, Codex, Copilot CLI,
#    Cline, Roo, Continue, OpenCode, etc.)
#
# Usage:
#   ./install.sh                 # install into ~/.agents/skills/ (copy)
#   ./install.sh --link          # symlink instead of copy (live-edit the source)
#   ./install.sh --zcode         # install into ~/.zcode/skills/ (highest ZCode priority)
#   ./install.sh --project       # install into ./.agents/skills/ (current project only)
#   ./install.sh --target DIR    # install into a custom directory
#   ./install.sh --all           # install into every detected LLM root
#   ./install.sh --force         # overwrite an existing install without prompting
#   ./install.sh --uninstall     # remove the skill from one or all roots
#   ./install.sh --list          # show where the skill is currently installed
#   ./install.sh --selfcheck     # validate source: frontmatter, files, scripts
#   ./install.sh --help
#
# Flags can be combined: e.g.  ./install.sh --all --link --force

set -euo pipefail

SKILL_NAME="code-explainer"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SRC_DIR="$SCRIPT_DIR"   # the skill folder is this script's parent dir

# --- colors -----------------------------------------------------------------
if [[ -t 1 ]]; then
  C_RESET=$'\033[0m'; C_GREEN=$'\033[1;32m'; C_YELLOW=$'\033[1;33m'
  C_RED=$'\033[1;31m'; C_BLUE=$'\033[1;34m'; C_DIM=$'\033[2m'
else
  C_RESET=""; C_GREEN=""; C_YELLOW=""; C_RED=""; C_BLUE=""; C_DIM=""
fi

log()  { printf '%s==%s %s\n' "$C_BLUE" "$C_RESET" "$*"; }
ok()   { printf '%s✓%s %s\n'  "$C_GREEN" "$C_RESET" "$*"; }
warn() { printf '%s!%s %s\n'  "$C_YELLOW" "$C_RESET" "$*" >&2; }
err()  { printf '%s✗%s %s\n'  "$C_RED" "$C_RESET" "$*" >&2; }

# --- arg parsing ------------------------------------------------------------
ACTION="install"
LINK=false
FORCE=false
ALL=false
ZCODE=false
PROJECT=false
CUSTOM_TARGET=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --help|-h)    ACTION="help"; shift ;;
    --list)       ACTION="list"; shift ;;
    --uninstall)  ACTION="uninstall"; shift ;;
    --selfcheck)  ACTION="selfcheck"; shift ;;
    --link)       LINK=true; shift ;;
    --force|-f)   FORCE=true; shift ;;
    --all)        ALL=true; shift ;;
    --zcode)      ZCODE=true; shift ;;
    --project)    PROJECT=true; shift ;;
    --target)     CUSTOM_TARGET="${2:-}"; shift 2 ;;
    --target=*)   CUSTOM_TARGET="${1#--target=}"; shift ;;
    --name)       SKILL_NAME="${2:-}"; shift 2 ;;
    --)           shift; break ;;
    -*)
      err "unknown flag: $1"
      exit 2
      ;;
    *)
      # positional: treat as an extra install target directory
      if [[ -z "$CUSTOM_TARGET" ]]; then
        CUSTOM_TARGET="$1"
      else
        err "unexpected argument: $1"
        exit 2
      fi
      shift
      ;;
  esac
done

# --- help -------------------------------------------------------------------
if [[ "$ACTION" == "help" ]]; then
  sed -n '2,28p' "$0" | sed 's/^# \{0,1\}//'
  exit 0
fi

# --- sanity checks ----------------------------------------------------------
if [[ ! -f "$SRC_DIR/SKILL.md" ]]; then
  err "SKILL.md not found in $SRC_DIR"
  err "install.sh must live inside the $SKILL_NAME skill folder."
  exit 1
fi
if ! command -v cp >/dev/null 2>&1; then
  err "coreutils 'cp' not found — install manually."
  exit 1
fi

# --- discover LLM roots -----------------------------------------------------
# Returns a newline-separated list of candidate install roots, one per line.
# Only includes dirs that either already exist OR whose parent exists (so we
# can mkdir -p into them).
discover_roots() {
  local roots=()
  # ZCode user-scope (cross-tool standard — the default)
  roots+=("${HOME}/.agents/skills")
  # ZCode highest priority (overrides same-name skill from .agents/)
  roots+=("${HOME}/.zcode/skills")
  # Claude Code
  roots+=("${HOME}/.claude/skills")
  # Codex CLI
  roots+=("${HOME}/.codex/skills")
  # GitHub Copilot CLI / Copilot Chat
  roots+=("${HOME}/.copilot/skills")
  # Continue
  roots+=("${HOME}/.continue/skills")
  # Cline
  roots+=("${HOME}/.cline/skills")
  # Roo
  roots+=("${HOME}/.roo/skills")
  # OpenCode
  roots+=("${HOME}/.opencode/skills")
  # Antigravity
  roots+=("${HOME}/.antigravity/skills")
  # Project-local (relative to cwd)
  roots+=("$(pwd)/.agents/skills")

  local r
  for r in "${roots[@]}"; do
    # Include a root if it exists, or if its grandparent (the LLM config dir) exists.
    if [[ -d "$r" ]] || [[ -d "$(dirname -- "$(dirname -- "$r")")" ]]; then
      printf '%s\n' "$r"
    fi
  done
}

# Filter to the roots the user actually asked for.
selected_roots() {
  local all_roots r
  all_roots="$(discover_roots)"

  # Custom target always wins and is the only target (unless --all also given).
  if [[ "$ALL" == true ]]; then
    printf '%s\n' "$all_roots"
    return
  fi

  local printed=0
  while IFS= read -r r; do
    local pick=false
    [[ "$ZCODE" == true    && "$r" == "${HOME}/.zcode/skills" ]]   && pick=true
    [[ "$PROJECT" == true  && "$r" == "$(pwd)/.agents/skills" ]]   && pick=true
    if [[ -n "$CUSTOM_TARGET" ]]; then
      # Normalize the custom target for comparison.
      local norm
      norm="$(cd -- "$(dirname -- "$CUSTOM_TARGET")" 2>/dev/null && pwd)/$(basename -- "$CUSTOM_TARGET")" 2>/dev/null || echo "$CUSTOM_TARGET"
      [[ "$r" == "$norm" ]] && pick=true
    fi
    # Default (no selection flags): the cross-tool standard root only.
    if [[ "$ZCODE" == false && "$PROJECT" == false && -z "$CUSTOM_TARGET" \
          && "$r" == "${HOME}/.agents/skills" ]]; then
      pick=true
    fi
    if [[ "$pick" == true ]]; then
      printf '%s\n' "$r"
      printed=1
    fi
  done <<<"$all_roots"

  # If a custom target was given but isn't in the auto-discovered list, add it.
  if [[ -n "$CUSTOM_TARGET" && "$printed" == 0 ]]; then
    printf '%s\n' "$CUSTOM_TARGET"
  fi
}

# --- core actions -----------------------------------------------------------
do_install_one() {
  local root="$1"
  local dest="$root/$SKILL_NAME"

  if [[ ! -d "$root" ]]; then
    if ! mkdir -p "$root" 2>/dev/null; then
      err "cannot create $root — skipping"
      return 1
    fi
  fi
  if [[ ! -w "$root" ]]; then
    err "$root is not writable — skipping (try: sudo ./install.sh --target $root)"
    return 1
  fi

  if [[ -e "$dest" || -L "$dest" ]]; then
    if [[ "$FORCE" != true ]]; then
      warn "$dest already exists. Re-run with --force to overwrite."
      return 1
    fi
    rm -rf -- "$dest"
  fi

  if [[ "$LINK" == true ]]; then
    ln -s -- "$SRC_DIR" "$dest"
    ok "symlinked $dest -> $SRC_DIR"
  else
    # -L follows the symlink at SRC_DIR if install.sh itself was invoked via one.
    cp -RL -- "$SRC_DIR" "$dest"
    # Make bundled scripts executable so ./scripts/foo.py works post-install.
    chmod +x -- "$dest"/scripts/*.py 2>/dev/null || true
    chmod +x -- "$dest"/install.sh "$dest"/start.sh 2>/dev/null || true
    ok "copied into $dest"
  fi
}

do_uninstall_one() {
  local root="$1"
  local dest="$root/$SKILL_NAME"
  if [[ ! -e "$dest" && ! -L "$dest" ]]; then
    warn "not installed at $dest"
    return 1
  fi
  rm -rf -- "$dest"
  ok "removed $dest"
}

# --- dispatch ---------------------------------------------------------------
case "$ACTION" in
  install)
    mapfile -t TARGETS < <(selected_roots)
    if [[ ${#TARGETS[@]} -eq 0 ]]; then
      err "no install target selected."
      err "specify --zcode, --project, --target DIR, or --all"
      exit 1
    fi
    log "Installing $SKILL_NAME ($([[ "$LINK" == true ]] && echo symlink || echo copy)) from:"
    printf '%s  %s%s%s\n' "$C_DIM" "$SRC_DIR" "$C_RESET"
    log "Into:"
    local_failed=0
    for t in "${TARGETS[@]}"; do
      printf '  %s%s%s\n' "$C_DIM" "$t" "$C_RESET"
    done
    echo
    for t in "${TARGETS[@]}"; do
      do_install_one "$t" || local_failed=1
    done
    echo
    if [[ "$local_failed" == 0 ]]; then
      ok "Done. Trigger automatically with a prompt like \"explain this code\","
      ok "or force-load with:  /skill $SKILL_NAME <your prompt>"
    else
      warn "Completed with warnings (see above)."
    fi
    ;;

  uninstall)
    if [[ "$ALL" != true && "$ZCODE" != true && "$PROJECT" != true && -z "$CUSTOM_TARGET" ]]; then
      # No flags: uninstall from every root where it exists.
      mapfile -t TARGETS < <(discover_roots)
    else
      mapfile -t TARGETS < <(selected_roots)
    fi
    log "Uninstalling $SKILL_NAME from:"
    any_removed=0
    for t in "${TARGETS[@]}"; do
      if [[ -e "$t/$SKILL_NAME" || -L "$t/$SKILL_NAME" ]]; then
        printf '  %s%s%s\n' "$C_DIM" "$t" "$C_RESET"
        any_removed=1
      fi
    done
    if [[ "$any_removed" == 0 ]]; then
      warn "$SKILL_NAME is not installed in any discovered LLM root."
      exit 0
    fi
    echo
    for t in "${TARGETS[@]}"; do
      do_uninstall_one "$t" || true
    done
    ok "Uninstall complete."
    ;;

  list)
    log "Looking for $SKILL_NAME in discovered LLM roots:"
    found=0
    while IFS= read -r r; do
      local dest="$r/$SKILL_NAME"
      if [[ -L "$dest" ]]; then
        target="$(readlink -- "$dest")"
        ok "${r}/$SKILL_NAME  ${C_DIM}(symlink -> $target)${C_RESET}"
        found=1
      elif [[ -d "$dest" ]]; then
        ok "${r}/$SKILL_NAME  ${C_DIM}(copy)${C_RESET}"
        found=1
      fi
    done < <(discover_roots)
    if [[ "$found" == 0 ]]; then
      warn "not installed anywhere."
    fi
    ;;

  selfcheck)
    # Validate the SOURCE skill (not an installed copy). Catches bad frontmatter,
    # missing files, and non-runnable scripts before you install.
    log "Self-check of $SRC_DIR"
    fail=0

    # 1. Required files present.
    for f in SKILL.md README.md install.sh start.sh \
             references/depth-tiers.md references/diagram-patterns.md \
             references/output-formats.md references/quality-checklist.md \
             references/quickstart-example.md \
             scripts/render_mermaid.py scripts/build_html.py; do
      if [[ ! -f "$SRC_DIR/$f" ]]; then
        err "missing: $f"
        fail=1
      fi
    done

    # 2. SKILL.md frontmatter parses and name matches dir.
    if [[ -f "$SRC_DIR/SKILL.md" ]]; then
      # Extract the YAML block.
      yaml="$(awk '/^---$/{c++; if(c==2) exit; if(c==1) print}' "$SRC_DIR/SKILL.md")"
      if [[ -z "$yaml" ]]; then
        err "SKILL.md: no YAML frontmatter found (expected '---' delimiters)"
        fail=1
      else
        name_line="$(printf '%s\n' "$yaml" | grep -E '^name:' | head -n1)"
        if [[ -z "$name_line" ]]; then
          err "SKILL.md: frontmatter is missing the 'name' field"
          fail=1
        else
          fm_name="$(printf '%s' "$name_line" | sed -E 's/^name:[[:space:]]*"?([^"]+)"?[[:space:]]*$/\1/')"
          if [[ "$fm_name" != "$SKILL_NAME" ]]; then
            err "SKILL.md: name='$fm_name' but directory is '$SKILL_NAME' (must match)"
            fail=1
          else
            ok "frontmatter: name=$fm_name (matches directory)"
          fi
        fi
        if ! printf '%s\n' "$yaml" | grep -qE '^description:'; then
          err "SKILL.md: frontmatter is missing the 'description' field"
          fail=1
        fi
      fi
    fi

    # 3. Scripts are runnable and respond to --help without crashing.
    if command -v python3 >/dev/null 2>&1; then
      for s in scripts/render_mermaid.py scripts/build_html.py; do
        if [[ -f "$SRC_DIR/$s" ]]; then
          if python3 "$SRC_DIR/$s" --help >/dev/null 2>&1; then
            ok "$s --help OK"
          else
            err "$s --help failed (syntax error or import failure)"
            fail=1
          fi
        fi
      done
    else
      warn "python3 not found — skipped script runnability check"
    fi

    # 4. Scripts are executable.
    for s in install.sh start.sh scripts/render_mermaid.py scripts/build_html.py; do
      if [[ -f "$SRC_DIR/$s" && ! -x "$SRC_DIR/$s" ]]; then
        warn "$s not executable (run: chmod +x $s)"
      fi
    done

    echo
    if [[ "$fail" == 0 ]]; then
      ok "Self-check passed."
    else
      err "Self-check FAILED — fix the issues above before installing."
      exit 1
    fi
    ;;

  *)
    err "unknown action: $ACTION"
    exit 2
    ;;
esac
