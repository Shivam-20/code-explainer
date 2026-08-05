#!/usr/bin/env bash
# start.sh — get the code-explainer skill ready to use and show how to invoke it.
#
# What it does:
#   1. Makes sure the skill is installed somewhere ZCode can find it
#      (offers to run install.sh if not).
#   2. Creates ./output/explainer/ where rendered docs will land.
#   3. Prints the exact prompt to paste into your LLM session, and copies
#      an example prompt to the clipboard if a clipboard tool is available.
#
# Usage:
#   ./start.sh                     # default check + show prompt
#   ./start.sh --file PATH         # pre-fill the prompt with a file to explain
#   ./start.sh --install           # auto-install into ~/.agents/skills/ if missing
#   ./start.sh --help

set -euo pipefail

SKILL_NAME="code-explainer"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
OUTPUT_DIR="$(pwd)/output/explainer"

AUTO_INSTALL=false
TARGET_FILE=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --help|-h) sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    --install) AUTO_INSTALL=true; shift ;;
    --file)    TARGET_FILE="${2:?--file requires a path}"; shift 2 ;;
    --file=*)  TARGET_FILE="${1#--file=}"; shift ;;
    *) err "unknown arg: $1" 2>/dev/null || { echo "unknown arg: $1" >&2; }; exit 2 ;;
  esac
done

# Colors (only if interactive).
if [[ -t 1 ]]; then
  C_RESET=$'\033[0m'; C_GREEN=$'\033[1;32m'; C_YELLOW=$'\033[1;33m'
  C_BLUE=$'\033[1;34m'; C_DIM=$'\033[2m'; C_BOLD=$'\033[1m'
else
  C_RESET=""; C_GREEN=""; C_YELLOW=""; C_BLUE=""; C_DIM=""; C_BOLD=""
fi
log()  { printf '%s==%s %s\n' "$C_BLUE" "$C_RESET" "$*"; }
ok()   { printf '%s✓%s %s\n'  "$C_GREEN" "$C_RESET" "$*"; }
warn() { printf '%s!%s %s\n'  "$C_YELLOW" "$C_RESET" "$*" >&2; }

# 1. Check install status via install.sh --list.
installed_root=""
list_output="$("$SCRIPT_DIR/install.sh" --list 2>/dev/null || true)"
if echo "$list_output" | grep -qE "$(printf '%s' "$HOME")/.(agents|zcode)/skills/$SKILL_NAME"; then
  installed_root="$(echo "$list_output" | grep -oE "$(printf '%s' "$HOME")/.(agents|zcode)/skills/$SKILL_NAME" | head -n1)"
  ok "skill already installed at: $installed_root"
else
  warn "skill is not installed into a ZCode user-scope root yet."
  if [[ "$AUTO_INSTALL" == true ]]; then
    log "Installing (default target ~/.agents/skills/)…"
    bash "$SCRIPT_DIR/install.sh"
  else
    echo
    printf '  %sRun now?%s  %s./install.sh%s   (or %s./install.sh --all%s for every LLM)\n' \
      "$C_BOLD" "$C_RESET" "$C_DIM" "$C_RESET" "$C_DIM" "$C_RESET"
    echo  "  Then re-run ./start.sh."
    exit 0
  fi
fi

# 2. Prepare the output directory.
mkdir -p -- "$OUTPUT_DIR"
ok "output dir ready: $OUTPUT_DIR"

# 3. Build the suggested prompt.
if [[ -n "$TARGET_FILE" ]]; then
  if [[ ! -e "$TARGET_FILE" ]]; then
    warn "file not found: $TARGET_FILE (continuing anyway)"
  fi
  PROMPT="/skill $SKILL_NAME explain $TARGET_FILE"
else
  PROMPT="/skill $SKILL_NAME explain <paste a file path or describe the code>"
fi

# 4. Show + copy the prompt.
echo
log "How to use it"
echo  "  In your LLM session (ZCode / Claude Code / Codex / etc.), type:"
printf '  %s%s%s\n' "$C_BOLD" "$PROMPT" "$C_RESET"
echo  "  The skill will then ask you (clickable buttons):"
echo  "    • Depth:  Beginner (ELI5) / Quick / Standard / Deep / Architecture-only"
echo  "    • Output: Markdown / Word (.docx) / PDF / HTML"
echo
echo  "  Examples:"
printf '  %s/skill %s how does src/auth/ work? deep dive, export PDF%s\n' "$C_DIM" "$SKILL_NAME" "$C_RESET"
printf '  %s/skill %s ELI5 the retry logic in lib/retry.ts%s\n'          "$C_DIM" "$SKILL_NAME" "$C_RESET"
printf '  %s/skill %s architecture overview of the payments service%s\n' "$C_DIM" "$SKILL_NAME" "$C_RESET"

# Clipboard copy if any tool is available.
if command -v pbcopy >/dev/null 2>&1; then
  printf '%s' "$PROMPT" | pbcopy && ok "example prompt copied to clipboard (pbcopy)"
elif command -v xclip >/dev/null 2>&1; then
  printf '%s' "$PROMPT" | xclip -selection clipboard && ok "example prompt copied to clipboard (xclip)"
elif command -v wl-copy >/dev/null 2>&1; then
  printf '%s' "$PROMPT" | wl-copy && ok "example prompt copied to clipboard (wl-copy)"
fi

echo
ok "Ready. Outputs will appear under: $OUTPUT_DIR/"
