#!/usr/bin/env bash
# Harness §4 — dispatch one task as N independent candidates (Principle 6),
# each in its own isolated worktree (Principle 3), each running to a
# convergence criterion rather than a clock (Principle 5).
#
#   ./scripts/dispatch.sh <venture> <task-file> [--candidates N] [--dry-run]
#
# Produces one evidence bundle per candidate (Harness §7). Merges nothing,
# deploys nothing, deletes nothing.

. "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

venture="${1:-}"; task_file="${2:-}"; shift 2 2>/dev/null || true
override_candidates=""; dry_run=0
while [ $# -gt 0 ]; do
  case "$1" in
    --candidates) override_candidates="$2"; shift 2 ;;
    --dry-run)    dry_run=1; shift ;;
    *) die "unknown argument: $1" ;;
  esac
done
[ -n "$venture" ] && [ -n "$task_file" ] || die "usage: $0 <venture> <task-file> [--candidates N] [--dry-run]"

need_cmd git; need_cmd awk
load_config "$venture"
load_task "$task_file"
[ -z "$override_candidates" ] || TASK_candidates="$override_candidates"

NIGHT="$(date -u +%Y-%m-%d)"
SLUG="$(slugify "$TASK_id")"
BUNDLE_ROOT="$NIGHTS_DIR/$NIGHT/$TASK_id"
WORKTREE_ROOT="$INSTANCE_DIR/.worktrees/$NIGHT/$TASK_id"
DRY_LIMIT="$(printf '%s' "$TASK_convergence" | sed -n 's/^dry:\([0-9][0-9]*\)$/\1/p')"
: "${DRY_LIMIT:=2}"

BASE_BRANCH="$(git -C "$HARNESS_WORK_REPO" symbolic-ref --short HEAD)"
BASE_SHA="$(git -C "$HARNESS_WORK_REPO" rev-parse HEAD)"

log "dispatch: $TASK_id — $TASK_title"
log "  venture:     $VENTURE"
log "  candidates:  $TASK_candidates"
log "  convergence: dry:$DRY_LIMIT (max $HARNESS_MAX_ROUNDS rounds)"
log "  base:        $BASE_BRANCH @ ${BASE_SHA:0:8}"
log "  acceptance:  $TASK_acceptance_COUNT criteria"
log "  max spend:   $TASK_max_spend"

if [ "$dry_run" = 1 ]; then
  log "--dry-run: task parses and is admissible; nothing dispatched"
  exit 0
fi

# Candidates must branch from a known-clean base, or no verdict means anything.
[ -z "$(git -C "$HARNESS_WORK_REPO" status --porcelain)" ] \
  || die "work repo has uncommitted changes: $HARNESS_WORK_REPO"

mkdir -p "$BUNDLE_ROOT" "$WORKTREE_ROOT"

# ------------------------------------------------------------ the prompt ----
build_prompt() {
  local bundle="$1" round="$2" feedback="$3" i j v c
  {
    echo "# Task: $TASK_title"
    echo
    echo "## Specification"
    echo "$TASK_spec"
    echo
    echo "## Acceptance criteria — every one of these must exit 0"
    i=0
    while [ "$i" -lt "$TASK_acceptance_COUNT" ]; do
      v="TASK_acceptance_$i"; echo "- \`${!v}\`"; i=$(( i + 1 ))
    done
    echo
    echo "## The green bar — must exit 0"
    echo '```'; echo "$HARNESS_GREEN"; echo '```'
    if [ "$TASK_context_COUNT" -gt 0 ]; then
      echo; echo "## Read these first"
      j=0
      while [ "$j" -lt "$TASK_context_COUNT" ]; do
        c="TASK_context_$j"; echo "- ${!c}"; j=$(( j + 1 ))
      done
    fi
    if [ -f "$CHARTER_FILE" ]; then
      echo; echo "## Charter — binding"
      echo "The venture Charter is at \`$CHARTER_FILE\`. Read it. Its"
      echo "non-negotiables (§4) and blast radius (§6) outrank this task."
    fi
    echo
    echo "## Rules"
    echo
    echo "- Work only inside this worktree. Do not push, merge, deploy, or"
    echo "  touch anything outside it."
    echo "- Do not weaken, skip, or delete a test to reach green. That is an"
    echo "  automatic kill and the night is wasted."
    echo "- If you do not know — if the spec is ambiguous in a way that changes"
    echo "  what you build, if a Charter non-negotiable blocks the path, or if"
    echo "  the same approach has failed three times — STOP and say so,"
    echo "  beginning your final message with HALT: followed by the question."
    echo "  Do not improvise. A halt with a good question is a successful night."
    echo "- Record what you tried and rejected, and why, in NOTES.md at the"
    echo "  worktree root. Documented dead ends stop tomorrow re-walking them."
    if [ -n "$feedback" ]; then
      echo; echo "## Round $round — the previous attempt failed"; echo
      echo '```'; echo "$feedback"; echo '```'
    fi
  } > "$bundle/PROMPT.md"
}

# --------------------------------------------------------- one candidate ----
run_candidate() {
  local n="$1"
  local branch="auto/$NIGHT/$SLUG/candidate-$n"
  local wt="$WORKTREE_ROOT/candidate-$n"
  local bundle="$BUNDLE_ROOT/candidate-$n"
  mkdir -p "$bundle"

  assert_not_protected "$branch"
  git -C "$HARNESS_WORK_REPO" worktree add -q -b "$branch" "$wt" "$BASE_SHA" \
    || { warn "candidate $n: could not create worktree"; return 1; }
  printf '%s\n' "$branch" > "$bundle/branch.txt"

  local round=0 dry=0 last_sha="" feedback="" outcome="" started sha green_rc
  local agent_log q i key cmd rc out all_pass elapsed spend
  started=$(date +%s)

  while [ "$round" -lt "$HARNESS_MAX_ROUNDS" ]; do
    round=$(( round + 1 ))
    log "candidate $n: round $round"
    build_prompt "$bundle" "$round" "$feedback"

    agent_log="$bundle/agent-round-$round.log"
    if ! ( cd "$wt" && run_bounded "$HARNESS_AGENT_TIMEOUT_MIN" \
             bash -c "$HARNESS_AGENT_CMD" < "$bundle/PROMPT.md" ) \
             > "$agent_log" 2>&1; then
      warn "candidate $n: agent exited non-zero in round $round"
    fi

    # The agent asked to stop. Principle 7 — a success, not a failure.
    if grep -qE '^HALT:' "$agent_log" 2>/dev/null; then
      q="$(grep -m1 -E '^HALT:' "$agent_log" | sed 's/^HALT:[[:space:]]*//')"
      outcome=halt
      "$(repo_root)/scripts/halt.sh" --venture "$VENTURE" --task "$TASK_id" \
        --candidate "$n" --branch "$branch" --reason "$q" --detail "$agent_log" || true
      break
    fi

    ( cd "$wt" && git add -A && git commit -q -m "candidate $n round $round" ) 2>/dev/null || true

    # Convergence: did this round actually change anything?
    sha="$(cd "$wt" && git rev-parse HEAD)"
    if [ "$sha" = "$last_sha" ]; then
      dry=$(( dry + 1 ))
      log "candidate $n: round produced nothing new (dry $dry/$DRY_LIMIT)"
      if [ "$dry" -ge "$DRY_LIMIT" ]; then outcome=dry; break; fi
      continue
    fi
    dry=0; last_sha="$sha"

    # The green bar.
    green_rc=0
    ( cd "$wt" && run_bounded "$HARNESS_GREEN_TIMEOUT_MIN" bash -c "$HARNESS_GREEN" ) \
      > "$bundle/green.log" 2>&1 || green_rc=$?
    printf '%s\n' "$green_rc" > "$bundle/green.rc"
    if [ "$green_rc" -ne 0 ]; then
      feedback="The green bar failed (exit $green_rc). Tail:
$(tail -40 "$bundle/green.log")"
      continue
    fi

    # Acceptance criteria — these are what the Judge will check.
    i=0; all_pass=1
    : > "$bundle/.acceptance.parts"
    while [ "$i" -lt "$TASK_acceptance_COUNT" ]; do
      key="TASK_acceptance_$i"; cmd="${!key}"; rc=0
      out="$( cd "$wt" && run_bounded "$HARNESS_GREEN_TIMEOUT_MIN" bash -c "$cmd" 2>&1 )" || rc=$?
      [ "$rc" -eq 0 ] || all_pass=0
      printf '{"criterion": "%s", "exit_code": %d, "passed": %s, "output_tail": "%s"}\n' \
        "$(json_escape "$cmd")" "$rc" "$( [ "$rc" -eq 0 ] && echo true || echo false )" \
        "$(json_escape "$(printf '%s' "$out" | tail -20)")" >> "$bundle/.acceptance.parts"
      if [ "$rc" -ne 0 ]; then
        feedback="Acceptance criterion failed: $cmd
$(printf '%s' "$out" | tail -40)"
      fi
      i=$(( i + 1 ))
    done
    { echo "["; paste -sd, - < "$bundle/.acceptance.parts"; echo "]"; } > "$bundle/acceptance.json"
    rm -f "$bundle/.acceptance.parts"

    if [ "$all_pass" = 1 ]; then outcome=green; break; fi
  done
  [ -n "$outcome" ] || outcome=exhausted

  # The evidence bundle (Harness §7).
  ( cd "$wt" && git diff "$BASE_SHA" ) > "$bundle/diff.patch" 2>/dev/null || true
  if [ -f "$wt/NOTES.md" ]; then
    cp "$wt/NOTES.md" "$bundle/NOTES.md"
  else
    printf '# Notes\n\nThe agent recorded none.\n' > "$bundle/NOTES.md"
  fi

  elapsed=$(( $(date +%s) - started )); spend="null"
  [ -z "$HARNESS_COST_HOOK" ] || spend="$( bash -c "$HARNESS_COST_HOOK" 2>/dev/null || echo null )"
  {
    printf '{\n  "candidate": %d,\n  "outcome": "%s",\n  "rounds": %d,\n' "$n" "$outcome" "$round"
    printf '  "wall_clock_min": %d,\n  "spend": %s,\n  "max_spend": "%s",\n' \
      $(( elapsed / 60 )) "$spend" "$(json_escape "$TASK_max_spend")"
    printf '  "branch": "%s",\n  "base": "%s"\n}\n' "$(json_escape "$branch")" "$BASE_SHA"
  } > "$bundle/cost.json"

  log "candidate $n: $outcome after $round round(s), $(( elapsed / 60 ))m — branch $branch"
  printf '%s\n' "$outcome" > "$bundle/outcome.txt"
}

# ------------------------------------------------------------ the fan-out ----
pids=(); running=0
for n in $(seq 1 "$TASK_candidates"); do
  run_candidate "$n" & pids+=("$!")
  running=$(( running + 1 ))
  if [ "$running" -ge "$HARNESS_MAX_PARALLEL" ]; then
    wait -n 2>/dev/null || wait
    running=$(( running - 1 ))
  fi
done
for p in "${pids[@]}"; do wait "$p" 2>/dev/null || true; done

# ------------------------------------------------------------ the handoff ----
log "all candidates complete — bundles in $BUNDLE_ROOT"
for n in $(seq 1 "$TASK_candidates"); do
  if [ -f "$BUNDLE_ROOT/candidate-$n/outcome.txt" ]; then
    log "  candidate $n: $(cat "$BUNDLE_ROOT/candidate-$n/outcome.txt")"
  fi
done

if [ -n "${HARNESS_JUDGE_CMD:-}" ]; then
  log "invoking the Judge"
  HARNESS_BUNDLE_ROOT="$BUNDLE_ROOT" bash -c "$HARNESS_JUDGE_CMD" \
    || warn "judge command failed — bundles remain for manual review"
else
  warn "no HARNESS_JUDGE_CMD configured — bundles are unjudged."
  warn "Unjudged work must not reach the operator's morning (Principle 1)."
fi

log "Nothing merged, deployed, or deleted. Branches await the morning gate."
