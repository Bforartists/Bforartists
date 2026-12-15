#!/bin/bash
# Runs windowed round trip tests (r4_gui, r6, r7, r8): ./run_gui.sh r6_undo_buttons
# Fix round 8 windowed tests: v7_pull_twice v8_tool_msg w5_range_collapsed v3_plain_ui v4_save_layered w1_selection x3_color_section
cd /d/bfa_wt/paint-spike
# Own user resources: bpy.ops.wm.read_factory_settings (tests call it) disables the add-ons and extensions of the user config
# and deletes the wheels they installed (extensions/.local/.../site-packages, e.g. networkx of node_arrange), shared by every 5.4 build.
export BLENDER_USER_RESOURCES=${BFA_USER_RES:-D:/bfa_wt/paint-spike/tmp_join/user_res_col}      # BFA_USER_RES: another profile folder
LOGD=${BFA_LOG_DIR:-tmp_join/logs}
E=${BFA_EXE:-bfa_build_windows_Lite_x64_vc17_Release/bin/bforartists.exe}      # BFA_EXE: another exe, e.g. D:/bfa_wt/paint-spike/bin_snapshot/bforartists.exe
P=D:/bfa_wt/paint-spike/src/_misc/spikes/paint-01-image-layers/py_roundtrip
mkdir -p $LOGD
for t in "$@"; do
  timeout 1200 $E --factory-startup --enable-event-simulate --python $P/$t.py > $LOGD/$t.log 2>&1
  echo "=== $t (exit $?)"
  grep -a "^RESULT\|SUMMARY\|Traceback" $LOGD/$t.log | cut -c1-260 | head -${LINES_MAX:-150}
done
