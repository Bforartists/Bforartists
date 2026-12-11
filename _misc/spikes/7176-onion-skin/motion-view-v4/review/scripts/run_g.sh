#!/bin/bash
# G: the v3 / v3.1 review probes against a code folder: run_g.sh <v4|patched>
cd "$(dirname "$0")"
for spec in "b9_switch walk" "b11_cube none" "b11_cases none" "p_ghost walk" "p_ghost rigify" "p_objects walk" "p_ui none" "p_log walk" "p_twoviews walk" "p_twoviews rigify" "p_range none" "s1_show_on walk" "s1_show_on rigify" "s2_refill walk" "s3_updates walk" "s4_static none" "s5_ui none" "s6_drag walk" "s6_drag rigify" "s7_undo walk" "sig_cost rigify"; do
  set -- $spec

  ./run.sh "$CODE" $1.py $2 | grep -E "^==|Traceback"
done
