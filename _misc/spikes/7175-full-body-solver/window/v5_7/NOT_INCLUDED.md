# Not included in this folder

Folder: `window/v5_7`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `__pycache__` | 6 | Python caches |
| folders `logs` | 4 | raw console output |
| folders `old_v56_results` | 1 | scratch / superseded material |
| folders `probe` | 1 | probe runs with their own settings folders |
| folders `rigs` | 1 | working copies of rig files (Blender files) |
| folders `session` | 1 | working copies made by the window launcher |
| folders `tmp` | 4 | scratch copies and temporary run folders |
| folders `userres* (private settings folders of single runs)` | 2 | scratch |
| files `*.blend` | 8 | Blender files (rig and scene copies; rigs come from the shared test file, see README) |
| files `*.blend1` | 2 | Blender backup files |
| files `*.png` | 3 | pictures over 60 KB (screenshots and large sheets); pictures up to 60 KB are kept |
| files `*.pre_rv56` | 3 | not text |
| files `*.pre_rv57` | 2 | not text |
| JSON files over 30 KB | 32 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| byte-identical copies | 108 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
results/headless_plain.json  44
results/headless_rigify.json  45
review/out/a_drag_plain_a_drag_plain.json  157
review/out/a_drag_plain_a_drag_t.json  48
review/out/a_drag_plain_pa_drag_plain.json  157
review/out/a_drag_rigify_a_drag_rigify.json  119
review/out/a_drag_rigify_pa_drag_rigify.json  119
review/out/a_pic_a_pic_plain_patch.json  60
review/out/a_pic_a_pic_plain_v57.json  60
review/out/a_pic_a_pic_rigify.json  59
review/out/insp_insp_arp.json  48
review/out/insp_insp_rigify.json  289
review/out/r_q6_plain_pr_q6h_plain.json  113
review/out/r_q6_plain_pr_q6_plain.json  219
review/out/r_q6_plain_r_q6h_plain.json  105
review/out/r_q6_plain_r_q6_plain.json  219
review/out/r_q6_rigify_pr_q6h_rigify.json  108
review/out/r_q6_rigify_pr_q6_rigify.json  219
review/out/r_q6_rigify_r_q6h_rigify.json  99
review/out/r_q6_rigify_r_q6_rigify.json  219
review/out/b_files/holders_plain.blend.json  92
review/out/b_files/holders_rigify_allowgen.blend.json  747
review/out/b_files/holders_tube.blend.json  31
review/out/merged_patch/b_files/holders_tube.blend.json  31
review/out/r_hl_plain/headless_plain.json  44
review/out/r_hl_p_plain/headless_plain.json  44
review/out/r_hl_p_rigify_readorg/headless_rigify.json  45
review/out/r_hl_rigify_readorg/headless_rigify.json  45
tests/out/hl_plain/headless_plain.json  44
tests/out/hl_rigify_readorg/headless_rigify.json  45
tests/rv_run/out/q6_plain_q6plain.json  252
tests/rv_run/out/q6_rigify_q6rigify.json  247
```

## Byte-identical copies (left out = kept file)

```
window/v5_7/code/check_map.py = kit/v5/code/check_map.py
window/v5_7/code/drag_op.py = kit/v5_1/code/drag_op.py
window/v5_7/code/drag_run.py = kit/v4/code/drag_run.py
window/v5_7/code/inspect_rig.py = kit/v4/code/inspect_rig.py
window/v5_7/code/launch_user.py = kit/v6/review/window_v57/code_patch/launch_user.py
window/v5_7/code/make_tables.py = kit/v4/code/make_tables.py
window/v5_7/code/puppet.py = kit/v5_3/code/puppet.py
window/v5_7/code/puppet_tests.py = kit/v4/code/puppet_tests.py
window/v5_7/code/puppet_v57.py = kit/v6/review/window_v57/code_patch/puppet_v57.py
window/v5_7/code/puppet_window.py = kit/v6/review/window_v57/code_patch/puppet_window.py
window/v5_7/code/rigtools.py = kit/v4/code/rigtools.py
window/v5_7/code/rig_tests.py = kit/v5/code/rig_tests.py
window/v5_7/code/run_headless.py = kit/v5/code/run_headless.py
window/v5_7/code/solver_study.py = kit/v4/code/solver_study.py
window/v5_7/code/tests_headless.py = kit/v6/review/window_v57/code_patch/tests_headless.py
window/v5_7/code/tests_v54_body.py = kit/v6/review/window_v57/code_patch/tests_v54_body.py
window/v5_7/code/window_setup.py = kit/v6/review/window_v57/code_patch/window_setup.py
window/v5_7/code/win_test.py = kit/v5_3/review/code_window_mem/win_test.py
window/v5_7/code/win_test_v54.py = kit/v6/review/window_v57/code_patch/win_test_v54.py
window/v5_7/code/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
window/v5_7/code/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
window/v5_7/code/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
window/v5_7/code/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
window/v5_7/code/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
window/v5_7/code/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
window/v5_7/code/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
window/v5_7/code/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
window/v5_7/code/solver/solve_puppet.py = kit/v5_3/code/solver/solve_puppet.py
window/v5_7/results/plain_map.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
window/v5_7/review/code_patch/code/check_map.py = kit/v5/code/check_map.py
window/v5_7/review/code_patch/code/drag_op.py = kit/v5_1/code/drag_op.py
window/v5_7/review/code_patch/code/drag_run.py = kit/v4/code/drag_run.py
window/v5_7/review/code_patch/code/inspect_rig.py = kit/v4/code/inspect_rig.py
window/v5_7/review/code_patch/code/launch_user.py = kit/v6/review/window_v57/code_patch/launch_user.py
window/v5_7/review/code_patch/code/make_tables.py = kit/v4/code/make_tables.py
window/v5_7/review/code_patch/code/puppet.py = kit/v5_3/code/puppet.py
window/v5_7/review/code_patch/code/puppet_tests.py = kit/v4/code/puppet_tests.py
window/v5_7/review/code_patch/code/puppet_v57.py = kit/v6/review/window_v57/code_patch/puppet_v57.py
window/v5_7/review/code_patch/code/rigtools.py = kit/v4/code/rigtools.py
window/v5_7/review/code_patch/code/rig_tests.py = kit/v5/code/rig_tests.py
window/v5_7/review/code_patch/code/run_headless.py = kit/v5/code/run_headless.py
window/v5_7/review/code_patch/code/solver_study.py = kit/v4/code/solver_study.py
window/v5_7/review/code_patch/code/tests_headless.py = kit/v6/review/window_v57/code_patch/tests_headless.py
window/v5_7/review/code_patch/code/tests_v54_body.py = kit/v6/review/window_v57/code_patch/tests_v54_body.py
window/v5_7/review/code_patch/code/window_setup.py = kit/v6/review/window_v57/code_patch/window_setup.py
window/v5_7/review/code_patch/code/win_test.py = kit/v5_3/review/code_window_mem/win_test.py
window/v5_7/review/code_patch/code/win_test_v54.py = kit/v6/review/window_v57/code_patch/win_test_v54.py
window/v5_7/review/code_patch/code/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
window/v5_7/review/code_patch/code/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
window/v5_7/review/code_patch/code/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
window/v5_7/review/code_patch/code/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
window/v5_7/review/code_patch/code/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
window/v5_7/review/code_patch/code/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
window/v5_7/review/code_patch/code/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
window/v5_7/review/code_patch/code/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
window/v5_7/review/code_patch/code/solver/solve_puppet.py = kit/v5_3/code/solver/solve_puppet.py
window/v5_7/review/code_patch_b/code/check_map.py = kit/v5/code/check_map.py
window/v5_7/review/code_patch_b/code/drag_op.py = kit/v5_1/code/drag_op.py
window/v5_7/review/code_patch_b/code/drag_run.py = kit/v4/code/drag_run.py
window/v5_7/review/code_patch_b/code/inspect_rig.py = kit/v4/code/inspect_rig.py
window/v5_7/review/code_patch_b/code/launch_user.py = kit/v6/review/window_v57/code_patch/launch_user.py
window/v5_7/review/code_patch_b/code/make_tables.py = kit/v4/code/make_tables.py
window/v5_7/review/code_patch_b/code/puppet.py = kit/v5_3/code/puppet.py
window/v5_7/review/code_patch_b/code/puppet_tests.py = kit/v4/code/puppet_tests.py
window/v5_7/review/code_patch_b/code/rigtools.py = kit/v4/code/rigtools.py
window/v5_7/review/code_patch_b/code/rig_tests.py = kit/v5/code/rig_tests.py
window/v5_7/review/code_patch_b/code/run_headless.py = kit/v5/code/run_headless.py
window/v5_7/review/code_patch_b/code/solver_study.py = kit/v4/code/solver_study.py
window/v5_7/review/code_patch_b/code/tests_headless.py = kit/v6/review/window_v57/code_patch/tests_headless.py
window/v5_7/review/code_patch_b/code/tests_v54_body.py = kit/v6/review/window_v57/code_patch/tests_v54_body.py
window/v5_7/review/code_patch_b/code/window_setup.py = kit/v6/review/window_v57/code_patch/window_setup.py
window/v5_7/review/code_patch_b/code/win_test.py = kit/v5_3/review/code_window_mem/win_test.py
window/v5_7/review/code_patch_b/code/win_test_v54.py = kit/v6/review/window_v57/code_patch/win_test_v54.py
window/v5_7/review/code_patch_b/code/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
window/v5_7/review/code_patch_b/code/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
window/v5_7/review/code_patch_b/code/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
window/v5_7/review/code_patch_b/code/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
window/v5_7/review/code_patch_b/code/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
window/v5_7/review/code_patch_b/code/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
window/v5_7/review/code_patch_b/code/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
window/v5_7/review/code_patch_b/code/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
window/v5_7/review/code_patch_b/code/solver/solve_puppet.py = kit/v5_3/code/solver/solve_puppet.py
window/v5_7/review/out/a_overlay_plain_patch.json = window/v5_7/review/out/a_overlay_plain.json
window/v5_7/review/out/merged_patch/b_rigik.json = window/v5_7/review/out/b_patch/b_rigik.json
window/v5_7/review/out/r_hl_plain/plain_map.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
window/v5_7/review/out/r_hl_p_plain/plain_map.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
window/v5_7/review/scripts/r_r5.py = window/v5_5/review/scripts/r5.py
window/v5_7/tests/out/hl_plain/plain_map.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
window/v5_7/tests/rv/q1_fixA.py = window/v5_5/review/scripts/q1_fixA.py
window/v5_7/tests/rv/q2_pins.py = window/v5_5/review/scripts/q2_pins.py
window/v5_7/tests/rv/q2_pins56.py = window/v5_6/tests/rv/q2_pins56.py
window/v5_7/tests/rv/q3_sidebar.py = window/v5_6/tests/rv/q3_sidebar.py
window/v5_7/tests/rv/q5_launch.py = window/v5_5/review/scripts/q5_launch.py
window/v5_7/tests/rv/q6_random.py = window/v5_6/tests/rv/q6_random.py
window/v5_7/tests/rv/q8_overlay.py = window/v5_5/review/scripts/q8_overlay.py
window/v5_7/tests/rv/q8_tints.py = window/v5_6/tests/rv/q8_tints.py
window/v5_7/tests/rv/r5.py = window/v5_5/review/scripts/r5.py
window/v5_7/tests/scripts/rv_autokey.py = window/v5_4/review/scripts/rv_autokey.py
window/v5_7/tests/scripts/rv_clamp.py = window/v5_4/review/scripts/rv_clamp.py
window/v5_7/tests/scripts/rv_common.py = window/v5_6/tests/scripts/rv_common.py
window/v5_7/tests/scripts/rv_file.py = window/v5_4/review/scripts/rv_file.py
window/v5_7/tests/scripts/rv_hand.py = window/v5_4/review/scripts/rv_hand.py
window/v5_7/tests/scripts/rv_launch.py = window/v5_4/review/scripts/rv_launch.py
window/v5_7/tests/scripts/rv_pinframe.py = window/v5_4/review/scripts/rv_pinframe.py
window/v5_7/tests/scripts/rv_undo.py = window/v5_4/review/scripts/rv_undo.py
window/v5_7/tests/scripts/t_map.py = window/v5_5/tests/scripts/t_map.py
window/v5_7/tests/scripts/t_misc.py = window/v5_5/tests/scripts/t_misc.py
window/v5_7/tests/scripts/t_pins.py = window/v5_5/tests/scripts/t_pins.py
```

