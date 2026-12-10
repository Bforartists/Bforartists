# Not included in this folder

Folder: `window/v5_4`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `__pycache__` | 5 | Python caches |
| folders `logs` | 2 | raw console output |
| folders `rigs` | 1 | working copies of rig files (Blender files) |
| folders `screens` | 1 | screenshots of windows (large; may show the desktop) |
| folders `session` | 1 | working copies made by the window launcher |
| folders `tmp` | 2 | scratch copies and temporary run folders |
| folders `userres* (private settings folders of single runs)` | 8 | scratch |
| files `*.blend` | 1 | Blender files (rig and scene copies; rigs come from the shared test file, see README) |
| JSON files over 30 KB | 10 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| byte-identical copies | 37 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
results/headless_plain.json  44
results/headless_rigify.json  44
review/out/undo_random_plain.json  200
review/out/undo_random_rigify.json  209
review/out/patch_undo/undo_random_plain.json  76
review/out/patch_undo/undo_random_rigify.json  80
review/out/th_patch_plain/headless_plain.json  44
review/out/th_patch_rigify/headless_rigify.json  45
review/out/th_plain/headless_plain.json  44
review/out/th_rigify/headless_rigify.json  44
```

## Byte-identical copies (left out = kept file)

```
window/v5_4/code/check_map.py = kit/v5/code/check_map.py
window/v5_4/code/drag_op.py = kit/v5_1/code/drag_op.py
window/v5_4/code/drag_run.py = kit/v4/code/drag_run.py
window/v5_4/code/inspect_rig.py = kit/v4/code/inspect_rig.py
window/v5_4/code/make_tables.py = kit/v4/code/make_tables.py
window/v5_4/code/puppet.py = kit/v5_3/code/puppet.py
window/v5_4/code/puppet_tests.py = kit/v4/code/puppet_tests.py
window/v5_4/code/rigtools.py = kit/v4/code/rigtools.py
window/v5_4/code/rig_tests.py = kit/v5/code/rig_tests.py
window/v5_4/code/run_headless.py = kit/v5/code/run_headless.py
window/v5_4/code/solver_study.py = kit/v4/code/solver_study.py
window/v5_4/code/tests_v54_body.py = kit/v6/review/window_v57/code_patch/tests_v54_body.py
window/v5_4/code/win_test.py = kit/v5_3/review/code_window_mem/win_test.py
window/v5_4/code/win_test_v54.py = kit/v6/review/window_v57/code_patch/win_test_v54.py
window/v5_4/code/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
window/v5_4/code/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
window/v5_4/code/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
window/v5_4/code/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
window/v5_4/code/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
window/v5_4/code/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
window/v5_4/code/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
window/v5_4/code/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
window/v5_4/code/solver/solve_puppet.py = kit/v5_3/code/solver/solve_puppet.py
window/v5_4/results/plain_map.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
window/v5_4/results/after/plain_map.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
window/v5_4/results/before/plain_map.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
window/v5_4/review/code_patch/puppet.py = kit/v5_3/code/puppet.py
window/v5_4/review/code_patch/rigtools.py = kit/v4/code/rigtools.py
window/v5_4/review/code_patch/tests_headless.py = window/v5_4/code/tests_headless.py
window/v5_4/review/code_patch/tests_v54_body.py = kit/v6/review/window_v57/code_patch/tests_v54_body.py
window/v5_4/review/code_patch/window_setup.py = window/v5_4/code/window_setup.py
window/v5_4/review/code_patch/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
window/v5_4/review/code_patch/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
window/v5_4/review/code_patch/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
window/v5_4/review/code_patch/solver/solve_puppet.py = kit/v5_3/code/solver/solve_puppet.py
window/v5_4/review/out/th_patch_plain/plain_map.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
window/v5_4/review/out/th_plain/plain_map.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
```

