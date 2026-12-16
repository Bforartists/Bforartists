#!/bin/bash
# runs r4_expr_one.py once per expression and program; results/r4_expr.jsonl, logs/r4_<prog>.log
cd "$(dirname "$0")"
OUTW="$RIG_WORK/7179_arm_noscript/review/results/r4_expr.jsonl"
rm -f results/r4_expr.jsonl logs/r4_bfa.log logs/r4_blender.log
while IFS='|' read -r expr v; do
  [ -z "$expr" ] && continue
  for p in bfa blender; do
    echo "=== $expr (v=$v)" >> logs/r4_$p.log
    ./run.sh $p - scripts/r4_expr_one.py "$OUTW" "$expr" "$v" >> logs/r4_$p.log 2>&1
  done
done <<'LIST'
v ** 2|0.3
v % 0.25|0.3
v // 0.25|0.3
2 ** v|0.3
v ^ 2|0.3
v[0]|0.3
v.x|0.3
self.location.x|0.3
math.sin(v)|0.3
(lambda: 1)()|0.3
noise.random()|0.3
max(v, 0.5)|0.3
min(v, 0.5)|0.3
max(v)|0.3
v == 0.3|0.3
v == 0.5|0.5
clamp(1 - abs(v - 1))|0.5
pow(v, 2)|0.3
LIST
