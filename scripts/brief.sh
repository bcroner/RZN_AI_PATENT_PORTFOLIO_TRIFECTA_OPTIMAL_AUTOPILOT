#!/usr/bin/env bash
# Judge §6 — assemble the Morning Brief from a night's verdicts.
#
#   ./scripts/brief.sh <venture> [YYYY-MM-DD]
#
# Fifteen minutes, top to bottom. Decisions first, questions second,
# informational last — so the operator can stop reading after §1 and still
# have done the necessary work (Principle 2).

. "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

venture="${1:-}"; night="${2:-$(date -u +%Y-%m-%d)}"
[ -n "$venture" ] || die "usage: $0 <venture> [YYYY-MM-DD]"
load_config "$venture"

night_dir="$NIGHTS_DIR/$night"
[ -d "$night_dir" ] || die "no night at $night_dir"
brief="$night_dir/BRIEF.md"

# Read one scalar out of a review.json. Uses jq when present, falls back to a
# grep that handles the flat keys the Judge schema actually emits.
jget() {
  local file="$1" key="$2"
  if command -v jq >/dev/null 2>&1; then
    jq -r --arg k "$key" '.[$k] // empty' "$file" 2>/dev/null
  else
    sed -n "s/.*\"$key\"[[:space:]]*:[[:space:]]*\"\([^\"]*\)\".*/\1/p" "$file" | head -1
  fi
}

decide=""; answer=""; clean=""; n_decide=0; n_answer=0
spend_total=0; spend_known=0

while IFS= read -r review; do
  [ -f "$review" ] || continue
  task="$(basename "$(dirname "$review")")"
  case "$task" in candidate-*) task="$(basename "$(dirname "$(dirname "$review")")")" ;; esac
  verdict="$(jget "$review" verdict)"; [ -n "$verdict" ] || verdict=UNJUDGED
  why="$(jget "$review" why)"
  branch="$(jget "$review" branch)"
  gate="$(jget "$review" requires_operator_gate)"

  case "$verdict" in
    SHIP)
      n_decide=$(( n_decide + 1 ))
      decide+="$n_decide. **$task** — SHIP. ${why:-no reason recorded}"
      [ -z "$gate" ] || decide+=" Needs gate: $gate."
      [ -z "$branch" ] || decide+=" → \`$branch\`"
      decide+=$'\n'
      ;;
    REVISE)
      n_decide=$(( n_decide + 1 ))
      decide+="$n_decide. **$task** — REVISE. ${why:-no reason recorded} → re-dispatch with the findings attached?"$'\n'
      ;;
    KILL)
      n_decide=$(( n_decide + 1 ))
      decide+="$n_decide. **$task** — KILL. ${why:-no reason recorded} → re-specify in the cockpit hours."$'\n'
      ;;
    HALTED)
      n_answer=$(( n_answer + 1 ))
      answer+="- **$task** — ${why:-question not recorded}"$'\n'
      ;;
    *)
      clean+="- $task — $verdict"$'\n'
      ;;
  esac
done < <(find "$night_dir" -name review.json 2>/dev/null | sort)

# Bundles that produced an outcome but never received a verdict. These must be
# surfaced, never silently dropped — unreported work reads as "nothing happened"
# when in fact a night ran unjudged (Principle 1).
unjudged=""; n_unjudged=0
while IFS= read -r oc; do
  d="$(dirname "$oc")"
  # A candidate is judged either directly (a halt writes its own review.json)
  # or by its task-level verdict, which is where judge.sh writes.
  if [ -f "$d/review.json" ] || [ -f "$(dirname "$d")/review.json" ]; then continue; fi
  n_unjudged=$(( n_unjudged + 1 ))
  unjudged+="- $(basename "$(dirname "$d")")/$(basename "$d") — ran to '$(cat "$oc")', no verdict"$'
'
done < <(find "$night_dir" -name outcome.txt 2>/dev/null | sort)

while IFS= read -r cost; do
  s="$(jget "$cost" spend)"
  case "$s" in ''|null) ;; *) spend_total=$(( spend_total + ${s%%.*} )); spend_known=1 ;; esac
done < <(find "$night_dir" -name cost.json 2>/dev/null)

{
  echo "# Morning Brief — $night"
  echo
  echo "_Venture: ${VENTURE}_"
  echo
  echo "## Decide ($n_decide item$( [ "$n_decide" = 1 ] || echo s ))"
  echo
  if [ -n "$decide" ]; then printf '%s' "$decide"; else echo "_Nothing awaiting a decision._"; fi
  echo
  echo "## Answer ($n_answer question$( [ "$n_answer" = 1 ] || echo s ))"
  echo
  if [ -n "$answer" ]; then
    printf '%s' "$answer"
    echo
    echo "Full queue: [QUESTIONS.md](../../QUESTIONS.md)"
  else
    echo "_No halts. The fleet was never stuck._"
  fi
  echo
  if [ "$n_unjudged" -gt 0 ]; then
    echo "## Unjudged — NOT safe to act on ($n_unjudged)"
    echo
    echo "These ran but no Judge rendered a verdict. Do not ship them on the"
    echo "strength of a green bar alone; configure HARNESS_JUDGE_CMD."
    echo
    printf '%s' "$unjudged"
    echo
  fi
  echo "## Ran clean, no action"
  echo
  if [ -n "$clean" ]; then printf '%s' "$clean"; else echo "_None._"; fi
  echo
  echo "## Spend"
  echo
  if [ "$spend_known" = 1 ]; then
    echo "$spend_total across the night."
  else
    echo "_Not instrumented — set HARNESS_COST_HOOK in harness.config.sh._"
  fi
} > "$brief"

log "brief written: $brief"
log "  $n_decide decision(s), $n_answer question(s)"
[ "$n_decide" -le 7 ] || warn "more than 7 decisions — the 15-minute read is at risk.
  Either the Judge is too permissive, or the night dispatched too many tasks."
