#!/usr/bin/env bash
# Harness §1 — take a bare machine to a working environment, and prove it.
#
#   ./scripts/bootstrap.sh <venture>
#
# Exits 0 only if the environment is ready AND the green bar runs. A bootstrap
# that "succeeds" but leaves the green bar red has not succeeded.

. "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

VENTURE_ARG="${1:-}"
[ -n "$VENTURE_ARG" ] || die "usage: $0 <venture>"

need_cmd git
need_cmd awk
load_config "$VENTURE_ARG"

log "bootstrapping venture: $VENTURE"
log "  work repo:   $HARNESS_WORK_REPO"
log "  green bar:   $HARNESS_GREEN"
log "  budget:      ${HARNESS_BOOTSTRAP_BUDGET_MIN}m"

start=$(date +%s)

# ---------------------------------------------------------------- step 1 ----
if [ -n "$HARNESS_BOOTSTRAP" ]; then
  log "running instance bootstrap hook"
  ( cd "$HARNESS_WORK_REPO" && run_bounded "$HARNESS_BOOTSTRAP_BUDGET_MIN" \
      bash -c "$HARNESS_BOOTSTRAP" ) \
    || die "bootstrap hook failed. The fleet cannot run until this is green."
else
  warn "no HARNESS_BOOTSTRAP defined — assuming the environment is already prepared"
fi

# ---------------------------------------------------------------- step 2 ----
log "verifying the green bar"
green_start=$(date +%s)
if ( cd "$HARNESS_WORK_REPO" && run_bounded "$HARNESS_GREEN_TIMEOUT_MIN" \
       bash -c "$HARNESS_GREEN" ); then
  green_status=pass
else
  rc=$?
  green_status=fail
  [ "$rc" -ne 124 ] || green_status=timeout
fi
green_elapsed=$(( $(date +%s) - green_start ))

# ---------------------------------------------------------------- step 3 ----
elapsed=$(( $(date +%s) - start ))
mins=$(( elapsed / 60 ))

log "bootstrap finished in ${mins}m$(( elapsed % 60 ))s (green bar: ${green_status}, ${green_elapsed}s)"

if [ "$mins" -gt "$HARNESS_BOOTSTRAP_BUDGET_MIN" ]; then
  warn "bootstrap exceeded its ${HARNESS_BOOTSTRAP_BUDGET_MIN}m budget."
  warn "Every night pays this cost. Fix it before adding tasks."
fi

case "$green_status" in
  pass) log "environment ready — the fleet may be dispatched" ;;
  timeout) die "green bar timed out after ${HARNESS_GREEN_TIMEOUT_MIN}m.
  A green bar the fleet cannot afford to run is not a green bar." ;;
  *) die "green bar is RED on a freshly bootstrapped tree.
  Nothing may be dispatched. A red baseline makes every overnight verdict
  meaningless (Principle 1)." ;;
esac
