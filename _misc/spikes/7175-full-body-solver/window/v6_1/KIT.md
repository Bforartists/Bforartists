# Kit files used by this window version (`window/v6_1`)

The window tool runs on a version of the puppet kit (the solver and the write-back into the rig). The window folder of the work copied the kit files it runs on, and the test scripts of the earlier rounds. Where such a copy is byte-identical to a file already published in this record, it is not repeated here. This list says which published file each omitted copy equals. (Equality is checked on the file content with line endings normalised; the paths inside the files were made relative as in the other folders before comparing. For the copies of window v6.0's own files the work folder name `v6_1_window` / `window/v6_1` was read as `v6_0_window` / `window/v6_0` before comparing, because the files name the folder they sit in.)

**Runs on:** kit v6.1, that is `kit/v6_1/code/` (kit v6 plus the review patch plus the v6.1 items); the same kit files as window v6.0 (checked by the builder with `cmp`). `KIT_FILES.txt` in this folder lists the sha256 of the kit files as they were run (line 1 still says "v6.0"; a file with a local path was edited when published, so its line may not match; see `EDITS.md`).

`code/` here holds only the five files that are new or changed in this window version: `puppet_window.py`, `puppet_v60.py`, `puppet_v60_build.py`, `puppet_v60_layer.py` and `puppet_v61_live.py` (patched state: the review patch is applied). `puppet_v60_live.py` of v6.0 was deleted in this version. Every other file of the work folder's `code/` is byte-identical to a published file and is listed below (`puppet_v57.py` and `puppet_v59.py` are the unused modules of the earlier window versions; v6.1 does not load them; `puppet_v60_ik.py` is the v6.0 file unchanged).

## Equal to a published kit file or to a file of an earlier window version (`code/`), 48 files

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
code/puppet_v57.py = window/v5_9/code/puppet_v57.py
code/puppet_v59.py = window/v5_9/code/puppet_v59.py
code/puppet_v60_ik.py = window/v6_0/code/puppet_v60_ik.py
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
code/solver/solve_puppet.py = kit/v6_1/code/solver/solve_puppet.py
code/solver_study.py = kit/v4/code/solver_study.py
code/summarize_head.py = window/v5_9/code/summarize_head.py
code/summarize_win.py = window/v5_9/code/summarize_win.py
code/tests_headless.py = window/v5_8/code/tests_headless.py
code/tests_v54_body.py = kit/v6/review/window_v57/code_patch/tests_v54_body.py
code/win_test.py = kit/v5_3/review/code_window_mem/win_test.py
code/win_test_v54.py = kit/v6/review/window_v57/code_patch/win_test_v54.py
code/window_setup.py = window/v5_8/code/window_setup.py
```

## Other files equal to a published file, 29 files

```
scenes/tentacle_wall.py = window/v6_0/scenes/tentacle_wall.py
tests/out/p61_final_plain/plain_map.json = kit/v6/results/am2_v6/map_plain_43544.json
tests/out/p61_final_plain_noguard/plain_map.json = kit/v6/results/am2_v6/map_plain_43544.json
tests/out/rv61_final_plain/plain_map.json = kit/v6/results/am2_v6/map_plain_43544.json
tests/p61/rv.py = window/v6_0/review/scripts/rv.py (the same file as review/scripts/rv.py of the work folder)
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
tests/scripts/b_hold.py = window/v5_7/review/scripts/b_hold.py
tests/scripts/b_leave.py = window/v5_7/review/scripts/b_leave.py
tests/scripts/b_override.py = window/v5_7/review/scripts/b_override.py
tests/scripts/b_ranges.py = window/v5_7/review/scripts/b_ranges.py
tests/scripts/b_rigik.py = window/v5_7/review/scripts/b_rigik.py
tests/scripts/r_r5.py = window/v5_8/tests/rv/r5.py
tests/scripts/rvw.py = window/v5_8/tests/scripts/rvw.py
tests/scripts/v6/dh.py = kit/v6/review/scripts/dh.py
tests/scripts/v6/scen5.py = kit/v5/scripts/scen5.py
```

## Equal to the file of the same name in `window/v6_0` (after reading the folder name as above), 120 files

These are test and review scripts that the work folder carried over from v6.0 (`tests/p59`, `tests/p60`, `tests/t58`, `tests/v57`, `tests/scripts`, `tests/rv`, the v6.0 runners and a few review scripts). The path on the right is the published file.

```
review/scripts/rv.py = window/v6_0/review/scripts/rv.py
tests/p59/cmp_hl.py = window/v6_0/tests/p59/cmp_hl.py
tests/p59/dbg1.py = window/v6_0/tests/p59/dbg1.py
tests/p59/dbg2.py = window/v6_0/tests/p59/dbg2.py
tests/p59/dbg3.py = window/v6_0/tests/p59/dbg3.py
tests/p59/dbg4.py = window/v6_0/tests/p59/dbg4.py
tests/p59/dbg5.py = window/v6_0/tests/p59/dbg5.py
tests/p59/dbg6.py = window/v6_0/tests/p59/dbg6.py
tests/p59/dbg7.py = window/v6_0/tests/p59/dbg7.py
tests/p59/dbg8.py = window/v6_0/tests/p59/dbg8.py
tests/p59/h59.py = window/v6_0/tests/p59/h59.py
tests/p59/plots.py = window/v6_0/tests/p59/plots.py
tests/p59/probe1.py = window/v6_0/tests/p59/probe1.py
tests/p59/probe2.py = window/v6_0/tests/p59/probe2.py
tests/p59/probe3.py = window/v6_0/tests/p59/probe3.py
tests/p59/summ.py = window/v6_0/tests/p59/summ.py
tests/p59/t_a.py = window/v6_0/tests/p59/t_a.py
tests/p59/t_b.py = window/v6_0/tests/p59/t_b.py
tests/p59/t_c.py = window/v6_0/tests/p59/t_c.py
tests/p59/t_g.py = window/v6_0/tests/p59/t_g.py
tests/p59/t_gen.py = window/v6_0/tests/p59/t_gen.py
tests/p59/t_h.py = window/v6_0/tests/p59/t_h.py
tests/p59/t_i.py = window/v6_0/tests/p59/t_i.py
tests/p59/t_m2.py = window/v6_0/tests/p59/t_m2.py
tests/p59/t_ui.py = window/v6_0/tests/p59/t_ui.py
tests/p60/h60.py = window/v6_0/tests/p60/h60.py
tests/p60/s1.py = window/v6_0/tests/p60/s1.py
tests/p60/s2.py = window/v6_0/tests/p60/s2.py
tests/p60/s3.py = window/v6_0/tests/p60/s3.py
tests/p60/s4.py = window/v6_0/tests/p60/s4.py
tests/p60/s5.py = window/v6_0/tests/p60/s5.py
tests/p60/s6.py = window/v6_0/tests/p60/s6.py
tests/p60/s7.py = window/v6_0/tests/p60/s7.py
tests/p60/s8.py = window/v6_0/tests/p60/s8.py
tests/p60/tA.py = window/v6_0/tests/p60/tA.py
tests/p60/tB.py = window/v6_0/tests/p60/tB.py
tests/p60/tC.py = window/v6_0/tests/p60/tC.py
tests/p60/tD.py = window/v6_0/tests/p60/tD.py
tests/p60/tE.py = window/v6_0/tests/p60/tE.py
tests/p60/tF.py = window/v6_0/tests/p60/tF.py
tests/p60/tG.py = window/v6_0/tests/p60/tG.py
tests/p60/tH.py = window/v6_0/tests/p60/tH.py
tests/p60/tI.py = window/v6_0/tests/p60/tI.py
tests/p60/tJ.py = window/v6_0/tests/p60/tJ.py
tests/p60/tK.py = window/v6_0/tests/p60/tK.py
tests/p60/tL.py = window/v6_0/tests/p60/tL.py
tests/run.sh = window/v6_0/tests/run.sh
tests/run59.sh = window/v6_0/tests/run59.sh
tests/run60.sh = window/v6_0/tests/run60.sh
tests/run_dh.sh = window/v6_0/tests/run_dh.sh
tests/run_launch.sh = window/v6_0/tests/run_launch.sh
tests/rv/go.sh = window/v6_0/tests/rv/go.sh
tests/rv/q3_save.py = window/v6_0/tests/rv/q3_save.py
tests/rv/q3_save_contrast.py = window/v6_0/tests/rv/q3_save_contrast.py
tests/rv/q9_ikstretch.py = window/v6_0/tests/rv/q9_ikstretch.py
tests/rv/rr.sh = window/v6_0/tests/rv/rr.sh
tests/scripts/a_dotdrag.py = window/v6_0/tests/scripts/a_dotdrag.py
tests/scripts/a_dots.py = window/v6_0/tests/scripts/a_dots.py
tests/scripts/a_lock.py = window/v6_0/tests/scripts/a_lock.py
tests/scripts/a_mixpop.py = window/v6_0/tests/scripts/a_mixpop.py
tests/scripts/a_pic.py = window/v6_0/tests/scripts/a_pic.py
tests/scripts/a_pic_draw.py = window/v6_0/tests/scripts/a_pic_draw.py
tests/scripts/a_pick_all.sh = window/v6_0/tests/scripts/a_pick_all.sh
tests/scripts/a_pick_patch.sh = window/v6_0/tests/scripts/a_pick_patch.sh
tests/scripts/a_popdbg.py = window/v6_0/tests/scripts/a_popdbg.py
tests/scripts/a_probe.py = window/v6_0/tests/scripts/a_probe.py
tests/scripts/a_spinepop.py = window/v6_0/tests/scripts/a_spinepop.py
tests/scripts/a_spinepop2.py = window/v6_0/tests/scripts/a_spinepop2.py
tests/scripts/a_sum_patch.py = window/v6_0/tests/scripts/a_sum_patch.py
tests/scripts/a_var.py = window/v6_0/tests/scripts/a_var.py
tests/scripts/b_common.py = window/v6_0/tests/scripts/b_common.py
tests/scripts/b_holddbg.py = window/v6_0/tests/scripts/b_holddbg.py
tests/scripts/b_idem.py = window/v6_0/tests/scripts/b_idem.py
tests/scripts/b_leak.py = window/v6_0/tests/scripts/b_leak.py
tests/scripts/b_names.py = window/v6_0/tests/scripts/b_names.py
tests/scripts/b_pgo.sh = window/v6_0/tests/scripts/b_pgo.sh
tests/scripts/b_pictures.py = window/v6_0/tests/scripts/b_pictures.py
tests/scripts/b_play.py = window/v6_0/tests/scripts/b_play.py
tests/scripts/b_proto.py = window/v6_0/tests/scripts/b_proto.py
tests/scripts/b_reload.py = window/v6_0/tests/scripts/b_reload.py
tests/scripts/b_rgen.py = window/v6_0/tests/scripts/b_rgen.py
tests/scripts/go.sh = window/v6_0/tests/scripts/go.sh
tests/scripts/insp.py = window/v6_0/tests/scripts/insp.py
tests/scripts/lj.sh = window/v6_0/tests/scripts/lj.sh
tests/scripts/p_all.sh = window/v6_0/tests/scripts/p_all.sh
tests/scripts/p_q5go.sh = window/v6_0/tests/scripts/p_q5go.sh
tests/scripts/r_cmp_hl.py = window/v6_0/tests/scripts/r_cmp_hl.py
tests/scripts/r_hl.sh = window/v6_0/tests/scripts/r_hl.sh
tests/scripts/r_ov.py = window/v6_0/tests/scripts/r_ov.py
tests/scripts/r_q5go.sh = window/v6_0/tests/scripts/r_q5go.sh
tests/scripts/r_q5l.py = window/v6_0/tests/scripts/r_q5l.py
tests/scripts/r_q6r.py = window/v6_0/tests/scripts/r_q6r.py
tests/scripts/r_undo_frame.py = window/v6_0/tests/scripts/r_undo_frame.py
tests/scripts/r_wt6.py = window/v6_0/tests/scripts/r_wt6.py
tests/scripts/rr.sh = window/v6_0/tests/scripts/rr.sh
tests/scripts/v6/plain5.py = window/v6_0/tests/scripts/v6/plain5.py
tests/scripts/v6/rr.sh = window/v6_0/tests/scripts/v6/rr.sh
tests/t58/t11_fade.py = window/v6_0/tests/t58/t11_fade.py
tests/t58/t12_hold.py = window/v6_0/tests/t58/t12_hold.py
tests/t58/t1_switch.py = window/v6_0/tests/t58/t1_switch.py
tests/t58/t1_switch_dbg.py = window/v6_0/tests/t58/t1_switch_dbg.py
tests/t58/t3_hold.py = window/v6_0/tests/t58/t3_hold.py
tests/t58/t3_ik.py = window/v6_0/tests/t58/t3_ik.py
tests/t58/t4_edit.py = window/v6_0/tests/t58/t4_edit.py
tests/t58/t6_scrub.py = window/v6_0/tests/t58/t6_scrub.py
tests/t58/t7_cost.py = window/v6_0/tests/t58/t7_cost.py
tests/t58/t8_launch.py = window/v6_0/tests/t58/t8_launch.py
tests/t58/t9_panel.py = window/v6_0/tests/t58/t9_panel.py
tests/v57/a_accept.py = window/v6_0/tests/v57/a_accept.py
tests/v57/a_dbg.py = window/v6_0/tests/v57/a_dbg.py
tests/v57/a_overlay.py = window/v6_0/tests/v57/a_overlay.py
tests/v57/a_probe.py = window/v6_0/tests/v57/a_probe.py
tests/v57/b_accept.py = window/v6_0/tests/v57/b_accept.py
tests/v57/b_methods.py = window/v6_0/tests/v57/b_methods.py
tests/v57/b_scene.py = window/v6_0/tests/v57/b_scene.py
tests/v57/b_wall.py = window/v6_0/tests/v57/b_wall.py
tests/v57/go.sh = window/v6_0/tests/v57/go.sh
tests/v57/probe_ev.py = window/v6_0/tests/v57/probe_ev.py
tests/v57/probe_rig.py = window/v6_0/tests/v57/probe_rig.py
tests/v57/v57h.py = window/v6_0/tests/v57/v57h.py
```
