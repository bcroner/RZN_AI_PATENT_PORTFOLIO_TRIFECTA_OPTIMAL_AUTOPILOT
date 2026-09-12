# Escape stdin as a JSON string body. Character by character on purpose:
# gsub() replacement text treats backslash and & specially, which is exactly
# the ambiguity that broke the sed version.
function esc(s,   i, c, out, bs, dq) {
  bs = sprintf("%c", 92); dq = sprintf("%c", 34); out = ""
  for (i = 1; i <= length(s); i++) {
    c = substr(s, i, 1)
    if      (c == bs)   out = out bs bs
    else if (c == dq)   out = out bs dq
    else if (c == "	") out = out bs "t"
    else if (c == "") { }
    else                out = out c
  }
  return out
}
{ lines[NR] = esc($0) }
END {
  bs = sprintf("%c", 92)
  for (i = 1; i <= NR; i++) printf "%s%s", (i > 1 ? bs "n" : ""), lines[i]
}
