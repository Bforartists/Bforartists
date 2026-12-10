# Not included in this folder

Folder: `window/v5_5`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `__pycache__` | 6 | Python caches |
| folders `logs` | 4 | raw console output |
| folders `probe` | 1 | probe runs with their own settings folders |
| folders `rigs` | 2 | working copies of rig files (Blender files) |
| folders `session` | 2 | working copies made by the window launcher |
| folders `tmp` | 4 | scratch copies and temporary run folders |
| folders `userres* (private settings folders of single runs)` | 3 | scratch |
| files `*.blend` | 6 | Blender files (rig and scene copies; rigs come from the shared test file, see README) |
| files `*.blend1` | 1 | Blender backup files |
| files `*.npz` | 4 | numpy result arrays (binary, large raw per-frame samples) |
| files `*.pre_rv55` | 1 | not text |
| JSON files over 30 KB | 35 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| byte-identical copies | 65 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
results/headless_plain.json  44
results/headless_rigify.json  45
review/out/q1/q1_plain_v53.json  77
review/out/q1/q1_plain_v55.json  77
review/out/q1/q1_rigify_patch.json  105
review/out/q1/q1_rigify_twist10.json  41
review/out/q1/q1_rigify_v53.json  100
review/out/q1/q1_rigify_v55def.json  100
review/out/q1/q1_rigify_v55org.json  100
review/out/q1/q1_rigify_v55org_b.json  109
review/out/q2/q2_rigify_patch.json  32
review/out/q2/q2_rigify_v55org.json  32
review/out/q4/wt_rigify_winread_def.json  153
review/out/q4/wt_rigify_winread_org.json  153
review/out/q4/wt_rigify_win_def.json  152
review/out/q4/wt_rigify_win_org.json  151
review/out/q4/kit_def/r_rigify_v53_def.json  450
review/out/q4/kit_org/r_rigify_v53_org.json  439
review/out/q6/q6_plain_patch.json  289
review/out/q6/q6_plain_v55.json  289
review/out/q6/q6_rigify_patch.json  289
review/out/q6/q6_rigify_v55def.json  159
review/out/q6/q6_rigify_v55org.json  289
review/out/q7/wt_plain_T_v53.json  150
review/out/q7/wt_plain_T_v55.json  150
review/out/q7/wt_plain_Wr_v53.json  45
review/out/q7/wt_plain_Wr_v55.json  46
review/out/q7/wt_plain_W_patch.json  45
review/out/q7/wt_plain_W_v53.json  45
review/out/q7/wt_plain_W_v55.json  46
tests/out/plain_def/headless_plain.json  44
tests/out/rigify_def_v55/headless_rigify.json  45
tests/out/rigify_readorg_v55/headless_rigify.json  46
tests/out/undo/undo_random_plain.json  96
tests/out/undo/undo_random_rigify.json  105
```

## Byte-identical copies (left out = kept file)

```
window/v5_5/code/check_map.py = kit/v5/code/check_map.py
window/v5_5/code/drag_op.py = kit/v5_1/code/drag_op.py
window/v5_5/code/drag_run.py = kit/v4/code/drag_run.py
window/v5_5/code/inspect_rig.py = kit/v4/code/inspect_rig.py
window/v5_5/code/launch_user.py = kit/v6/review/window_v57/code_patch/launch_user.py
window/v5_5/code/make_tables.py = kit/v4/code/make_tables.py
window/v5_5/code/puppet.py = kit/v5_3/code/puppet.py
window/v5_5/code/puppet_tests.py = kit/v4/code/puppet_tests.py
window/v5_5/code/rigtools.py = kit/v4/code/rigtools.py
window/v5_5/code/rig_tests.py = kit/v5/code/rig_tests.py
window/v5_5/code/run_headless.py = kit/v5/code/run_headless.py
window/v5_5/code/solver_study.py = kit/v4/code/solver_study.py
window/v5_5/code/tests_headless.py = kit/v6/review/window_v57/code_patch/tests_headless.py
window/v5_5/code/tests_v54_body.py = kit/v6/review/window_v57/code_patch/tests_v54_body.py
window/v5_5/code/window_setup.py = kit/v6/review/window_v57/code_patch/window_setup.py
window/v5_5/code/win_test.py = kit/v5_3/review/code_window_mem/win_test.py
window/v5_5/code/win_test_v54.py = kit/v6/review/window_v57/code_patch/win_test_v54.py
window/v5_5/code/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
window/v5_5/code/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
window/v5_5/code/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
window/v5_5/code/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
window/v5_5/code/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
window/v5_5/code/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
window/v5_5/code/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
window/v5_5/code/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
window/v5_5/code/solver/solve_puppet.py = kit/v5_3/code/solver/solve_puppet.py
window/v5_5/results/plain_map.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
window/v5_5/review/code_patch/check_map.py = kit/v5/code/check_map.py
window/v5_5/review/code_patch/drag_op.py = kit/v5_1/code/drag_op.py
window/v5_5/review/code_patch/drag_run.py = kit/v4/code/drag_run.py
window/v5_5/review/code_patch/inspect_rig.py = kit/v4/code/inspect_rig.py
window/v5_5/review/code_patch/launch_user.py = kit/v6/review/window_v57/code_patch/launch_user.py
window/v5_5/review/code_patch/make_tables.py = kit/v4/code/make_tables.py
window/v5_5/review/code_patch/puppet.py = kit/v5_3/code/puppet.py
window/v5_5/review/code_patch/puppet_tests.py = kit/v4/code/puppet_tests.py
window/v5_5/review/code_patch/puppet_window.py = window/v5_5/code/puppet_window.py
window/v5_5/review/code_patch/rigtools.py = kit/v4/code/rigtools.py
window/v5_5/review/code_patch/rig_tests.py = kit/v5/code/rig_tests.py
window/v5_5/review/code_patch/run_headless.py = kit/v5/code/run_headless.py
window/v5_5/review/code_patch/solver_study.py = kit/v4/code/solver_study.py
window/v5_5/review/code_patch/tests_headless.py = kit/v6/review/window_v57/code_patch/tests_headless.py
window/v5_5/review/code_patch/tests_v54_body.py = kit/v6/review/window_v57/code_patch/tests_v54_body.py
window/v5_5/review/code_patch/window_setup.py = kit/v6/review/window_v57/code_patch/window_setup.py
window/v5_5/review/code_patch/win_test.py = kit/v5_3/review/code_window_mem/win_test.py
window/v5_5/review/code_patch/win_test_v54.py = kit/v6/review/window_v57/code_patch/win_test_v54.py
window/v5_5/review/code_patch/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
window/v5_5/review/code_patch/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
window/v5_5/review/code_patch/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
window/v5_5/review/code_patch/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
window/v5_5/review/code_patch/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
window/v5_5/review/code_patch/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
window/v5_5/review/code_patch/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
window/v5_5/review/code_patch/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
window/v5_5/review/code_patch/solver/solve_puppet.py = kit/v5_3/code/solver/solve_puppet.py
window/v5_5/tests/out/final/clamp_rigify_v55.json = window/v5_5/tests/out/clamp_rigify_v55a.json
window/v5_5/tests/out/plain_def/plain_map.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
window/v5_5/tests/scripts/rv_autokey.py = window/v5_4/review/scripts/rv_autokey.py
window/v5_5/tests/scripts/rv_clamp.py = window/v5_4/review/scripts/rv_clamp.py
window/v5_5/tests/scripts/rv_file.py = window/v5_4/review/scripts/rv_file.py
window/v5_5/tests/scripts/rv_hand.py = window/v5_4/review/scripts/rv_hand.py
window/v5_5/tests/scripts/rv_launch.py = window/v5_4/review/scripts/rv_launch.py
window/v5_5/tests/scripts/rv_pinframe.py = window/v5_4/review/scripts/rv_pinframe.py
window/v5_5/tests/scripts/rv_undo.py = window/v5_4/review/scripts/rv_undo.py
window/v5_5/tests/space dir/kit copy/launch_user_window.ps1 = window/v5_5/launch_user_window.ps1
window/v5_5/tests/space dir/kit copy/code/launch_user.py = kit/v6/review/window_v57/code_patch/launch_user.py
```

