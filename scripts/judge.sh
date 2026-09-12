#!/usr/bin/env bash
# Leg 3 — the Judge. Stands between the night's output and the operator's
# morning. Default posture toward any candidate is rejection; a candidate must
# earn its way out of that.
#
#   ./scripts/judge.sh <venture> [--night YYYY-MM-DD] [--task <id>]
#
# Invoked automatically by dispatch.sh when HARNESS_JUDGE_CMD is set, which
# passes HARNESS_BUNDLE_ROOT in the environment.
#
# Writes review.json per candidate and VERDICT.md per task. Merges nothing.

. "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

venture="${1:-}"; shift 2>/dev/null || true
night=""; only_task=""
while [ $# -gt 0 ]; do
  case "$1" in
    --night) night="$2"; shift 2 ;;
    --task)  only_task="$2"; shift 2 ;;
    *) die "unknown argument: $1" ;;
  esac
done
[ -n "$venture" ] || die "usage: $0 <venture> [--night YYYY-MM-DD] [--task <id>]"
: "${night:=$(date -u +%Y-%m-%d)}"

load_config "$venture"
: "${HARNESS_REVIEWER_CMD:=$HARNESS_AGENT_CMD}"
: "${HARNESS_LENSES_BLOCKING:=correctness security data-integrity reversibility fit}"
: "${HARNESS_LENSES_ADVISORY:=simplicity cost}"
: "${HARNESS_PANEL_SIZE:=3}"
: "${HARNESS_MAX_DIFF_LINES:=2000}"
: "${HARNESS_FORBIDDEN_PATHS:=}"
: "${HARNESS_JUDGE_RERUN_GREEN:=1}"
: "${HARNESS_ALLOW_TEST_DELETIONS:=0}"
: "${HARNESS_REVIEWER_TIMEOUT_MIN:=20}"

ROOT="$(repo_root)"
SECRETS="$ROOT/scripts/lib/secret_patterns.txt"
TESTPATHS="$ROOT/scripts/lib/test_paths.txt"
strip_comments() { grep -vE '^[[:space:]]*(#|$)' "$1"; }

# The question each lens asks. Blocking lenses can kill; advisory cannot.
lens_question() {
  case "$1" in
    correctness)    echo "Under what concrete input or state does this produce a wrong result, crash, or hang?" ;;
    security)       echo "How would an attacker abuse this change? Consider injection, authz, secrets, and untrusted input." ;;
    data-integrity) echo "What data does this corrupt or lose if it fails halfway through?" ;;
    reversibility)  echo "If this is wrong in production, how do we get back? What is irreversible about it?" ;;
    fit)            echo "Does this actually serve the Charter thesis, or does it merely satisfy the acceptance criteria while missing the point?" ;;
    simplicity)     echo "What here is unnecessary? What already existed in the codebase and was rebuilt?" ;;
    cost)           echo "What does this cost to run at 100x current volume?" ;;
    *)              echo "What is wrong with this change when viewed through the lens of $1?" ;;
  esac
}

# ------------------------------------------------------------- GATE 1 -------
# Mechanical admissibility. No model judgment. Sets GATE1_REASON on failure.
gate1() {
  local b="$1"
  GATE1_REASON=""

  local f
  for f in branch.txt diff.patch cost.json outcome.txt; do
    [ -f "$b/$f" ] || { GATE1_REASON="evidence bundle incomplete: missing $f"; return 1; }
  done

  local outcome; outcome="$(cat "$b/outcome.txt")"
  case "$outcome" in
    green) ;;
    halt)  GATE1_REASON="run halted with a question; not a candidate"; return 1 ;;
    *)     GATE1_REASON="run ended '$outcome' without reaching green"; return 1 ;;
  esac

  [ -f "$b/green.rc" ] || { GATE1_REASON="no green bar result recorded"; return 1; }
  local rc; rc="$(cat "$b/green.rc")"
  [ "$rc" = "0" ] || { GATE1_REASON="green bar exited $rc"; return 1; }

  [ -f "$b/acceptance.json" ] || { GATE1_REASON="no acceptance results recorded"; return 1; }
  if grep -q '"passed": false' "$b/acceptance.json"; then
    GATE1_REASON="one or more acceptance criteria failed"; return 1
  fi

  # An empty diff is not a candidate.
  [ -s "$b/diff.patch" ] || { GATE1_REASON="diff is empty; nothing was built"; return 1; }

  # Secrets. Only added lines matter.
  local added; added="$(grep '^+' "$b/diff.patch" 2>/dev/null || true)"
  if [ -n "$added" ] && printf '%s' "$added" | grep -qE -f <(strip_comments "$SECRETS"); then
    GATE1_REASON="a secret, credential, or key appears in the diff"; return 1
  fi

  # Blast radius (Charter §6).
  local changed; changed="$(grep -E '^\+\+\+ b/' "$b/diff.patch" | sed 's|^+++ b/||' || true)"
  if [ -n "$HARNESS_FORBIDDEN_PATHS" ]; then
    local pat
    for pat in $HARNESS_FORBIDDEN_PATHS; do
      if printf '%s\n' "$changed" | grep -q -- "$pat"; then
        GATE1_REASON="diff touches a forbidden path ($pat)"; return 1
      fi
    done
  fi

  # Test weakening: deletions inside test files (Judge §5).
  local test_files removed_in_tests
  test_files=""
  if [ "${HARNESS_ALLOW_TEST_DELETIONS:-0}" != "1" ]; then
  test_files="$(printf '%s\n' "$changed" | grep -E -f <(strip_comments "$TESTPATHS") || true)"
  fi
  if [ -n "$test_files" ]; then
    removed_in_tests="$(awk '
      /^\+\+\+ b\// { file = substr($0, 7); intest = 0 }
      { if (file != "" && match(file, /test|spec/)) intest = 1; else intest = 0 }
      /^-[^-]/ { if (intest) n++ }
      END { print n + 0 }' "$b/diff.patch")"
    if [ "${removed_in_tests:-0}" -gt 0 ]; then
      GATE1_REASON="removes $removed_in_tests line(s) from test files; tests may have been weakened to reach green"
      return 1
    fi
  fi

  # Diff size, unless the agent argued for not splitting.
  local lines; lines="$(grep -c '^[+-][^+-]' "$b/diff.patch" 2>/dev/null)" || lines=0
  if [ "$lines" -gt "$HARNESS_MAX_DIFF_LINES" ]; then
    if ! grep -qi 'split' "$b/NOTES.md" 2>/dev/null; then
      GATE1_REASON="diff is $lines lines (ceiling $HARNESS_MAX_DIFF_LINES) with no split rationale in NOTES.md"
      return 1
    fi
  fi

  # Flake check: an independent green-bar run. A green bar that only passes
  # sometimes is a Harness P0, never a candidate to ship.
  if [ "$HARNESS_JUDGE_RERUN_GREEN" = "1" ]; then
    local wt; wt="$(sed -n '1p' "$b/branch.txt")"
    local wtdir; wtdir="$(git -C "$HARNESS_WORK_REPO" worktree list --porcelain 2>/dev/null \
      | grep -B2 "branch refs/heads/$wt" | sed -n 's|^worktree ||p' | head -1)"
    if [ -n "$wtdir" ] && [ -d "$wtdir" ]; then
      if ! ( cd "$wtdir" && run_bounded "$HARNESS_GREEN_TIMEOUT_MIN" bash -c "$HARNESS_GREEN" ) \
           > "$b/green-rerun.log" 2>&1; then
        GATE1_REASON="green bar passed during the run but failed on an independent re-run (flake)"
        return 1
      fi
    fi
  fi

  return 0
}

# ------------------------------------------------------------- GATE 2 -------
# Adversarial review. One reviewer per lens, each told to refute rather than
# appreciate, none seeing another's verdict. Uncertainty counts as refutation.
# Lenses run concurrently: serially they dominate the night's wall clock.
#
# Sets: LENS_REFUTED (blocking lenses that refuted)
#       BLOCKING_JSON / ADVISORY_JSON (JSON array bodies)

build_review_prompt() {
  local b="$1" lens="$2" question="$3"
  echo "# Adversarial review - the $lens lens"
  echo
  echo "You are reviewing a code change produced overnight by an autonomous agent."
  echo "Your job is to REFUTE it, not to appreciate it. Assume it is wrong and"
  echo "look for the reason. If you are uncertain, that counts as refuted."
  echo
  echo "## The question you are asking"
  echo
  echo "$question"
  echo
  echo "## The task the change was meant to accomplish"
  echo
  sed -n '1,60p' "$b/PROMPT.md" 2>/dev/null
  echo
  echo "## What the agent recorded"
  echo
  sed -n '1,60p' "$b/NOTES.md" 2>/dev/null
  echo
  echo "## The change"
  echo
  echo '```diff'
  sed -n '1,1200p' "$b/diff.patch"
  echo '```'
  echo
  echo "## Required output format - exactly these lines, nothing else"
  echo
  echo "VERDICT: REFUTED or UPHELD"
  echo "FINDING: one line naming the specific defect, or 'none' if upheld"
  echo "EVIDENCE: the file and line, or the concrete input that breaks it"
  echo
  echo "A claim in the agent notes is not evidence. If the bundle does not"
  echo "demonstrate it, treat it as false."
}

# One lens, run in the background. Writes its result file and nothing else.
review_one() {
  local b="$1" lens="$2" prompt="$3"
  local votes=0 refuted=0 finding="" evidence="" out v total="${HARNESS_PANEL_VOTES:-1}"

  while [ "$votes" -lt "$total" ]; do
    votes=$(( votes + 1 ))
    out="$( run_bounded "$HARNESS_REVIEWER_TIMEOUT_MIN"               bash -c "$HARNESS_REVIEWER_CMD" < "$prompt" 2>/dev/null )" || out=""
    v="$(printf '%s' "$out" | grep -m1 -E '^VERDICT:' | sed 's/^VERDICT:[[:space:]]*//' | tr -d '
')"
    case "$v" in
      UPHELD|upheld) ;;
      *)
        # REFUTED, unparseable, empty, or the reviewer died. All count as
        # refuted - a review that did not happen is not a pass.
        refuted=$(( refuted + 1 ))
        [ -n "$finding" ] || finding="$(printf '%s' "$out" | grep -m1 -E '^FINDING:'           | sed 's/^FINDING:[[:space:]]*//' | tr -d '
')"
        [ -n "$evidence" ] || evidence="$(printf '%s' "$out" | grep -m1 -E '^EVIDENCE:'           | sed 's/^EVIDENCE:[[:space:]]*//' | tr -d '
')"
        [ -n "$finding" ] || finding="reviewer produced no parseable verdict"
        ;;
    esac
  done

  {
    if [ $(( refuted * 2 )) -ge "$votes" ] && [ "$refuted" -gt 0 ]; then
      echo "REFUTED=1"
    else
      echo "REFUTED=0"
    fi
    echo "VOTES=$refuted/$votes"
    echo "FINDING=${finding:-unspecified}"
    echo "EVIDENCE=${evidence:-none given}"
  } > "$b/.lens-$lens.result"
}

gate2() {
  local b="$1" task="$2"
  LENS_REFUTED=""; BLOCKING_JSON=""; ADVISORY_JSON=""
  local lens question prompt rf finding evidence votes entry
  local pids=() running=0 cap="${HARNESS_MAX_REVIEWERS:-4}"

  rm -f "$b"/.lens-*.result

  for lens in $HARNESS_LENSES_BLOCKING $HARNESS_LENSES_ADVISORY; do
    question="$(lens_question "$lens")"
    prompt="$b/review-$lens.prompt.md"
    build_review_prompt "$b" "$lens" "$question" > "$prompt"
    review_one "$b" "$lens" "$prompt" &
    pids+=("$!"); running=$(( running + 1 ))
    if [ "$running" -ge "$cap" ]; then wait -n 2>/dev/null || wait; running=$(( running - 1 )); fi
  done
  for p in "${pids[@]}"; do wait "$p" 2>/dev/null || true; done

  for lens in $HARNESS_LENSES_BLOCKING $HARNESS_LENSES_ADVISORY; do
    rf="$b/.lens-$lens.result"
    if [ ! -f "$rf" ]; then
      # A lens that produced no result was not reviewed. Not a pass.
      finding="reviewer for the $lens lens produced no result"; evidence="none"; votes="1/1"
    else
      grep -q '^REFUTED=1' "$rf" || continue
      finding="$(sed -n 's/^FINDING=//p' "$rf" | head -1)"
      evidence="$(sed -n 's/^EVIDENCE=//p' "$rf" | head -1)"
      votes="$(sed -n 's/^VOTES=//p' "$rf" | head -1)"
    fi
    entry="$(printf '{"lens": "%s", "finding": "%s", "evidence": "%s", "votes": "%s"}'       "$lens" "$(json_escape "$finding")" "$(json_escape "$evidence")" "$votes")"
    if printf '%s' "$HARNESS_LENSES_BLOCKING" | grep -qw -- "$lens"; then
      LENS_REFUTED="$LENS_REFUTED $lens"
      BLOCKING_JSON="${BLOCKING_JSON:+$BLOCKING_JSON,}$entry"
    else
      ADVISORY_JSON="${ADVISORY_JSON:+$ADVISORY_JSON,}$entry"
    fi
  done
  LENS_REFUTED="$(printf '%s' "$LENS_REFUTED" | sed 's/^ //')"
  rm -f "$b"/.lens-*.result
}

# ------------------------------------------------------------- GATE 3 -------
# Selection among survivors. Rank, nominate, graft, preserve.
judge_task() {
  local task_dir="$1" task; task="$(basename "$task_dir")"
  local cands=() survivors=() c n

  for c in "$task_dir"/candidate-*; do [ -d "$c" ] && cands+=("$c"); done
  [ "${#cands[@]}" -gt 0 ] || { warn "no candidates under $task_dir"; return 0; }

  log "judging $task (${#cands[@]} candidate(s))"

  local cand_json="" winner="" winner_dir="" best_score=""
  for c in "${cands[@]}"; do
    n="$(basename "$c" | sed 's/^candidate-//')"

    if ! gate1 "$c"; then
      log "  candidate $n: INADMISSIBLE — $GATE1_REASON"
      printf '{\n  "candidate": %s,\n  "admissible": false,\n  "reason": "%s"\n}\n' \
        "$n" "$(json_escape "$GATE1_REASON")" > "$c/judgment.json"
      cand_json="${cand_json:+$cand_json,}$(printf '{"candidate": %s, "admissible": false, "reason": "%s"}' \
        "$n" "$(json_escape "$GATE1_REASON")")"
      continue
    fi

    log "  candidate $n: admissible — running the panel"
    gate2 "$c" "$task"

    local diff_lines rounds score
    diff_lines="$(grep -c '^[+-][^+-]' "$c/diff.patch" 2>/dev/null)" || diff_lines=0
    rounds="$(sed -n 's/.*"rounds"[[:space:]]*:[[:space:]]*\([0-9]*\).*/\1/p' "$c/cost.json" | head -1)"
    : "${rounds:=99}"
    # Lower is better: blocking findings dominate, then diff size, then rounds.
    local n_block=0; [ -z "$LENS_REFUTED" ] || n_block="$(printf '%s' "$LENS_REFUTED" | wc -w)"
    score=$(( n_block * 1000000 + diff_lines * 10 + rounds ))

    {
      printf '{\n  "candidate": %s,\n  "admissible": true,\n' "$n"
      printf '  "blocking": [%s],\n  "advisory": [%s],\n' "$BLOCKING_JSON" "$ADVISORY_JSON"
      printf '  "refuted_lenses": "%s",\n  "diff_lines": %s,\n  "rounds": %s,\n  "score": %s\n}\n' \
        "$LENS_REFUTED" "$diff_lines" "$rounds" "$score"
    } > "$c/judgment.json"

    if [ -z "$LENS_REFUTED" ]; then
      survivors+=("$c")
      if [ -z "$best_score" ] || [ "$score" -lt "$best_score" ]; then
        best_score="$score"; winner="$n"; winner_dir="$c"
      fi
      log "  candidate $n: survived the panel (score $score)"
    else
      log "  candidate $n: refuted by [$LENS_REFUTED]"
    fi
    cand_json="${cand_json:+$cand_json,}$(printf '{"candidate": %s, "admissible": true, "refuted": "%s", "score": %s}' \
      "$n" "$LENS_REFUTED" "$score")"
  done

  # ---- the verdict --------------------------------------------------------
  local verdict why graft="" blocking="[]"
  if [ -n "$winner" ]; then
    verdict=SHIP
    why="Candidate $winner survived every blocking lens with $(grep -c '^[+-][^+-]' "$winner_dir/diff.patch" 2>/dev/null || echo 0) changed lines."
    blocking="[]"
    # Graft: name what a runner-up did better, so it is not simply lost.
    for c in "${survivors[@]}"; do
      [ "$c" != "$winner_dir" ] || continue
      local rn; rn="$(basename "$c" | sed 's/^candidate-//')"
      graft="${graft:+$graft,}$(printf '{"candidate": %s, "what": "alternative approach survived review", "why": "compare before discarding"}' "$rn")"
    done
  else
    local any_admissible=0
    for c in "${cands[@]}"; do
      grep -q '"admissible": true' "$c/judgment.json" 2>/dev/null && any_admissible=1
    done
    if [ "$any_admissible" = 1 ]; then
      verdict=REVISE
      why="Every candidate was admissible but refuted on a blocking lens. The direction is sound; the named defects are not."
      blocking="$(for c in "${cands[@]}"; do
        sed -n 's/.*"blocking": \(\[.*\]\),.*/\1/p' "$c/judgment.json" 2>/dev/null
      done | grep -v '^\[\]$' | head -1)"
      : "${blocking:=[]}"
    else
      verdict=KILL
      why="No candidate was admissible. $(sed -n 's/.*"reason": "\(.*\)".*/\1/p' "${cands[0]}/judgment.json" 2>/dev/null | head -1)"
    fi
  fi

  {
    printf '{\n  "task_id": "%s",\n  "night": "%s",\n' "$(json_escape "$task")" "$night"
    printf '  "verdict": "%s",\n  "confidence": "%s",\n' "$verdict" \
      "$( [ "$verdict" = SHIP ] && echo high || echo medium )"
    if [ -n "$winner" ]; then
      printf '  "winner": {"candidate": %s, "branch": "%s"},\n' \
        "$winner" "$(json_escape "$(cat "$winner_dir/branch.txt" 2>/dev/null)")"
      printf '  "branch": "%s",\n' "$(json_escape "$(cat "$winner_dir/branch.txt" 2>/dev/null)")"
    fi
    printf '  "why": "%s",\n' "$(json_escape "$why")"
    printf '  "blocking": %s,\n' "$blocking"
    printf '  "graft_from_runners_up": [%s],\n' "$graft"
    printf '  "candidates": [%s],\n' "$cand_json"
    printf '  "requires_operator_gate": "%s"\n' \
      "$( [ "$verdict" = SHIP ] && echo "merge to $( git -C "$HARNESS_WORK_REPO" symbolic-ref --short HEAD 2>/dev/null || echo main )" || echo "" )"
    printf '}\n'
  } > "$task_dir/review.json"

  {
    echo "# Verdict — $task"
    echo
    echo "**$verdict** — $why"
    echo
    [ -z "$winner" ] || echo "Winner: candidate $winner — \`$(cat "$winner_dir/branch.txt")\`"
    echo
    echo "| Candidate | Admissible | Refuted by | Score |"
    echo "|---|---|---|---|"
    for c in "${cands[@]}"; do
      local cn; cn="$(basename "$c" | sed 's/^candidate-//')"
      if grep -q '"admissible": false' "$c/judgment.json" 2>/dev/null; then
        echo "| $cn | no | $(sed -n 's/.*"reason": "\(.*\)".*/\1/p' "$c/judgment.json" | head -1) | — |"
      else
        echo "| $cn | yes | $(sed -n 's/.*"refuted_lenses": "\(.*\)",.*/\1/p' "$c/judgment.json" | head -1) | $(sed -n 's/.*"score": \([0-9]*\).*/\1/p' "$c/judgment.json" | head -1) |"
      fi
    done
  } > "$task_dir/VERDICT.md"

  log "  verdict: $verdict${winner:+ (candidate $winner)}"
}

# --------------------------------------------------------------- driver -----
night_dir="$NIGHTS_DIR/$night"
if [ -n "${HARNESS_BUNDLE_ROOT:-}" ] && [ -d "$HARNESS_BUNDLE_ROOT" ]; then
  judge_task "$HARNESS_BUNDLE_ROOT"
else
  [ -d "$night_dir" ] || die "no night at $night_dir"
  found=0
  for td in "$night_dir"/*; do
    [ -d "$td" ] || continue
    [ -z "$only_task" ] || [ "$(basename "$td")" = "$only_task" ] || continue
    ls "$td"/candidate-* >/dev/null 2>&1 || continue
    judge_task "$td"; found=1
  done
  [ "$found" = 1 ] || warn "no judgeable tasks found under $night_dir"
fi

log "judging complete. Nothing merged — the winner awaits the morning gate."
