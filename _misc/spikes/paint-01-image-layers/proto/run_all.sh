#!/bin/bash
# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Runs every prototype test against the build of the worktree; prints the PASS/FAIL/SUMMARY lines.
cd /d/bfa_wt/paint-spike
# Own user resources: bpy.ops.wm.read_factory_settings (tests call it) disables the add-ons and extensions of the user config
# and deletes the wheels they installed (extensions/.local/.../site-packages, e.g. networkx of node_arrange), shared by every 5.4 build.
export BLENDER_USER_RESOURCES=D:/bfa_wt/paint-spike/tmp_join/user_res_col
E=bfa_build_windows_Lite_x64_vc17_Release/bin/bforartists.exe
P=D:/bfa_wt/paint-spike/src/_misc/spikes/paint-01-image-layers/proto
mkdir -p tmp/proto tmp/gpu
for fl in 0 1; do
  for t in test_panel_actions_undo test_groups test_tree_ui test_ora_drop test_review3 test_out_of_date test_flatten_vs_gpu; do
    FLOAT=$fl timeout 600 $E --factory-startup --enable-event-simulate --python $P/$t.py > tmp/proto/$t.$fl.log 2>&1
    grep -a "RESULT SUMMARY\|RESULT FAIL" tmp/proto/$t.$fl.log
  done
  for t in test_stroke_refusal test_refuse_edits test_render_refresh test_pixel_tokens test_layer_transform test_layer_gizmo test_layer_transform_tools test_layer_transform_fixes test_layer_transform_ui test_layer_selection_ops test_layer_multi_transform test_layer_color_settings test_layer_scale_mouse; do
    FLOAT=$fl timeout 600 $E --factory-startup --enable-event-simulate --python $P/$t.py > tmp/proto/$t.$fl.log 2>&1
    grep -a "RESULT SUMMARY\|RESULT FAIL" tmp/proto/$t.$fl.log
  done
  # a Python error in a draw function of the layer UI only shows in the console log
  grep -a "Traceback" tmp/proto/test_layer_transform_ui.$fl.log > /dev/null && echo "RESULT FAIL test_layer_transform_ui: Traceback in the console log" || echo "RESULT PASS test_layer_transform_ui: no Traceback in the console log"
  for t in test_save_no_addon test_merge_down test_vanilla_roundtrip; do
    FLOAT=$fl timeout 600 $E -b --factory-startup --python $P/$t.py > tmp/proto/$t.$fl.log 2>&1
    grep -a "RESULT SUMMARY\|RESULT FAIL" tmp/proto/$t.$fl.log
  done
  k=$([ $fl = 1 ] && echo float || echo byte)
  $E -b tmp/proto/ood_saved_$k.blend --factory-startup --python $P/verify_saved.py -- $k 2>&1 | grep -a "RESULT SUMMARY\|RESULT FAIL"
  for m in walk history save; do
    MODE=$m FLOAT=$fl TAG=${m}_$fl OUTDIR='D:\bfa_wt\paint-spike\tmp\proto' timeout 1800 $E --factory-startup --enable-event-simulate --python $P/test_undo_walk_mixed.py > tmp/proto/undo_$m.$fl.log 2>&1
    grep -a "undo walk, strokes" tmp/proto/undo_${m}_$fl.txt
  done
  # undo matrix: seeded random walks of layer actions, full state compared after every undo / redo (one seed each here, the
  # whole matrix is test_undo_matrix.py with WALK=OBJECT|EDIT|SCULPT|POSE|WEIGHT_PAINT|TEXTURE_PAINT|IMGPAINT, GLOBALOFF=0|1)
  FLOAT=$fl timeout 600 $E --factory-startup --enable-event-simulate --python $P/test_layer_redo_panel.py > tmp/proto/layer_redo_panel.$fl.log 2>&1
  FLOAT=$fl timeout 600 $E --factory-startup --enable-event-simulate --python $P/test_scale_exactness.py > tmp/proto/scale_exactness.$fl.log 2>&1
  grep -a "RESULT SUMMARY\|RESULT FAIL" tmp/proto/scale_exactness.$fl.log
  grep -a "RESULT SUMMARY\|RESULT FAIL" tmp/proto/layer_redo_panel.$fl.log
  for w in OBJECT EDIT SCULPT POSE; do
    WALK=$w FLOAT=$fl SEED=21 timeout 900 $E --factory-startup --enable-event-simulate --python $P/test_undo_matrix.py > tmp/proto/undo_matrix_$w.$fl.log 2>&1
    grep -a "RESULT SUMMARY\|RESULT FAIL\|RESULT MISMATCH" tmp/proto/undo_matrix_$w.$fl.log | head -8
  done
done
