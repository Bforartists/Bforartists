# Not included in this folder

Folder: `variety/cloudrig`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `__pycache__` | 6 | Python caches |
| folders `logs` | 2 | raw console output |
| folders `tmp` | 1 | scratch copies and temporary run folders |
| files `*.blend` | 2 | Blender files (rig and scene copies; rigs come from the shared test file, see README) |
| files `*.npz` | 39 | numpy result arrays (binary, large raw per-frame samples) |
| files `*.png` | 9 | pictures over 60 KB (screenshots and large sheets); pictures up to 60 KB are kept |
| JSON files over 30 KB | 14 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| byte-identical copies | 44 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
results/dbg/r_cloudrig_v53_dbg6.json  33
results/dbg/r_cloudrig_v53_dbgfk.json  274
results/tasks/r_cloudrig_v53_fk_LIKOR.json  449
results/tasks/r_cloudrig_v53_fk_LIKORc.json  460
results/tasks/r_cloudrig_v53_stored_LIKOR.json  437
results/tasks/r_cloudrig_v53_stored_LIKORc.json  441
results/tasks/r_cloudrig_v53_stored_Tweak.json  461
results/tasks/r_rigify_v53_fk_rigify.json  432
review/out/long_fk_c.json  41
review/out/long_st_c.json  33
review/out/long_st_ch.json  33
review/out/share_rigify.json  71
review/out/share_stored.json  67
review/out/rig_t01/r_rigify_v53_rigT01.json  75
```

## Byte-identical copies (left out = kept file)

```
variety/cloudrig/check/rig_inspect.txt = kit/v4_1_engines/cloudrig/kit_v3_LIKO/results/rig_inspect.txt
variety/cloudrig/check/chk_LIKOR_stored/check_map.json = variety/cloudrig/check/c1/check_map.json
variety/cloudrig/maps/cloudrig__biped_light__LIKOR.json = kit/v4_1_engines/cloudrig/maps/cloudrig__biped_light__LIKOR.json
variety/cloudrig/maps/cloudrig__biped_light__LIKOR_v41copy.json = kit/v4_1_engines/cloudrig/maps/cloudrig__biped_light__LIKOR.json
variety/cloudrig/maps/cloudrig__biped_light__T_weak.json = kit/v4_1_engines/cloudrig/maps/cloudrig__biped_light__T.json
variety/cloudrig/review/code_patch/check_map.py = kit/v5/code/check_map.py
variety/cloudrig/review/code_patch/drag_op.py = kit/v5_1/code/drag_op.py
variety/cloudrig/review/code_patch/drag_run.py = kit/v4/code/drag_run.py
variety/cloudrig/review/code_patch/inspect_rig.py = kit/v4/code/inspect_rig.py
variety/cloudrig/review/code_patch/make_tables.py = kit/v4/code/make_tables.py
variety/cloudrig/review/code_patch/puppet.py = kit/v5_3/code/puppet.py
variety/cloudrig/review/code_patch/puppet_tests.py = kit/v4/code/puppet_tests.py
variety/cloudrig/review/code_patch/rigtools.py = kit/v4/code/rigtools.py
variety/cloudrig/review/code_patch/rig_tests.py = kit/v5/code/rig_tests.py
variety/cloudrig/review/code_patch/run_headless.py = kit/v5/code/run_headless.py
variety/cloudrig/review/code_patch/solver_study.py = kit/v4/code/solver_study.py
variety/cloudrig/review/code_patch/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
variety/cloudrig/review/code_patch/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
variety/cloudrig/review/code_patch/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
variety/cloudrig/review/code_patch/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
variety/cloudrig/review/code_patch/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
variety/cloudrig/review/code_patch/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
variety/cloudrig/review/code_patch/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
variety/cloudrig/review/code_patch/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
variety/cloudrig/review/code_swing/check_map.py = kit/v5/code/check_map.py
variety/cloudrig/review/code_swing/drag_op.py = kit/v5_1/code/drag_op.py
variety/cloudrig/review/code_swing/drag_run.py = kit/v4/code/drag_run.py
variety/cloudrig/review/code_swing/inspect_rig.py = kit/v4/code/inspect_rig.py
variety/cloudrig/review/code_swing/make_tables.py = kit/v4/code/make_tables.py
variety/cloudrig/review/code_swing/puppet.py = kit/v5_3/code/puppet.py
variety/cloudrig/review/code_swing/puppet_tests.py = kit/v4/code/puppet_tests.py
variety/cloudrig/review/code_swing/rigtools.py = kit/v4/code/rigtools.py
variety/cloudrig/review/code_swing/rig_tests.py = kit/v5/code/rig_tests.py
variety/cloudrig/review/code_swing/run_headless.py = kit/v5/code/run_headless.py
variety/cloudrig/review/code_swing/solver_study.py = kit/v4/code/solver_study.py
variety/cloudrig/review/code_swing/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
variety/cloudrig/review/code_swing/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
variety/cloudrig/review/code_swing/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
variety/cloudrig/review/code_swing/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
variety/cloudrig/review/code_swing/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
variety/cloudrig/review/code_swing/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
variety/cloudrig/review/code_swing/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
variety/cloudrig/review/code_swing/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
variety/cloudrig/review/maps/LIKORch_tw.json = variety/cloudrig/maps/cloudrig__biped_light__LIKORch_tw.json
```

