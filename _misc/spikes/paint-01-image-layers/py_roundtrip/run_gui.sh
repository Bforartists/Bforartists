#!/bin/bash
# Runs windowed round trip tests (r4_gui, r6, r7, r8): ./run_gui.sh r6_undo_buttons
cd /d/bfa_wt/paint-spike
# Own user resources: bpy.ops.wm.read_factory_settings (tests call it) disables the add-ons and extensions of the user config
# and deletes the wheels they installed (extensions/.local/.../site-packages, e.g. networkx of node_arrange), shared by every 5.4 build.
export BLENDER_USER_RESOURCES=D:/bfa_wt/paint-spike/tmp_join/user_res_col
E=${BFA_EXE:-bfa_build_windows_Lite_x64_vc17_Release/bin/bforartists.exe}      # BFA_EXE: another exe, e.g. D:/bfa_wt/paint-spike/bin_snapshot/bforartists.exe
P=D:/bfa_wt/paint-spike/src/_misc/spikes/paint-01-image-layers/py_roundtrip
mkdir -p tmp_join/logs
for t in "$@"; do
  timeout 1200 $E --factory-startup --enable-event-simulate --python $P/$t.py > tmp_join/logs/$t.log 2>&1
  echo "=== $t (exit $?)"
  grep -a "^RESULT\|SUMMARY\|Traceback" tmp_join/logs/$t.log | cut -c1-260 | head -${LINES_MAX:-150}
done
