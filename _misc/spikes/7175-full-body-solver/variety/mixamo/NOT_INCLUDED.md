# Not included in this folder

Folder: `variety/mixamo`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `__pycache__` | 3 | Python caches |
| folders `logs` | 2 | raw console output |
| folders `tmp` | 2 | scratch copies and temporary run folders |
| files `*.blend` | 3 | Blender files (rig and scene copies; rigs come from the shared test file, see README) |
| files `*.npz` | 92 | numpy result arrays (binary, large raw per-frame samples) |
| files `*.png` | 10 | pictures over 60 KB (screenshots and large sheets); pictures up to 60 KB are kept |
| JSON files over 30 KB | 37 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| byte-identical copies | 23 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
results/bare/r_plain_v53_all.json  429
results/ik/r_mixamo_v53_ik.json  420
results/tasks/r_mixamo_v53_all.json  421
results/tasks2/r_mixamo_v53_all2.json  420
results/tasks_rigify/r_rigify_v53_all.json  425
results/xtasks/r_mixamo_v53_x.json  142
results/xtasks2/r_mixamo_v53_x2.json  142
review/out/w1_b12/r_mixamo_v53_b12.json  174
review/out/w1_b20/r_mixamo_v53_b20.json  175
review/out/w1_base/r_mixamo_v53_base.json  170
review/out/w1_min3/r_mixamo_v53_min3.json  170
review/out/w2_bx/r_mixamo_v53_bx.json  34
review/out/w2_mct/r_mixamo_v53_mct.json  50
review/out/w2_mcx/r_mixamo_v53_mcx.json  32
review/out/w3_anat/r_mixamo_v53_t_anat.json  50
review/out/w3_anat/r_mixamo_v53_x_anat.json  30
review/out/w3_anatnh/r_mixamo_v53_t_anatnh.json  50
review/out/w3_anatnh/r_mixamo_v53_x_anatnh.json  43
review/out/w3_base/r_mixamo_v53_t_base.json  50
review/out/w3_base/r_mixamo_v53_x_base.json  31
review/out/w3_nohold/r_mixamo_v53_t_nohold.json  50
review/out/w3_nohold/r_mixamo_v53_x_nohold.json  43
review/out/w3_sp08/r_mixamo_v53_t_sp08.json  50
review/out/w3_sp08/r_mixamo_v53_x_sp08.json  31
review/out/w3_stiff/r_mixamo_v53_t_stiff.json  50
review/out/w3_stiff/r_mixamo_v53_x_stiff.json  31
review/out/w6_base/r_mixamo_v53_base.json  433
review/out/w6_base/r_mixamo_v53_basex.json  147
review/out/w6_cand/r_mixamo_v53_cand.json  435
review/out/w6_cand/r_mixamo_v53_candx.json  144
review/out/w6_rig/r_rigify_v53_rig.json  439
review/out/w7_ik/r_mixamo_v53_ikt.json  120
review/out/w7_limb/r_mixamo_v53_limb.json  435
review/out/w7_limb/r_mixamo_v53_limbx.json  144
review/out/w7_limbmlo/r_mixamo_v53_limbmlo.json  432
review/out/w7_limbmlo/r_mixamo_v53_limbmlox.json  144
review/out/w9_quiet/r_mixamo_v53_quiet.json  419
```

## Byte-identical copies (left out = kept file)

```
variety/mixamo/maps/mixamo_puppet.json = kit/v4_1_engines/mixamo/maps/mixamo_best.json
variety/mixamo/maps/mixamo_v41_best_copy.json = kit/v4_1_engines/mixamo/maps/mixamo_best.json
variety/mixamo/results/rig_inspect.txt = kit/v4_1_engines/mixamo/kit_v3_best/results/rig_inspect.txt
variety/mixamo/results/bare/map_plain_37116.json = variety/mixamo/maps/bare_skeleton_auto_map.json
variety/mixamo/review/code_patch/check_map.py = kit/v5/code/check_map.py
variety/mixamo/review/code_patch/drag_op.py = kit/v5_1/code/drag_op.py
variety/mixamo/review/code_patch/drag_run.py = kit/v4/code/drag_run.py
variety/mixamo/review/code_patch/inspect_rig.py = kit/v4/code/inspect_rig.py
variety/mixamo/review/code_patch/make_tables.py = kit/v4/code/make_tables.py
variety/mixamo/review/code_patch/puppet.py = kit/v5_3/code/puppet.py
variety/mixamo/review/code_patch/puppet_tests.py = kit/v4/code/puppet_tests.py
variety/mixamo/review/code_patch/rigtools.py = kit/v4/code/rigtools.py
variety/mixamo/review/code_patch/rig_tests.py = kit/v5/code/rig_tests.py
variety/mixamo/review/code_patch/run_headless.py = kit/v5/code/run_headless.py
variety/mixamo/review/code_patch/solver_study.py = kit/v4/code/solver_study.py
variety/mixamo/review/code_patch/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
variety/mixamo/review/code_patch/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
variety/mixamo/review/code_patch/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
variety/mixamo/review/code_patch/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
variety/mixamo/review/code_patch/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
variety/mixamo/review/code_patch/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
variety/mixamo/review/code_patch/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
variety/mixamo/review/code_patch/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
```

