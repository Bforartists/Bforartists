#!/bin/bash
# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 14 (Part E): the QUICK tier. One test per feature area, byte only (the float variants run in run_full.sh), meant to be run after
# every change. Target: under 10 minutes. One command:  bash run_quick.sh     (exit code 0 = all green)
# The areas and what stands for them:
#   layer operators + undo ........ test_panel_actions_undo   (108 checks: new / duplicate / delete / merge / move / set + undo / redo)
#   transform, one layer .......... test_layer_transform      (operators, redo, Auto Apply, undo)   + test_global_scale_skew (Global scale)
#   transform, several layers ..... test_layer_multi_transform
#   cage .......................... test_layer_gizmo           + test_global_scale_mouse (real mouse, Global S X and cage side handle)
#   selection ..................... test_layer_selection_ops
#   pulls ......................... y5_header_pulls (header buttons, real clicks)   + y4_reference_toggle (pulled layer, Reference toggle)
#   save layered / OpenRaster ..... v4_save_layered
#   colour ........................ test_layer_color_settings
#   plain image UI / Image tab .... v3_plain_ui               + y3_image_tab_layered
#   flatten = GPU = reference ..... test_flatten_vs_gpu
#   undo, one walk on / off ....... test_undo_matrix OBJECT (Global Undo on) and OBJECT with Global Undo off
#   freed layer image after undo .. test_undo_freed_address (Apply, Delete; 40 iterations here, the full tier runs 150 x 5 scenarios, Global Undo on and off)
source "$(dirname "$0")/lib_run.sh"
P=$PL/proto
R=$PL/py_roundtrip
export BFA_LOG_DIR=${BFA_LOG_DIR:-tmp_r14b/out/quick}
LOGD=$BFA_LOG_DIR; mkdir -p "$LOGD"
run_one test_panel_actions_undo win $P/test_panel_actions_undo.py FLOAT=0
run_one test_layer_transform win $P/test_layer_transform.py FLOAT=0
run_one test_global_scale_skew win $P/test_global_scale_skew.py FLOAT=0
run_one test_layer_multi_transform win $P/test_layer_multi_transform.py FLOAT=0
run_one test_layer_gizmo win $P/test_layer_gizmo.py FLOAT=0
run_one test_global_scale_mouse win $P/test_global_scale_mouse.py FLOAT=0
run_one test_layer_selection_ops win $P/test_layer_selection_ops.py FLOAT=0
run_one test_layer_color_settings win $P/test_layer_color_settings.py FLOAT=0
run_one test_flatten_vs_gpu win $P/test_flatten_vs_gpu.py FLOAT=0
run_one v3_plain_ui win $R/v3_plain_ui.py
run_one y3_image_tab_layered win $R/y3_image_tab_layered.py
run_one v4_save_layered win $R/v4_save_layered.py
run_one y4_reference_toggle win $R/y4_reference_toggle.py
run_one y5_header_pulls win $R/y5_header_pulls.py UISCALE=1.0
run_one undo_freed_address win $P/test_undo_freed_address.py FLOAT=0 N=40 SCEN=apply,delete
run_one undo_matrix_OBJECT win $P/test_undo_matrix.py WALK=OBJECT SEED=21 FLOAT=0
run_one undo_matrix_OBJECT_goff win $P/test_undo_matrix.py WALK=OBJECT SEED=21 FLOAT=0 GLOBALOFF=1
finish
