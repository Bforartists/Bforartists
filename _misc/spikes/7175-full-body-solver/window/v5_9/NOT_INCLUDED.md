# Not included in this folder

Folder: `window/v5_9`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `__pycache__` | 7 | Python caches |
| folders `logs` | 2 | raw console output |
| folders `rigs` | 1 | working copies of rig files (Blender files) |
| folders `scenes` | 1 | Blender scene files |
| folders `session` | 1 | working copies made by the window launcher |
| folders `tmp` | 2 | scratch copies and temporary run folders |
| folders `userres* (private settings folders of single runs)` | 1 | scratch |
| files `*.png` | 2 | pictures over 60 KB (screenshots and large sheets); pictures up to 60 KB are kept |
| JSON files over 30 KB | 6 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| byte-identical copies | 58 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
tests/out/h_plain/bones_plain.json  87
tests/out/h_tool/bones_tool.json  87
tests/out/plain_v59/headless_plain.json  43
tests/out/plain_v59b/headless_plain.json  43
tests/out/rigify_v59/headless_rigify.json  45
tests/out/ta/ta.json  44
```

## Byte-identical copies (left out = kept file)

```
window/v5_9/FIX_REPORT_V5_8.md = window/v5_8/FIX_REPORT_V5_8.md
window/v5_9/code/automap.py = kit/v6/code/automap.py
window/v5_9/code/check_map.py = kit/v6/code/check_map.py
window/v5_9/code/drag_op.py = kit/v5_1/code/drag_op.py
window/v5_9/code/drag_run.py = kit/v4/code/drag_run.py
window/v5_9/code/inspect_rig.py = kit/v4/code/inspect_rig.py
window/v5_9/code/launch_user.py = kit/v6/review/window_v57/code_patch/launch_user.py
window/v5_9/code/make_tables.py = kit/v4/code/make_tables.py
window/v5_9/code/puppet.py = kit/v6/review/code_patch/puppet.py
window/v5_9/code/puppet_tests.py = kit/v4/code/puppet_tests.py
window/v5_9/code/rigtools.py = kit/v4/code/rigtools.py
window/v5_9/code/rig_tests.py = kit/v5/code/rig_tests.py
window/v5_9/code/run_headless.py = kit/v5/code/run_headless.py
window/v5_9/code/solver_study.py = kit/v4/code/solver_study.py
window/v5_9/code/tests_headless.py = window/v5_8/code/tests_headless.py
window/v5_9/code/tests_v54_body.py = kit/v6/review/window_v57/code_patch/tests_v54_body.py
window/v5_9/code/window_setup.py = window/v5_8/code/window_setup.py
window/v5_9/code/win_test.py = kit/v5_3/review/code_window_mem/win_test.py
window/v5_9/code/win_test_v54.py = kit/v6/review/window_v57/code_patch/win_test_v54.py
window/v5_9/code/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
window/v5_9/code/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
window/v5_9/code/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
window/v5_9/code/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
window/v5_9/code/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
window/v5_9/code/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
window/v5_9/code/solver/skel_gen.py = kit/v6/code/solver/skel_gen.py
window/v5_9/code/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
window/v5_9/code/solver/solve_puppet.py = kit/v6/review/code_patch/solver/solve_puppet.py
window/v5_9/tests/out/plain_v59/plain_map.json = kit/v6/results/am2_v6/map_plain_43544.json
window/v5_9/tests/out/plain_v59b/plain_map.json = kit/v6/results/am2_v6/map_plain_43544.json
window/v5_9/tests/rv/q1_fixA.py = window/v5_8/tests/rv/q1_fixA.py
window/v5_9/tests/rv/q2_pins.py = window/v5_5/review/scripts/q2_pins.py
window/v5_9/tests/rv/q2_pins56.py = window/v5_8/tests/rv/q2_pins56.py
window/v5_9/tests/rv/q3_sidebar.py = window/v5_6/tests/rv/q3_sidebar.py
window/v5_9/tests/rv/q5_launch.py = window/v5_5/review/scripts/q5_launch.py
window/v5_9/tests/rv/q6_random.py = window/v5_8/tests/rv/q6_random.py
window/v5_9/tests/rv/q8_overlay.py = window/v5_8/tests/rv/q8_overlay.py
window/v5_9/tests/rv/q8_tints.py = window/v5_6/tests/rv/q8_tints.py
window/v5_9/tests/rv/r5.py = window/v5_8/tests/rv/r5.py
window/v5_9/tests/scripts/a_common.py = window/v5_8/tests/scripts/a_common.py
window/v5_9/tests/scripts/a_cost.py = window/v5_7/review/scripts/a_cost.py
window/v5_9/tests/scripts/a_drag.py = window/v5_7/review/scripts/a_drag.py
window/v5_9/tests/scripts/a_overlay.py = window/v5_7/review/scripts/a_overlay.py
window/v5_9/tests/scripts/a_pick.py = window/v5_7/review/scripts/a_pick.py
window/v5_9/tests/scripts/b_bake.py = window/v5_8/tests/scripts/b_bake.py
window/v5_9/tests/scripts/b_hold.py = window/v5_8/tests/scripts/b_hold.py
window/v5_9/tests/scripts/b_leave.py = window/v5_8/tests/scripts/b_leave.py
window/v5_9/tests/scripts/b_override.py = window/v5_8/tests/scripts/b_override.py
window/v5_9/tests/scripts/b_ranges.py = window/v5_8/tests/scripts/b_ranges.py
window/v5_9/tests/scripts/b_rigik.py = window/v5_8/tests/scripts/b_rigik.py
window/v5_9/tests/scripts/rvw.py = window/v5_8/tests/scripts/rvw.py
window/v5_9/tests/scripts/r_ov.py = window/v5_8/tests/scripts/r_ov.py
window/v5_9/tests/scripts/r_q5l.py = window/v5_8/tests/scripts/r_q5l.py
window/v5_9/tests/scripts/r_q6r.py = window/v5_8/tests/scripts/r_q6r.py
window/v5_9/tests/scripts/r_r5.py = window/v5_8/tests/rv/r5.py
window/v5_9/tests/scripts/r_wt6.py = window/v5_8/tests/scripts/r_wt6.py
window/v5_9/tests/scripts/v6/dh.py = kit/v6_1/tests/dh.py
window/v5_9/tests/scripts/v6/scen5.py = kit/v5/scripts/scen5.py
```

