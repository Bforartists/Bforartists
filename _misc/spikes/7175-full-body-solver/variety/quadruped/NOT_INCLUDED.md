# Not included in this folder

Folder: `variety/quadruped`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `__pycache__` | 4 | Python caches |
| folders `logs` | 2 | raw console output |
| folders `rigs` | 1 | working copies of rig files (Blender files) |
| folders `tmp` | 2 | scratch copies and temporary run folders |
| files `*.blend` | 3 | Blender files (rig and scene copies; rigs come from the shared test file, see README) |
| files `*.npz` | 72 | numpy result arrays (binary, large raw per-frame samples) |
| files `*.png` | 10 | pictures over 60 KB (screenshots and large sheets); pictures up to 60 KB are kept |
| JSON files over 30 KB | 19 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| byte-identical copies | 31 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
out/src_dog.json  175
out/auto/r_auto_v53_tasks.json  503
out/c1/r_plain_v53_tasks.json  488
out/dbg/r_plain_v53_dbg2.json  39
out/dbg/r_rigify_v53_dbgr.json  43
out/plain/r_plain_v53_tasks.json  482
out/rigify/r_rigify_v53_tasks.json  493
review/out/auto1/r_auto_v53_tasks.json  705
review/out/auto2/r_auto_v53_tasks.json  481
review/out/auto2b/r_auto_v53_tasks.json  691
review/out/auto2v3/r_auto_v53_tasks.json  684
review/out/biped_auto2/r_plain_v53_bt.json  148
review/out/biped_auto2v2/r_plain_v53_bt.json  150
review/out/biped_auto2v3/r_plain_v53_bt.json  149
review/out/biped_carrier/r_plain_v53_bt.json  151
review/out/biped_old/r_plain_v53_bt.json  151
review/out/hand/r_plain_v53_tasks.json  482
review/out/hand2/r_plain_v53_tasks.json  689
review/out/tasks_carrier/r_plain_v53_tasks.json  688
```

## Byte-identical copies (left out = kept file)

```
variety/quadruped/review/code_carrier/check_map.py = kit/v5/code/check_map.py
variety/quadruped/review/code_carrier/drag_op.py = kit/v5_1/code/drag_op.py
variety/quadruped/review/code_carrier/drag_run.py = kit/v4/code/drag_run.py
variety/quadruped/review/code_carrier/inspect_rig.py = kit/v4/code/inspect_rig.py
variety/quadruped/review/code_carrier/make_tables.py = kit/v4/code/make_tables.py
variety/quadruped/review/code_carrier/puppet.py = kit/v5_3/code/puppet.py
variety/quadruped/review/code_carrier/puppet_tests.py = kit/v4/code/puppet_tests.py
variety/quadruped/review/code_carrier/rigtools.py = kit/v4/code/rigtools.py
variety/quadruped/review/code_carrier/rig_tests.py = kit/v5/code/rig_tests.py
variety/quadruped/review/code_carrier/run_headless.py = kit/v5/code/run_headless.py
variety/quadruped/review/code_carrier/solver_study.py = kit/v4/code/solver_study.py
variety/quadruped/review/code_carrier/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
variety/quadruped/review/code_carrier/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
variety/quadruped/review/code_carrier/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
variety/quadruped/review/code_carrier/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
variety/quadruped/review/code_carrier/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
variety/quadruped/review/code_carrier/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
variety/quadruped/review/code_carrier/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
variety/quadruped/review/code_carrier/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
variety/quadruped/review/maps/A_auto1.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
variety/quadruped/review/maps/A_auto2_final.json = variety/quadruped/review/maps/A3_auto2.json
variety/quadruped/review/maps/A_auto2_v2.json = variety/quadruped/review/maps/A_auto2.json
variety/quadruped/review/maps/dog_auto2_final.json = variety/quadruped/review/maps/dog3_auto2.json
variety/quadruped/review/maps/dog_auto2_lr110.json = variety/quadruped/review/maps/dog_auto2.json
variety/quadruped/review/maps/dog_auto2_v1.json = variety/quadruped/review/maps/dog_auto2.json
variety/quadruped/review/maps/dog_auto2_v2.json = variety/quadruped/review/maps/dog_auto2.json
variety/quadruped/review/out/biped_auto2/map_plain_11848.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
variety/quadruped/review/out/biped_auto2v2/map_plain_38076.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
variety/quadruped/review/out/biped_auto2v3/map_plain_38764.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
variety/quadruped/review/out/biped_carrier/map_plain_34312.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
variety/quadruped/review/out/biped_old/map_plain_5016.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
```

