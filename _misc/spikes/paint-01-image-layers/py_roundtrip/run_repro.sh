#!/bin/bash
# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Runs the end-to-end tests that drive the demo of try_it.py with real events: ./run_repro.sh g1_layer_chaos g2_pending_edits ...
#   g1_layer_chaos g2_pending_edits g3_paint_over_walk g4_files g5_debounce_order
# Prints the PASS / FAIL / SUMMARY lines of each test.
cd /d/bfa_wt/paint-spike
export BLENDER_USER_RESOURCES=D:/bfa_wt/paint-spike/tmp_join/user_res_col      # never the folder of try_it.bat (user_res_try)
E=${BFA_EXE:-bfa_build_windows_Lite_x64_vc17_Release/bin/bforartists.exe}      # BFA_EXE: another exe, e.g. D:/bfa_wt/paint-spike/bin_snapshot/bforartists.exe
PL=D:/bfa_wt/paint-spike/src/_misc/spikes/paint-01-image-layers
mkdir -p tmp_join/logs tmp_join/g
for t in "$@"; do
  timeout 1500 $E --factory-startup --enable-event-simulate --python $PL/try_it.py --python $PL/py_roundtrip/$t.py > tmp_join/logs/$t.log 2>&1
  echo "=== $t (exit $?)"
  grep -a "^RESULT \(PASS\|FAIL\|SUMMARY\)\|Traceback" tmp_join/logs/$t.log | cut -c1-300
done
