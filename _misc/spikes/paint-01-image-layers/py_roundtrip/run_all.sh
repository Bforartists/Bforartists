#!/bin/bash
# Runs the headless round trip tests (r1..r5, t1,t4,t5,t5b,t6,t7) and prints PASS/FAIL lines and the summary.
# The windowed ones (r6, r7, r8) are run by run_gui.sh.
cd /d/bfa_wt/paint-spike
# Own user resources: bpy.ops.wm.read_factory_settings (tests call it) disables the add-ons and extensions of the user config
# and deletes the wheels they installed (extensions/.local/.../site-packages, e.g. networkx of node_arrange), shared by every 5.4 build.
export BLENDER_USER_RESOURCES=${BFA_USER_RES:-D:/bfa_wt/paint-spike/tmp_join/user_res_col}      # BFA_USER_RES: another profile folder (fix round 8: user_res_fix8)
LOGD=${BFA_LOG_DIR:-tmp_join/logs}
E=${BFA_EXE:-bfa_build_windows_Lite_x64_vc17_Release/bin/bforartists.exe}      # BFA_EXE: another exe, e.g. D:/bfa_wt/paint-spike/bin_snapshot/bforartists.exe
P=D:/bfa_wt/paint-spike/src/_misc/spikes/paint-01-image-layers/py_roundtrip
mkdir -p $LOGD
for t in "$@"; do
  timeout 900 $E -b --factory-startup --python $P/$t.py > $LOGD/$t.log 2>&1
  echo "=== $t (exit $?)"
  grep -a "^FAIL\|failed\|Traceback\|Error:" $LOGD/$t.log | head -20
  echo "pass lines: $(grep -ac '^PASS' $LOGD/$t.log)  fail lines: $(grep -ac '^FAIL' $LOGD/$t.log)"
done
