#!/bin/bash
# runs every headless test and prints the one-line summaries. About 5 minutes.
V1="$(cd "$(dirname "$0")/.." && pwd)"
cd "$V1"
: > tests/out/SUMMARY.txt
run() { # test, kinds...
  t=$1; shift
  for k in "$@"; do tests/run_test.sh $t $k | grep -E "^FAIL|^== |Traceback" ; done | tee -a tests/out/SUMMARY.txt
}
run t1_cache biped rigify tentacle
run t2_invalidate biped rigify tentacle
run t3_paths biped rigify
run t4_manip biped rigify
run t5_zero biped rigify
run t6_draw biped rigify tentacle
run t7_launch_flow biped rigify tentacle
# t8_hittest of v1 is replaced by t16_pick_routes (pick() and both routes)
run t11_handles biped rigify
run t12_spacing biped rigify
run t13_slip biped rigify
run t15_select biped rigify
run t16_pick_routes biped rigify
run t17_ui biped rigify
run t18_edit_ghost biped rigify
run t19_cost biped rigify
run t21_fade_auto_pick biped rigify
run t22_edit_ghost_v3 biped rigify
run t23_bugs_and_objects cube
run t24_modes biped rigify
run t25_ui_v3 biped rigify
run t26_arm_object biped rigify
run t27_show_on biped rigify
run t28_static_subjects cube biped
run t29_ui_v4 biped rigify
run t30_spin_trails cube biped rigify
run t31_hover_ghost_v4 cube biped rigify
tests/run_test.sh t20_plot_data biped >/dev/null
tests/run_test.sh t9_pictures_data biped >/dev/null
python tests/plot_paths.py
python tests/plot_v2.py
tests/run_rigs_speed.sh > tests/out/t10_all.log 2>&1
echo "--- totals" | tee -a tests/out/SUMMARY.txt
python - <<'PY' | tee -a tests/out/SUMMARY.txt
import re
n = f = 0
for line in open("tests/out/SUMMARY.txt"):
    m = re.search(r"(\d+) checks, (\d+) failed", line)
    if m: n += int(m.group(1)); f += int(m.group(2))
print("TOTAL checks:", n, " failed:", f)
PY
