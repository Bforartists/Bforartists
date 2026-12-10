# Kit files used by this window version (`window/v6_3`)

The window tool runs on a version of the puppet kit (the solver and the write-back into the rig). The window folder of the work copied the kit files it runs on, and the test scripts of the earlier rounds. Where such a copy is byte-identical to a file already published in this record, it is not repeated here. This list says which published file each omitted copy equals. (Equality is checked on the file content with line endings normalised; the paths inside the files were made relative as in the other folders before comparing. For files marked `(path)` the work folder name `v6_3_window` / `window/v6_3` was read as the name of the folder of the published file, because the files name the folder they sit in.)

**Runs on:** kit v6.1, that is `kit/v6_1/code/` (the same kit files as window v6.2, v6.1 and v6.0). `KIT_FILES.txt` in this folder lists the sha256 of the kit files as they were run; its first line still says "v6.0" (the builder's label carried over, left as written), and a file with a local path was edited when published, so its line may not match; see `EDITS.md`.

`code/` here holds only the three files that changed in this window version: `puppet_window.py`, `puppet_v57.py` and `solver/solve_puppet.py`. They are in their patched state: the review patch is applied (`review/code_patch/` has its diffs). Every other file of the work folder's `code/` is byte-identical to a published file (mostly the window v6.2 files, `../v6_2/code/`) and is listed below. Marker comments: `V63 (item N)` builder, `RV63 (finding N)` review patch.

## `code/` files equal to a published kit file or to a file of an earlier window version, 51 files

```
code/FREEZE.txt = kit/v6_1/code/FREEZE.txt
code/V61_SHA256.txt = kit/v6_1/code/V61_SHA256.txt
code/V6_ORIGIN.txt = kit/v6_1/code/V6_ORIGIN.txt
code/V6_SHA256.txt = kit/v6_1/code/V6_SHA256.txt
code/automap.py = kit/v6_1/code/automap.py
code/check_map.py = kit/v6_1/code/check_map.py
code/compare_head.py = window/v5_9/code/compare_head.py
code/drag_op.py = kit/v5_1/code/drag_op.py
code/drag_run.py = kit/v4/code/drag_run.py
code/inspect_rig.py = kit/v4/code/inspect_rig.py
code/launch_user.py = kit/v6/review/window_v57/code_patch/launch_user.py
code/launch_window.ps1 = kit/v6_1/code/launch_window.ps1
code/make_tables.py = kit/v4/code/make_tables.py
code/map_fix.py = kit/v6_1/code/map_fix.py
code/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
code/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
code/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
code/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
code/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
code/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
code/probe_hand_edit.py = window/v5_9/code/probe_hand_edit.py
code/probe_keys.py = window/v5_9/code/probe_keys.py
code/probe_undo_v54.py = window/v5_9/code/probe_undo_v54.py
code/probe_v54.py = window/v5_9/code/probe_v54.py
code/puppet.py = kit/v6_1/code/puppet.py
code/puppet_tests.py = kit/v4/code/puppet_tests.py
code/puppet_v59.py = window/v5_9/code/puppet_v59.py
code/puppet_v60.py = window/v6_2/code/puppet_v60.py
code/puppet_v60_build.py = window/v6_2/code/puppet_v60_build.py
code/puppet_v60_ik.py = window/v6_0/code/puppet_v60_ik.py
code/puppet_v60_layer.py = window/v6_2/code/puppet_v60_layer.py
code/puppet_v61_live.py = window/v6_2/code/puppet_v61_live.py
code/puppet_v62_edit.py = window/v6_2/code/puppet_v62_edit.py
code/rig_tests.py = kit/v5/code/rig_tests.py
code/rigtools.py = kit/v4/code/rigtools.py
code/run_bfa.sh = kit/v6_1/code/run_bfa.sh
code/run_headless.py = kit/v5/code/run_headless.py
code/run_kit.sh = kit/v6_1/code/run_kit.sh
code/show_hd.py = window/v5_9/code/show_hd.py
code/show_old.py = window/v5_9/code/show_old.py
code/solver/ORIGIN.txt = kit/v6_1/code/solver/ORIGIN.txt
code/solver/skel_gen.py = kit/v6/code/solver/skel_gen.py
code/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
code/solver_study.py = kit/v4/code/solver_study.py
code/summarize_head.py = window/v5_9/code/summarize_head.py
code/summarize_win.py = window/v5_9/code/summarize_win.py
code/tests_headless.py = window/v5_8/code/tests_headless.py
code/tests_v54_body.py = kit/v6/review/window_v57/code_patch/tests_v54_body.py
code/win_test.py = kit/v5_3/review/code_window_mem/win_test.py
code/win_test_v54.py = kit/v6/review/window_v57/code_patch/win_test_v54.py
code/window_setup.py = window/v5_8/code/window_setup.py
```

## Other files equal to a published file, 116 files

Test, review and runner scripts and small result tables that the work folder carried over from earlier rounds. `(path)` marks equality after reading the folder name as above. The path on the right is the published file.

```
review/item34/scripts/ev61.py = window/v6_1/tests/p61/ev61.py
review/item34/scripts/rv.py = window/v6_0/review/scripts/rv.py (path)
review/item34/scripts/tp61/ev61.py = window/v6_1/tests/p61/ev61.py
review/item34/scripts/tp61/rv.py = review/item34/scripts/rv.py
review/item34/scripts/tp61/scn61.py = window/v6_1/tests/p61/scn61.py
review/item34/scripts/tp61/t1_skin.py = window/v6_1/tests/p61/t1_skin.py
review/item34/scripts/tp61/t2_pie.py = window/v6_1/tests/p61/t2_pie.py
review/item34/scripts/tp61/t3a_acc.py = window/v6_1/tests/p61/t3a_acc.py
review/item34/scripts/tp61/t3b_state.py = window/v6_2/tests/p61/t3b_state.py
review/item34/scripts/tp61/t3c_edit.py = window/v6_1/tests/p61/t3c_edit.py
review/item34/scripts/tp61/t3d_misc.py = window/v6_1/tests/p61/t3d_misc.py
review/item34/scripts/tp61/t3e_open.py = window/v6_1/tests/p61/t3e_open.py
review/item34/scripts/tp61/t3f_panel.py = window/v6_2/tests/p61/t3f_panel.py
review/item34/scripts/tp61/t4c_ctrlalt.py = window/v6_1/tests/p61/t4c_ctrlalt.py
review/item34/scripts/tp61/t4d_rigify.py = window/v6_1/tests/p61/t4d_rigify.py
review/item34/scripts/tp62/t1_edit.py = window/v6_2/tests/p62/t1_edit.py
review/item34/scripts/tp62/t1_extra.py = window/v6_2/tests/p62/t1_extra.py
review/item34/scripts/tp62/t1_modal.py = window/v6_2/tests/p62/t1_modal.py
review/item34/scripts/tp62/t2_bake.py = window/v6_2/tests/p62/t2_bake.py
review/reg/scripts/p61/ev61.py = window/v6_1/tests/p61/ev61.py
review/reg/scripts/p61/rv.py = review/item34/scripts/rv.py
review/reg/scripts/p61/scn61.py = window/v6_1/tests/p61/scn61.py
review/reg/scripts/p61/t1_skin.py = window/v6_1/tests/p61/t1_skin.py
review/reg/scripts/p61/t2_pie.py = window/v6_1/tests/p61/t2_pie.py
review/reg/scripts/p61/t3a_acc.py = window/v6_1/tests/p61/t3a_acc.py
review/reg/scripts/p61/t3b_state.py = window/v6_2/tests/p61/t3b_state.py
review/reg/scripts/p61/t3c_edit.py = window/v6_1/tests/p61/t3c_edit.py
review/reg/scripts/p61/t3d_misc.py = window/v6_1/tests/p61/t3d_misc.py
review/reg/scripts/p61/t3e_open.py = window/v6_1/tests/p61/t3e_open.py
review/reg/scripts/p61/t3f_panel.py = window/v6_2/tests/p61/t3f_panel.py
review/reg/scripts/p61/t4c_ctrlalt.py = window/v6_1/tests/p61/t4c_ctrlalt.py
review/reg/scripts/p61/t4d_rigify.py = window/v6_1/tests/p61/t4d_rigify.py
review/reg/scripts/p62/t1_edit.py = window/v6_2/tests/p62/t1_edit.py
review/reg/scripts/p62/t1_extra.py = window/v6_2/tests/p62/t1_extra.py
review/reg/scripts/p62/t1_modal.py = window/v6_2/tests/p62/t1_modal.py
review/reg/scripts/p62/t2_bake.py = window/v6_2/tests/p62/t2_bake.py
review/reg/scripts/rvlib/rv.py = review/item34/scripts/rv.py
review/scripts/scen5.py = kit/v5/scripts/scen5.py
scenes/tentacle_wall.py = window/v6_0/scenes/tentacle_wall.py
tests/p59/h59.py = window/v6_0/tests/p59/h59.py (path)
tests/p59/t_a.py = window/v6_0/tests/p59/t_a.py (path)
tests/p59/t_b.py = window/v6_0/tests/p59/t_b.py (path)
tests/p59/t_c.py = window/v6_0/tests/p59/t_c.py (path)
tests/p60/h60.py = window/v6_0/tests/p60/h60.py (path)
tests/p60/s4.py = window/v6_0/tests/p60/s4.py (path)
tests/p60/tA.py = window/v6_0/tests/p60/tA.py (path)
tests/p60/tB.py = window/v6_0/tests/p60/tB.py (path)
tests/p60/tC.py = window/v6_0/tests/p60/tC.py (path)
tests/p60/tE.py = window/v6_0/tests/p60/tE.py (path)
tests/p60/tF.py = window/v6_0/tests/p60/tF.py (path)
tests/p60/tI.py = window/v6_0/tests/p60/tI.py (path)
tests/p60/tK.py = window/v6_0/tests/p60/tK.py (path)
tests/p61/ev61.py = window/v6_1/tests/p61/ev61.py
tests/p61/rv.py = review/item34/scripts/rv.py
tests/p61/scn61.py = window/v6_1/tests/p61/scn61.py
tests/p61/t1_skin.py = window/v6_1/tests/p61/t1_skin.py
tests/p61/t2_pie.py = window/v6_1/tests/p61/t2_pie.py
tests/p61/t3a_acc.py = window/v6_1/tests/p61/t3a_acc.py
tests/p61/t3b_state.py = window/v6_2/tests/p61/t3b_state.py
tests/p61/t3c_edit.py = window/v6_1/tests/p61/t3c_edit.py
tests/p61/t3d_misc.py = window/v6_1/tests/p61/t3d_misc.py
tests/p61/t3e_open.py = window/v6_1/tests/p61/t3e_open.py
tests/p61/t3f_panel.py = window/v6_2/tests/p61/t3f_panel.py
tests/p61/t4c_ctrlalt.py = window/v6_1/tests/p61/t4c_ctrlalt.py
tests/p61/t4d_rigify.py = window/v6_1/tests/p61/t4d_rigify.py
tests/p62/h62.py = window/v6_2/tests/p62/h62.py (path)
tests/p62/rt62.py = window/v6_2/tests/p62/rt62.py (path)
tests/p62/t1_edit.py = window/v6_2/tests/p62/t1_edit.py
tests/p62/t1_extra.py = window/v6_2/tests/p62/t1_extra.py
tests/p62/t1_modal.py = window/v6_2/tests/p62/t1_modal.py
tests/p62/t2_bake.py = window/v6_2/tests/p62/t2_bake.py
tests/p63/ctrl63.py = review/item1/scripts/c1.py
tests/p63/scen5.py = kit/v5/scripts/scen5.py
tests/rv/q1_fixA.py = window/v5_5/review/scripts/q1_fixA.py
tests/rv/q2_pins.py = window/v5_5/review/scripts/q2_pins.py
tests/rv/q2_pins56.py = window/v5_6/tests/rv/q2_pins56.py
tests/rv/q3_sidebar.py = window/v5_6/tests/rv/q3_sidebar.py
tests/rv/q5_launch.py = window/v5_5/review/scripts/q5_launch.py
tests/rv/q6_random.py = window/v5_6/tests/rv/q6_random.py
tests/rv/q8_overlay.py = window/v5_5/review/scripts/q8_overlay.py
tests/rv/q8_tints.py = window/v5_6/tests/rv/q8_tints.py
tests/rv/r5.py = window/v5_8/tests/rv/r5.py
tests/scripts/a_common.py = window/v5_8/tests/scripts/a_common.py
tests/scripts/a_cost.py = window/v5_7/review/scripts/a_cost.py
tests/scripts/a_drag.py = window/v5_7/review/scripts/a_drag.py
tests/scripts/a_overlay.py = window/v5_7/review/scripts/a_overlay.py
tests/scripts/a_pick.py = window/v5_7/review/scripts/a_pick.py
tests/scripts/b_bake.py = window/v5_7/review/scripts/b_bake.py
tests/scripts/b_common.py = window/v6_0/tests/scripts/b_common.py (path)
tests/scripts/b_hold.py = window/v5_7/review/scripts/b_hold.py
tests/scripts/b_leave.py = window/v5_7/review/scripts/b_leave.py
tests/scripts/b_override.py = window/v5_7/review/scripts/b_override.py
tests/scripts/b_pictures.py = window/v6_0/tests/scripts/b_pictures.py (path)
tests/scripts/b_ranges.py = window/v5_7/review/scripts/b_ranges.py
tests/scripts/b_rigik.py = window/v5_7/review/scripts/b_rigik.py
tests/scripts/r_ov.py = window/v6_0/tests/scripts/r_ov.py (path)
tests/scripts/r_q5l.py = window/v6_0/tests/scripts/r_q5l.py (path)
tests/scripts/r_q6r.py = window/v6_0/tests/scripts/r_q6r.py (path)
tests/scripts/r_r5.py = window/v5_8/tests/rv/r5.py
tests/scripts/r_wt6.py = window/v6_0/tests/scripts/r_wt6.py (path)
tests/scripts/rvw.py = window/v5_8/tests/scripts/rvw.py
tests/scripts/v6/dh.py = kit/v6/review/scripts/dh.py
tests/scripts/v6/scen5.py = kit/v5/scripts/scen5.py
tests/t58/t11_fade.py = window/v6_0/tests/t58/t11_fade.py (path)
tests/t58/t12_hold.py = window/v6_0/tests/t58/t12_hold.py (path)
tests/t58/t3_hold.py = window/v6_0/tests/t58/t3_hold.py (path)
tests/t58/t3_ik.py = window/v6_0/tests/t58/t3_ik.py (path)
tests/t58/t4_edit.py = window/v6_0/tests/t58/t4_edit.py (path)
tests/t58/t6_scrub.py = window/v6_0/tests/t58/t6_scrub.py (path)
tests/t58/t7_cost.py = window/v6_0/tests/t58/t7_cost.py (path)
tests/t58/t8_launch.py = window/v6_0/tests/t58/t8_launch.py (path)
tests/v57/a_accept.py = window/v6_0/tests/v57/a_accept.py (path)
tests/v57/a_overlay.py = window/v6_0/tests/v57/a_overlay.py (path)
tests/v57/b_accept.py = window/v6_0/tests/v57/b_accept.py (path)
tests/v57/b_methods.py = window/v6_0/tests/v57/b_methods.py (path)
tests/v57/v57h.py = window/v6_0/tests/v57/v57h.py (path)
```
