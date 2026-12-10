# Not included in this folder

Folder: `kit/v4_1`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `__pycache__` | 3 | Python caches |
| folders `_exploratory` | 1 | exploration runs, not cited |
| folders `logs` | 2 | raw console output |
| folders `tmp` | 2 | scratch copies and temporary run folders |
| folders `userres* (private settings folders of single runs)` | 22 | scratch |
| JSON files over 30 KB | 15 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| byte-identical copies | 22 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
kit_v4_1/results/pinned_rig_pinned.json  290
kit_v4_1/results/t1_t2_fit_shift_mesh.json  115
kit_v4_1/results/touch_rig_touch.json  262
results/SUMMARY_V3_V4_V41.json  92
results/v3_fit/t1_t2_fit_shift_mesh.json  115
results/v3_pinned/pinned_rig_pinned.json  290
results/v3_touch/touch_rig_touch.json  291
results/v4_1L_pinned/pinned_rig_pinned.json  290
results/v4_1L_touch/touch_rig_touch.json  262
results/v4_1_fit/t1_t2_fit_shift_mesh.json  115
results/v4_1_pinned/pinned_rig_pinned.json  290
results/v4_1_touch/touch_rig_touch.json  262
results/v4_fit/t1_t2_fit_shift_mesh.json  115
results/v4_pinned/pinned_rig_pinned.json  290
results/v4_touch/touch_rig_touch.json  282
```

## Byte-identical copies (left out = kept file)

```
kit/v4_1/code/check_map.py = kit/v4/code/check_map.py
kit/v4_1/code/drag_op.py = kit/v4/code/drag_op.py
kit/v4_1/code/drag_run.py = kit/v4/code/drag_run.py
kit/v4_1/code/inspect_rig.py = kit/v4/code/inspect_rig.py
kit/v4_1/code/make_tables.py = kit/v4/code/make_tables.py
kit/v4_1/code/puppet_tests.py = kit/v4/code/puppet_tests.py
kit/v4_1/code/rigtools.py = kit/v4/code/rigtools.py
kit/v4_1/code/run_headless.py = kit/v4/code/run_headless.py
kit/v4_1/code/solver_study.py = kit/v4/code/solver_study.py
kit/v4_1/code/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
kit/v4_1/code/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
kit/v4_1/code/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
kit/v4_1/code/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
kit/v4_1/code/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
kit/v4_1/code/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
kit/v4_1/code/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
kit/v4_1/kit_v4_1/results/check_map_run.json = kit/v4_1/kit_v4_1/results/check_map.json
kit/v4_1/kit_v4_1/results/rig_inspect.txt = kit/v4/kit_v3/results/rig_inspect.txt
kit/v4_1/ref_scripts/t_touch.py = kit/v4/ref_scripts/t_touch.py
kit/v4_1/results/v3_check/check_map.json = kit/v4/kit_v3/results/check_map.json
kit/v4_1/results/v4_1_check/check_map.json = kit/v4_1/kit_v4_1/results/check_map.json
kit/v4_1/results/v4_check/check_map.json = kit/v4/kit_v4/results/check_map.json
```

