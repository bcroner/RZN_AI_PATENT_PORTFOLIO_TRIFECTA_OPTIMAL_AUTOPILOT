# Minimal parser for the task YAML subset documented in templates/HARNESS.md.
# Emits shell assignments; anything outside the documented schema is an error,
# so a malformed task fails loudly at dispatch rather than quietly at 3am.
#
# Supported:  key: value  |  key: |  (block scalar)  |  key:  followed by "- item"
# Emits:      TASK_<key>='value'   TASK_<key>_<n>='item'   TASK_<key>_COUNT=n

function q(s,   sq, dq, repl) {
  # Close-quote, escape via double quotes, reopen: '"'"' — no backslashes,
  # so no awk escape ambiguity and no shell surprises.
  sq = sprintf("%c", 39); dq = sprintf("%c", 34)
  repl = sq dq sq dq sq
  gsub(sq, repl, s)
  return sq s sq
}
function flush_block() {
  if (blockkey != "") { print "TASK_" blockkey "=" q(blockval); blockkey=""; blockval="" }
}
function flush_list() {
  if (listkey != "") { print "TASK_" listkey "_COUNT=" listn; listkey=""; listn=0 }
}

BEGIN { blockkey=""; blockval=""; listkey=""; listn=0 }

# Inside a block scalar: any line indented past the key belongs to it.
blockkey != "" {
  if ($0 ~ /^[ \t]+/ || $0 ~ /^[ \t]*$/) {
    line=$0; sub(/^[ \t][ \t]?/, "", line)
    blockval = (blockval == "" ? line : blockval "\n" line)
    next
  }
  flush_block()
}

/^[ \t]*#/ { next }                                     # comment
/^[ \t]*$/ { if (listkey == "") next }                  # blank

# List item
/^[ \t]+-[ \t]+/ {
  if (listkey == "") { print "PARSE_ERROR" > "/dev/stderr"; exit 1 }
  item=$0
  sub(/^[ \t]+-[ \t]+/, "", item)
  gsub(/^["']|["']$/, "", item)
  print "TASK_" listkey "_" listn "=" q(item)
  listn++
  next
}

# key: ...
/^[A-Za-z_][A-Za-z0-9_]*:/ {
  flush_list()
  key=$0; sub(/:.*$/, "", key)
  val=$0; sub(/^[A-Za-z_][A-Za-z0-9_]*:[ \t]*/, "", val)
  sub(/[ \t]+$/, "", val)

  if (val == "|" || val == "|-" || val == ">") { blockkey=key; blockval=""; next }
  if (val == "")                               { listkey=key;  listn=0;    next }
  gsub(/^["']|["']$/, "", val)
  sub(/[ \t]+#.*$/, "", val)                            # trailing comment
  print "TASK_" key "=" q(val)
  next
}

{ print "unrecognised line: " $0 > "/dev/stderr"; exit 1 }

END { flush_block(); flush_list() }
