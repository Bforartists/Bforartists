# Kit files used by this window version (`window/v6_0`)

The window tool runs on a version of the puppet kit (the solver and the write-back into the rig). The window folder of the work copied the kit files it runs on. Where such a copy is byte-identical to a file already published in this record, it is not repeated here. This list says which published kit file each omitted copy equals. (Equality is checked on the file content with line endings normalised; the paths inside the files were made relative as in the other folders before comparing.)

**Runs on:** kit v6.1, that is `kit/v6_1/code/` (kit v6 plus the review patch plus the v6.1 items). The four kit files that differ from window v5.9 are `automap.py`, `check_map.py`, `puppet.py` and `solver/solve_puppet.py`; they are byte-identical to `kit/v6_1/code/` and are not repeated. `KIT_FILES.txt` in this folder lists the sha256 of the kit files as they were run (a file with a local path was edited when published, so its line may not match; see `EDITS.md`).

`code/` here holds only the six files that are new or changed in this window version: `puppet_window.py`, `puppet_v60.py`, `puppet_v60_build.py`, `puppet_v60_ik.py`, `puppet_v60_layer.py` and `puppet_v60_live.py`. Every other file of the work folder's `code/` is byte-identical to a published file and is listed below (`puppet_v57.py` and `puppet_v59.py` are the unused modules of the earlier window versions; v6.0 does not load them).

## Equal to a published kit file or to a file of an earlier window version (`code/`)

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

## Equal to a published file (outside `code/`, files over 3 KB)

```
tests/out/plain60/plain_map.json = kit/v6/results/am2_v6/map_plain_43544.json
tests/out/plain_v59/plain_map.json = kit/v6/results/am2_v6/map_plain_43544.json
tests/out/plain_v59_kit61/plain_map.json = kit/v6/results/am2_v6/map_plain_43544.json
tests/out/plain_v59b/plain_map.json = kit/v6/results/am2_v6/map_plain_43544.json
tests/out/rv60_final_plain/plain_map.json = kit/v6/results/am2_v6/map_plain_43544.json
tests/out/tb/tb.json = window/v5_9/tests/out/tb/tb.json
tests/out/tc_plain_AUTO/tc_plain_AUTO.json = window/v5_9/tests/out/tc_plain_AUTO/tc_plain_AUTO.json
tests/out/tc_plain_KEYS/tc_plain_KEYS.json = window/v5_9/tests/out/tc_plain_KEYS/tc_plain_KEYS.json
tests/out/tc_rigify_AUTO/tc_rigify_fk_AUTO.json = window/v5_9/tests/out/tc_rigify_AUTO/tc_rigify_fk_AUTO.json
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

## Equal to a published file (review kit battery scripts)

```
review/kit/scripts/dh.py = kit/v6/review/scripts/dh.py
review/kit/scripts/scen5.py = kit/v5/scripts/scen5.py
review/kit/scripts/trunk_rv.py = kit/v6/review/scripts/trunk_rv.py
```

## Equal to another file of this folder

```
review/out/final_badge/badge_plain_grace.json = review/out/badge/badge_plain_grace.json
```
