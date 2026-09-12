#!/usr/bin/env bash
# Shared library for the Optimal Autopilot harness.
# Sourced by every script in scripts/. Not executable on its own.

set -o errexit -o nounset -o pipefail

# ---------------------------------------------------------------- output ----

_ts()   { date -u +%Y-%m-%dT%H:%M:%SZ; }
log()   { printf '%s  %s\n'        "$(_ts)" "$*" >&2; }
warn()  { printf '%s  WARN  %s\n'  "$(_ts)" "$*" >&2; }
die()   { printf '%s  FATAL %s\n'  "$(_ts)" "$*" >&2; exit 1; }

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || die "required command not found: $1"
}

# --------------------------------------------------------------- helpers ----

# Escape a string for embedding in a JSON string literal.
json_escape() {
  printf '%s' "$1" | awk -f "$(repo_root)/scripts/lib/json_escape.awk"
}

slugify() {
  printf '%s' "$1" | tr '[:upper:]' '[:lower:]' \
    | sed -e 's/[^a-z0-9]\+/-/g' -e 's/^-//' -e 's/-$//'
}

# Absolute path to the repository root, regardless of caller's cwd.
repo_root() {
  cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd
}

# ---------------------------------------------------------------- config ----

# Load an instance's harness config, then apply defaults for anything unset.
# Usage: load_config <venture>
load_config() {
  local venture="${1:?venture name required}"
  local root; root="$(repo_root)"

  VENTURE="$venture"
  INSTANCE_DIR="$root/instances/$venture"
  [ -d "$INSTANCE_DIR" ] || die "no such venture: $venture (expected $INSTANCE_DIR)"

  local cfg="$INSTANCE_DIR/harness.config.sh"
  [ -f "$cfg" ] || die "missing harness config: $cfg
  Create it from templates/harness.config.sh.template"
  # shellcheck disable=SC1090
  . "$cfg"

  : "${HARNESS_BOOTSTRAP:=}"
  : "${HARNESS_GREEN:?HARNESS_GREEN must be set in harness.config.sh — the single green-bar command}"
  : "${HARNESS_AGENT_CMD:=claude -p}"
  : "${HARNESS_WORK_REPO:?HARNESS_WORK_REPO must be set — absolute path to the venture code repository}"
  : "${HARNESS_PROTECTED_BRANCHES:=main master production release}"
  : "${HARNESS_BOOTSTRAP_BUDGET_MIN:=10}"
  : "${HARNESS_GREEN_TIMEOUT_MIN:=30}"
  : "${HARNESS_AGENT_TIMEOUT_MIN:=90}"
  : "${HARNESS_MAX_ROUNDS:=12}"
  : "${HARNESS_MAX_PARALLEL:=3}"
  : "${HARNESS_COST_HOOK:=}"

  [ -d "$HARNESS_WORK_REPO/.git" ] \
    || die "HARNESS_WORK_REPO is not a git repository: $HARNESS_WORK_REPO"

  TASKS_DIR="$INSTANCE_DIR/tasks"
  NIGHTS_DIR="$INSTANCE_DIR/nights"
  QUESTIONS_FILE="$INSTANCE_DIR/QUESTIONS.md"
  CHARTER_FILE="$INSTANCE_DIR/CHARTER.md"
  export VENTURE INSTANCE_DIR TASKS_DIR NIGHTS_DIR QUESTIONS_FILE CHARTER_FILE
}

# ----------------------------------------------------------------- tasks ----

# Parse a task YAML into shell variables prefixed TASK_.
# Usage: load_task <path-to-task.yml>
load_task() {
  local file="${1:?task file required}"
  [ -f "$file" ] || die "no such task file: $file"
  local root; root="$(repo_root)"
  local parsed
  parsed="$(awk -f "$root/scripts/lib/parse_task.awk" "$file")" \
    || die "could not parse task file: $file"
  eval "$parsed"

  [ -n "${TASK_id:-}" ]          || die "task is missing required field: id"
  [ -n "${TASK_title:-}" ]       || die "task is missing required field: title"
  [ -n "${TASK_eligibility:-}" ] || die "task is missing required field: eligibility"
  [ -n "${TASK_spec:-}" ]        || die "task is missing required field: spec"
  [ -n "${TASK_max_spend:-}" ]   || die "task is missing required field: max_spend"
  : "${TASK_candidates:=3}"
  : "${TASK_convergence:=dry:2}"
  : "${TASK_acceptance_COUNT:=0}"
  : "${TASK_context_COUNT:=0}"

  # Principle 7 / Charter §7: only machine-checkable work runs unattended.
  [ "$TASK_eligibility" = "autopilot" ] \
    || die "task $TASK_id is eligibility='$TASK_eligibility'.
  Only autopilot-eligible work may be dispatched. Cockpit-required work belongs
  in the two hours, not the night."

  [ "$TASK_acceptance_COUNT" -gt 0 ] \
    || die "task $TASK_id declares no acceptance criteria.
  A candidate with nothing to prove cannot be judged (Principle 1)."
}

# ------------------------------------------------------------- guardrails ----

# Refuse to operate on a protected branch (Charter §6 / Principle 3).
assert_not_protected() {
  local branch="${1:?}"
  local p
  for p in $HARNESS_PROTECTED_BRANCHES; do
    [ "$branch" != "$p" ] || die "refusing to operate directly on protected branch '$branch'.
  Overnight work lands on isolated branches and waits for the morning gate."
  done
}

# Run a command with a wall-clock ceiling. Returns the command's exit code,
# or 124 on timeout. Falls back to plain execution where timeout(1) is absent.
run_bounded() {
  local minutes="${1:?}"; shift
  if command -v timeout >/dev/null 2>&1; then
    timeout --signal=TERM --kill-after=30s "${minutes}m" "$@"
  else
    warn "timeout(1) unavailable — running without a wall-clock ceiling"
    "$@"
  fi
}
