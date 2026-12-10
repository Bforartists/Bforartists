# Not included in this folder

Folder: `variety/tube`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `__pycache__` | 5 | Python caches |
| folders `logs` | 2 | raw console output |
| folders `tmp` | 2 | scratch copies and temporary run folders |
| files `*.blend` | 13 | Blender files (rig and scene copies; rigs come from the shared test file, see README) |
| files `*.npz` | 37 | numpy result arrays (binary, large raw per-frame samples) |
| JSON files over 30 KB | 26 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| byte-identical copies | 20 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
results/bend_C2_a.json  45
results/bend_SN_a.json  53
results/bend_T12_a.json  50
results/matrix_C1_base.json  53
results/matrix_C2_base.json  55
results/matrix_SN_base.json  65
results/matrix_T12_base.json  59
results/tasks_C1_base.json  122
results/tasks_C1_rootsoft.json  111
results/tasks_C2_base.json  104
results/tasks_C2_rootsoft.json  99
results/tasks_C3_base.json  98
results/tasks_C4_base.json  50
results/tasks_SN_base.json  109
results/tasks_SN_share.json  124
results/tasks_T12_base.json  109
results/tasks_T12_rootsoft.json  105
results/tasks_T12_share.json  123
results/tasks_T12_sharew1.json  101
review/out/rv_C2_blind_base.json  80
review/out/rv_C2_blind_rootg3.json  80
review/out/rv_C2_blind_sw3.json  81
review/out/rv_T12_blind_base.json  87
review/out/rv_T12_blind_rootg3.json  87
review/out/rv_T12_blind_sw1.json  91
review/out/rv_T12_blind_sw3.json  97
```

## Byte-identical copies (left out = kept file)

```
variety/tube/review/code_patch/kit/check_map.py = kit/v5/code/check_map.py
variety/tube/review/code_patch/kit/drag_op.py = kit/v5_1/code/drag_op.py
variety/tube/review/code_patch/kit/drag_run.py = kit/v4/code/drag_run.py
variety/tube/review/code_patch/kit/inspect_rig.py = kit/v4/code/inspect_rig.py
variety/tube/review/code_patch/kit/make_tables.py = kit/v4/code/make_tables.py
variety/tube/review/code_patch/kit/puppet_tests.py = kit/v4/code/puppet_tests.py
variety/tube/review/code_patch/kit/rigtools.py = kit/v4/code/rigtools.py
variety/tube/review/code_patch/kit/rig_tests.py = kit/v5/code/rig_tests.py
variety/tube/review/code_patch/kit/run_headless.py = kit/v5/code/run_headless.py
variety/tube/review/code_patch/kit/solver_study.py = kit/v4/code/solver_study.py
variety/tube/review/code_patch/kit/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
variety/tube/review/code_patch/kit/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
variety/tube/review/code_patch/kit/solver/solve_puppet.py = kit/v5_3/code/solver/solve_puppet.py
variety/tube/review/maps/SN.json = variety/tube/maps/SN.json
variety/tube/review/maps/SN__check.json = variety/tube/maps/SN__check.json
variety/tube/review/maps/SN__tentacle.json = variety/tube/maps/SN__tentacle.json
variety/tube/review/maps/T12.json = variety/tube/maps/T12.json
variety/tube/review/maps/T12__check.json = variety/tube/maps/T12__check.json
variety/tube/review/maps/T12__tentacle.json = variety/tube/maps/T12__tentacle.json
variety/tube/scripts/scen5.py = kit/v5/scripts/scen5.py
```

