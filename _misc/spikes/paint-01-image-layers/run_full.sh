#!/bin/bash
# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 14 (Part E): the FULL tier, for before a review or a PR. Everything that is not in run_quick.sh and still earns its time. Target:
# under 45 minutes. One command:  bash run_full.sh     (exit code 0 = all green; one line per script and a TOTAL line)
# y1_viewport_vs_screenshot is back (fix round 9, item 9): it samples the screenshot at the pixel centres of the pulled layer, so a camera frame that does
# not land on whole pixels of the window (403.5 x 226.7 at this window size, 302 x 170 on 12 December) no longer shifts the comparison.
# What changed against the old full run (the reasons are in FINDINGS.md, Round 14, Part E):
#  - byte AND float only where the pixel maths depends on the type (flatten, resample / Apply, colour, ORA, undo snapshots);
#  - one undo matrix seed per mode and undo setting (seeds of the old matrix: 41 - 57);
#  - the reviewer scratch runs (tmp_review5 - 8, tmp_fix8/rev*) are not run any more: every finding has a permanent test;
#  - r4_gui and the scripts that print no summary or fail by design are not run. v5_blend_reload runs HEADLESS (-b) as a PASS / FAIL script (windowed it never
#    ends: it does not quit Blender, which was the old 1200 s timeout).
source "$(dirname "$0")/lib_run.sh"
export BFA_LOG_DIR=${BFA_LOG_DIR:-tmp_r14b/out/full}
LOGD=$BFA_LOG_DIR; mkdir -p "$LOGD"
P=$PL/proto
R=$PL/py_roundtrip
# ---- proto, both pixel types (pixel maths)
for fl in 0 1; do
  k=$([ $fl = 1 ] && echo float || echo byte)
  for t in test_flatten_vs_gpu test_layer_transform test_layer_multi_transform test_global_scale_skew test_layer_color_settings test_ora_drop test_panel_actions_undo test_fix8_color test_merge_down; do
    # test_layer_multi_transform has no float run (79 s): its values / undo / cage checks do not depend on the type, the float resample of several layers is in
    # test_global_scale_skew_float (three layers, Global scale, bake) and test_layer_transform_float (Auto Apply)
    [ "$t" = test_layer_multi_transform ] && [ $fl = 1 ] && continue
    case $t in test_merge_down) kind=bg;; *) kind=win;; esac
    run_one ${t}_$k $kind $P/$t.py FLOAT=$fl
  done
  run_one test_flatten_vs_gpu_shear_$k win $P/test_flatten_vs_gpu.py FLOAT=$fl BFA_CASESET=shear
  run_one undo_matrix_OBJECT_$k win $P/test_undo_matrix.py WALK=OBJECT SEED=21 FLOAT=$fl
done
# ---- proto, byte only (the code path does not depend on the pixel type)
for t in test_groups test_tree_ui test_review3 test_out_of_date test_stroke_refusal test_refuse_edits test_render_refresh test_pixel_tokens \
         test_layer_gizmo test_layer_transform_tools test_layer_transform_fixes test_layer_transform_ui test_layer_selection_ops \
         test_layer_scale_mouse test_global_scale_mouse test_scale_exactness test_layer_redo_panel test_round13_cursor_imagetab \
         test_fix8_targets test_fix8_selection_undo test_fix8_individual_origins test_multi_undo_walk; do
  run_one ${t}_byte win $P/$t.py FLOAT=0
done
for t in test_save_no_addon test_vanilla_roundtrip test_keymap_macos; do
  run_one ${t}_byte bg $P/$t.py FLOAT=0
done
# ---- undo: one seed per mode and undo setting
for w in EDIT SCULPT POSE WEIGHT_PAINT TEXTURE_PAINT IMGPAINT; do
  run_one undo_matrix_${w} win $P/test_undo_matrix.py WALK=$w SEED=21 FLOAT=0
done
for w in OBJECT EDIT SCULPT POSE; do
  run_one undo_matrix_${w}_goff win $P/test_undo_matrix.py WALK=$w SEED=21 FLOAT=0 GLOBALOFF=1
done
run_one test_fix8_selection_undo_goff win $P/test_fix8_selection_undo.py GOFF=1
# fix round 9 item 1: a layer image that came back as the flat after Ctrl+Z (150 iterations per scenario, Apply / Auto Apply / Delete / Delete several / Merge Down)
run_one undo_freed_address win $P/test_undo_freed_address.py FLOAT=0
run_one undo_freed_address_goff win $P/test_undo_freed_address.py FLOAT=0 GOFF=1
run_one test_fix8_color_goff win $P/test_fix8_color.py GOFF=1
run_one test_multi_undo_walk_goff win $P/test_multi_undo_walk.py GOFF=1
for m in walk history save; do
  run_one undo_walk_mixed_$m win $P/test_undo_walk_mixed.py MODE=$m FLOAT=0 TAG=${m}_0 OUTDIR="$BFA_TEST_OUT"
done
# ---- round trip, headless
for t in v1_pull_display r1_planes_methods r2_depth_composite r3_loops t1_render_pixels t4_composite t5_camera t5b_baking t6_planes \
         t7_persist t8_camera_remove t9_planes_options t11_groups x1_transform_3d r8_blend_warning; do
  run_one rt_$t bg $R/$t.py
done
run_one rt_v5_blend_reload bg $R/v5_blend_reload.py
run_one rt_y1_viewport_vs_screenshot win $R/y1_viewport_vs_screenshot.py
# ---- round trip, windowed
for t in v2_pull_invoke v3_plain_ui v4_save_layered r6_undo_buttons r7_watch_3d r9_paint_over_ux r10_pull_back x2_planes_shot u1_interface \
         u2_pull_flow u3_hunks_noop u4_view_restore u5_icon_shots v6_popover_shot w1_selection w2_selection_toggles w3_selection_keys \
         w4_list_height_shots w5_range_collapsed x3_color_section x4_ora_relative x5_esc_typed_value \
         v7_pull_twice v8_tool_msg y3_image_tab_layered y4_reference_toggle; do
  run_one rt_$t win $R/$t.py
done
run_one rt_y5_header_pulls_1.0 win $R/y5_header_pulls.py UISCALE=1.0
# HFACTOR 0.67 (fix round 9): the editor was 1063 px wide at the default split 0.5 on the first run of 15 December and 796 px on a later one (the OS window opens
# smaller or larger with the display); the plain image header needs about 1000 px at UI scale 1.5, below that it overflows for the OLD items too (the known limit
# of Part D) and "plain image: three pull buttons" fails for no fault of the pulls. 0.67 gives 1063 - 1068 px with the small window and more with the large one.
run_one rt_y5_header_pulls_1.5 win $R/y5_header_pulls.py UISCALE=1.5 HFACTOR=0.67
run_one rt_y5_header_pulls_1.5_wide win $R/y5_header_pulls.py UISCALE=1.5 HFACTOR=0.82   # wide editor (about 1740 px, the layered header needs about 1620 at 1.5): the header does not overflow, the Viewport / Composite clicks run
for sc in 1.0 1.5; do run_one rt_y2_two_editors_$sc win $R/y2_two_editors.py UISCALE=$sc; done
# ---- end to end with the demo (try_it.py first)
for t in g1_layer_chaos g2_pending_edits g3_paint_over_walk g4_files g5_debounce_order g6_fast_sequences; do
  PREPY=$PL/try_it.py run_one rt_$t win $R/$t.py
done
finish
