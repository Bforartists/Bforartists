# Not included in this folder

Folder: `window/v5_6`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `__pycache__` | 7 | Python caches |
| folders `logs` | 4 | raw console output |
| folders `old_v55_results` | 1 | scratch / superseded material |
| folders `rigs` | 1 | working copies of rig files (Blender files) |
| folders `session` | 1 | working copies made by the window launcher |
| folders `tmp` | 4 | scratch copies and temporary run folders |
| folders `userres* (private settings folders of single runs)` | 3 | scratch |
| files `*.pre_rv56` | 1 | not text |
| JSON files over 30 KB | 19 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| byte-identical copies | 73 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
results/headless_plain.json  44
results/headless_rigify.json  45
review/out/q6_plain_patch_midcancel.json  238
review/out/q6_plain_v56.json  416
review/out/q6_plain_v56_midcancel.json  243
review/out/q6_rigify_patch_midcancel.json  241
review/out/q6_rigify_v56.json  401
review/out/q6_rigify_v56_midcancel.json  246
review/out/hl_plain/headless_plain.json  44
review/out/hl_rigify_readorg/headless_rigify.json  45
tests/out/hl_plain/headless_plain.json  44
tests/out/hl_rigify_def/headless_rigify.json  45
tests/out/hl_rigify_readorg/headless_rigify.json  45
tests/out/undo/undo_random_plain.json  96
tests/out/undo/undo_random_rigify.json  100
tests/rv_run/out/q1_plain_q1p.json  81
tests/rv_run/out/q1_rigify_q1r.json  105
tests/rv_run/out/q6_plain_q6p.json  689
tests/rv_run/out/q6_rigify_q6r.json  678
```

## Byte-identical copies (left out = kept file)

```
window/v5_6/FIX_REPORT_V5_5.md = window/v5_5/FIX_REPORT_V5_5.md
window/v5_6/code/check_map.py = kit/v5/code/check_map.py
window/v5_6/code/drag_op.py = kit/v5_1/code/drag_op.py
window/v5_6/code/drag_run.py = kit/v4/code/drag_run.py
window/v5_6/code/inspect_rig.py = kit/v4/code/inspect_rig.py
window/v5_6/code/launch_user.py = kit/v6/review/window_v57/code_patch/launch_user.py
window/v5_6/code/make_tables.py = kit/v4/code/make_tables.py
window/v5_6/code/puppet.py = kit/v5_3/code/puppet.py
window/v5_6/code/puppet_tests.py = kit/v4/code/puppet_tests.py
window/v5_6/code/rigtools.py = kit/v4/code/rigtools.py
window/v5_6/code/rig_tests.py = kit/v5/code/rig_tests.py
window/v5_6/code/run_headless.py = kit/v5/code/run_headless.py
window/v5_6/code/solver_study.py = kit/v4/code/solver_study.py
window/v5_6/code/tests_headless.py = kit/v6/review/window_v57/code_patch/tests_headless.py
window/v5_6/code/tests_v54_body.py = kit/v6/review/window_v57/code_patch/tests_v54_body.py
window/v5_6/code/window_setup.py = kit/v6/review/window_v57/code_patch/window_setup.py
window/v5_6/code/win_test.py = kit/v5_3/review/code_window_mem/win_test.py
window/v5_6/code/win_test_v54.py = kit/v6/review/window_v57/code_patch/win_test_v54.py
window/v5_6/code/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
window/v5_6/code/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
window/v5_6/code/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
window/v5_6/code/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
window/v5_6/code/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
window/v5_6/code/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
window/v5_6/code/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
window/v5_6/code/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
window/v5_6/code/solver/solve_puppet.py = kit/v5_3/code/solver/solve_puppet.py
window/v5_6/results/plain_map.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
window/v5_6/review/code_patch/check_map.py = kit/v5/code/check_map.py
window/v5_6/review/code_patch/drag_op.py = kit/v5_1/code/drag_op.py
window/v5_6/review/code_patch/drag_run.py = kit/v4/code/drag_run.py
window/v5_6/review/code_patch/inspect_rig.py = kit/v4/code/inspect_rig.py
window/v5_6/review/code_patch/launch_user.py = kit/v6/review/window_v57/code_patch/launch_user.py
window/v5_6/review/code_patch/make_tables.py = kit/v4/code/make_tables.py
window/v5_6/review/code_patch/puppet.py = kit/v5_3/code/puppet.py
window/v5_6/review/code_patch/puppet_tests.py = kit/v4/code/puppet_tests.py
window/v5_6/review/code_patch/puppet_window.py = kit/v6/window_check/code/puppet_window.py
window/v5_6/review/code_patch/rigtools.py = kit/v4/code/rigtools.py
window/v5_6/review/code_patch/rig_tests.py = kit/v5/code/rig_tests.py
window/v5_6/review/code_patch/run_headless.py = kit/v5/code/run_headless.py
window/v5_6/review/code_patch/solver_study.py = kit/v4/code/solver_study.py
window/v5_6/review/code_patch/tests_headless.py = kit/v6/review/window_v57/code_patch/tests_headless.py
window/v5_6/review/code_patch/tests_v54_body.py = kit/v6/review/window_v57/code_patch/tests_v54_body.py
window/v5_6/review/code_patch/window_setup.py = kit/v6/review/window_v57/code_patch/window_setup.py
window/v5_6/review/code_patch/win_test.py = kit/v5_3/review/code_window_mem/win_test.py
window/v5_6/review/code_patch/win_test_v54.py = kit/v6/review/window_v57/code_patch/win_test_v54.py
window/v5_6/review/code_patch/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
window/v5_6/review/code_patch/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
window/v5_6/review/code_patch/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
window/v5_6/review/code_patch/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
window/v5_6/review/code_patch/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
window/v5_6/review/code_patch/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
window/v5_6/review/code_patch/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
window/v5_6/review/code_patch/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
window/v5_6/review/code_patch/solver/solve_puppet.py = kit/v5_3/code/solver/solve_puppet.py
window/v5_6/review/out/hl_plain/plain_map.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
window/v5_6/review/scripts/r5.py = window/v5_5/review/scripts/r5.py
window/v5_6/tests/out/hl_plain/plain_map.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
window/v5_6/tests/rv/q1_fixA.py = window/v5_5/review/scripts/q1_fixA.py
window/v5_6/tests/rv/q2_pins.py = window/v5_5/review/scripts/q2_pins.py
window/v5_6/tests/rv/q5_launch.py = window/v5_5/review/scripts/q5_launch.py
window/v5_6/tests/rv/q8_overlay.py = window/v5_5/review/scripts/q8_overlay.py
window/v5_6/tests/rv/r5.py = window/v5_5/review/scripts/r5.py
window/v5_6/tests/scripts/rv_autokey.py = window/v5_4/review/scripts/rv_autokey.py
window/v5_6/tests/scripts/rv_clamp.py = window/v5_4/review/scripts/rv_clamp.py
window/v5_6/tests/scripts/rv_file.py = window/v5_4/review/scripts/rv_file.py
window/v5_6/tests/scripts/rv_hand.py = window/v5_4/review/scripts/rv_hand.py
window/v5_6/tests/scripts/rv_launch.py = window/v5_4/review/scripts/rv_launch.py
window/v5_6/tests/scripts/rv_pinframe.py = window/v5_4/review/scripts/rv_pinframe.py
window/v5_6/tests/scripts/rv_undo.py = window/v5_4/review/scripts/rv_undo.py
window/v5_6/tests/scripts/t_map.py = window/v5_5/tests/scripts/t_map.py
window/v5_6/tests/scripts/t_misc.py = window/v5_5/tests/scripts/t_misc.py
window/v5_6/tests/scripts/t_pins.py = window/v5_5/tests/scripts/t_pins.py
```

