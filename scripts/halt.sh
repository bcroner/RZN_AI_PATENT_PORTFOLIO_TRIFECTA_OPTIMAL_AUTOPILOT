#!/usr/bin/env bash
# Harness §6 — stop cleanly and ask. Principle 7: a night that halts with a
# good question is a successful night.
#
#   ./scripts/halt.sh --venture <v> --task <id> --reason "<one line>" \
#                     [--detail <file>] [--candidate <n>] [--branch <name>]
#
# Appends to QUESTIONS.md, writes a HALTED verdict, and leaves the worktree
# intact for the operator. Never deletes, never guesses, never continues.

. "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

venture=""; task=""; reason=""; detail=""; candidate=""; branch=""
while [ $# -gt 0 ]; do
  case "$1" in
    --venture)   venture="$2"; shift 2 ;;
    --task)      task="$2"; shift 2 ;;
    --reason)    reason="$2"; shift 2 ;;
    --detail)    detail="$2"; shift 2 ;;
    --candidate) candidate="$2"; shift 2 ;;
    --branch)    branch="$2"; shift 2 ;;
    *) die "unknown argument: $1" ;;
  esac
done

[ -n "$venture" ] || die "--venture is required"
[ -n "$task" ]    || die "--task is required"
[ -n "$reason" ]  || die "--reason is required — a halt without a question is just a crash"

load_config "$venture"
night="$(date -u +%Y-%m-%d)"
outdir="$NIGHTS_DIR/$night/$task${candidate:+/candidate-$candidate}"
mkdir -p "$outdir"

# ------------------------------------------------------ the question queue ----
touch "$QUESTIONS_FILE"
if ! grep -q '^| # |' "$QUESTIONS_FILE" 2>/dev/null; then
  {
    echo "# Open questions — $VENTURE"
    echo
    echo "Raised by halted runs. Burned down in the cockpit hours."
    echo
    echo "| # | Raised | Task | Question | Blocking | Answer |"
    echo "|---|---|---|---|---|---|"
  } >> "$QUESTIONS_FILE"
fi
# grep -c prints 0 AND exits 1 when there are no matches, so the exit code
# must be absorbed separately or set -e kills the halt.
existing=$(grep -c '^| [0-9]' "$QUESTIONS_FILE" 2>/dev/null) || existing=0
n=$(( existing + 1 ))
printf '| %d | %s | %s | %s | yes | |\n' \
  "$n" "$night" "$task" "${reason//|/\|}" >> "$QUESTIONS_FILE"

# ------------------------------------------------------------- the verdict ----
{
  printf '{\n'
  printf '  "task_id": "%s",\n'  "$(json_escape "$task")"
  printf '  "night": "%s",\n'    "$night"
  printf '  "verdict": "HALTED",\n'
  printf '  "confidence": "high",\n'
  printf '  "why": "%s",\n'      "$(json_escape "$reason")"
  [ -z "$branch" ]    || printf '  "branch": "%s",\n'    "$(json_escape "$branch")"
  [ -z "$candidate" ] || printf '  "candidate": %s,\n'   "$candidate"
  printf '  "questions": ["%s"],\n' "$(json_escape "$reason")"
  printf '  "worktree_preserved": true,\n'
  printf '  "detail": "%s"\n' "$([ -n "$detail" ] && json_escape "$(cat "$detail" 2>/dev/null)" || echo "")"
  printf '}\n'
} > "$outdir/review.json"

log "HALTED — $task"
log "  question logged: $QUESTIONS_FILE (#$n)"
log "  verdict:         $outdir/review.json"
[ -z "$branch" ] || log "  branch preserved: $branch"
log "This is a successful night. The operator answers in the cockpit hours."
