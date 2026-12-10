# Not included in this folder

Folder: `kit/v5`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `__pycache__` | 5 | Python caches |
| folders `_superseded_prefinal` | 1 | superseded results of the same run |
| folders `code_stage1` | 1 | earlier code state, superseded in the same folder |
| folders `logs` | 2 | raw console output |
| folders `rigs` | 2 | working copies of rig files (Blender files) |
| folders `tmp` | 1 | scratch copies and temporary run folders |
| folders `userres* (private settings folders of single runs)` | 109 | scratch |
| files `*.npz` | 68 | numpy result arrays (binary, large raw per-frame samples) |
| files `*.png` | 52 | pictures over 60 KB (screenshots and large sheets); pictures up to 60 KB are kept |
| JSON files over 30 KB | 56 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| byte-identical copies | 50 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
results/SUMMARY_E.json  58
results/SUMMARY_STAGE1.json  34
results/SUMMARY_STAGE2_main.json  45
results/cloudrig/moves_v3_LIKORb.json  51
results/cloudrig/moves_v3_Tb.json  57
results/cloudrig/moves_v4_1_LIKORb.json  50
results/cloudrig/moves_v4_1_Tb.json  55
results/cloudrig/moves_v5_LIKORb.json  50
results/cloudrig/moves_v5_LIKORfinal.json  50
results/cloudrig/moves_v5_Tb.json  52
results/cloudrig/moves_v5_Tfinal.json  52
results/cloudrig/regress_v3_LIKORb.json  181
results/cloudrig/regress_v3_Tb.json  202
results/cloudrig/regress_v4_1_LIKORb.json  177
results/cloudrig/regress_v4_1_Tb.json  197
results/cloudrig/regress_v5_LIKORb.json  175
results/cloudrig/regress_v5_LIKORfinal.json  175
results/cloudrig/regress_v5_Tb.json  194
results/cloudrig/regress_v5_Tfinal.json  194
results/final_rig_fit/t1_t2_fit_shift_mesh.json  115
results/final_rig_pinned/pinned_rig_pinned.json  290
results/final_rig_touch/touch_rig_touch.json  262
results/puppet_rig_pinned/pinned_rig_pinned.json  288
results/puppet_rig_touch/touch_rig_touch.json  262
results/s2_plain/joints/s2_plain_E.json  1193
results/s2_plain/main/s2_plain_E.json  402
results/s2_plain/main/s2_plain_S.json  97
results/s2_plain/sp03/s2_plain_S.json  47
results/s2_plain/sp3/s2_plain_S.json  48
results/s2_rigify/joints/s2_rigify_E.json  1129
results/s2_rigify/main/s2_rigify_E.json  438
results/s2_rigify/main/s2_rigify_N.json  30
results/s2_rigify/main/s2_rigify_S.json  109
results/s2_rigify/sp03/s2_rigify_S.json  54
results/s2_rigify/sp3/s2_rigify_S.json  54
results/v3_rig_fit/t1_t2_fit_shift_mesh.json  115
results/v3_rig_pinned/pinned_rig_pinned.json  290
results/v3_rig_touch/touch_rig_touch.json  294
results/v4_1_rig_fit/t1_t2_fit_shift_mesh.json  115
results/v4_1_rig_pinned/pinned_rig_pinned.json  290
results/v4_1_rig_touch/touch_rig_touch.json  262
results/v5_rig_fit/t1_t2_fit_shift_mesh.json  115
results/v5_rig_pinned/pinned_rig_pinned.json  290
results/v5_rig_touch/touch_rig_touch.json  262
review/out/cloud_moves_T_06.json  108
review/out/cloud_moves_T_12.json  31
review/out/rvp_plain_diag.json  120
review/out/rvp_plain_pins.json  54
review/out/rvp_plain_smooth.json  413
review/out/rvp_plain_smooth_press.json  230
review/out/rvp_rigify_diag.json  107
review/out/rvp_rigify_diagx.json  106
review/out/rvp_rigify_diagx1.json  107
review/out/rvp_rigify_pins.json  53
review/out/rvp_rigify_smooth.json  415
review/out/rvp_rigify_smooth_press.json  231
```

## Byte-identical copies (left out = kept file)

```
kit/v5/code/drag_op.py = kit/v4/code/drag_op.py
kit/v5/code/drag_run.py = kit/v4/code/drag_run.py
kit/v5/code/inspect_rig.py = kit/v4/code/inspect_rig.py
kit/v5/code/make_tables.py = kit/v4/code/make_tables.py
kit/v5/code/puppet_tests.py = kit/v4/code/puppet_tests.py
kit/v5/code/rigtools.py = kit/v4/code/rigtools.py
kit/v5/code/solver_study.py = kit/v4/code/solver_study.py
kit/v5/code/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
kit/v5/code/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
kit/v5/code/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
kit/v5/code/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
kit/v5/code/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
kit/v5/code/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
kit/v5/code/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
kit/v5/maps/arp_best_read.json = kit/v4_1_engines/arp/maps/arp__best_read.json
kit/v5/maps/cloud_LIKOR.json = kit/v4_1_engines/cloudrig/maps/cloudrig__biped_light__LIKOR.json
kit/v5/maps/cloud_T.json = kit/v4_1_engines/cloudrig/maps/cloudrig__biped_light__T.json
kit/v5/maps/mixamo_best.json = kit/v4_1_engines/mixamo/maps/mixamo_best.json
kit/v5/maps/rc_spine1.json = kit/v4_1_engines/rigcreator/maps/rigcreator__biped_light__spine1.json
kit/v5/results/final_rig_roundtrip/t3_roundtrip.json = kit/v4_1/kit_v4_1/results/t3_roundtrip.json
kit/v5/results/rigify_v5s1_check/check_map.json = kit/v5/results/finalrigify_check/check_map.json
kit/v5/results/s2_plain/main/maps/A_auto.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5/results/s2_plain/main/maps/A_auto_S.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5/results/s2_plain/sp03/maps/A_auto.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5/results/s2_plain/sp3/maps/A_auto.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5/results/s2_plain/t1/maps/A_auto.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5/results/v3_rig_roundtrip/t3_roundtrip.json = kit/v4/kit_v3/results/t3_roundtrip.json
kit/v5/results/v4_1_rig_roundtrip/t3_roundtrip.json = kit/v4_1/kit_v4_1/results/t3_roundtrip.json
kit/v5/results/v5_rig_roundtrip/t3_roundtrip.json = kit/v4_1/kit_v4_1/results/t3_roundtrip.json
kit/v5/review/code_press/check_map.py = kit/v5/code/check_map.py
kit/v5/review/code_press/drag_op.py = kit/v4/code/drag_op.py
kit/v5/review/code_press/drag_run.py = kit/v4/code/drag_run.py
kit/v5/review/code_press/inspect_rig.py = kit/v4/code/inspect_rig.py
kit/v5/review/code_press/make_tables.py = kit/v4/code/make_tables.py
kit/v5/review/code_press/puppet_tests.py = kit/v4/code/puppet_tests.py
kit/v5/review/code_press/rigtools.py = kit/v4/code/rigtools.py
kit/v5/review/code_press/rig_tests.py = kit/v5/code/rig_tests.py
kit/v5/review/code_press/run_headless.py = kit/v5/code/run_headless.py
kit/v5/review/code_press/solver_study.py = kit/v4/code/solver_study.py
kit/v5/review/code_press/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
kit/v5/review/code_press/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
kit/v5/review/code_press/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
kit/v5/review/code_press/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
kit/v5/review/code_press/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
kit/v5/review/code_press/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
kit/v5/review/code_press/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
kit/v5/review/code_press/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
kit/v5/review/out/map_plain_s1.json = kit/v5/review/out/map_plain_s0.01.json
kit/v5/review/out/map_plain_s100.json = kit/v5/review/out/map_plain_s0.01.json
kit/v5/scripts/rv_cloud.py = kit/v4_1_engines/cloudrig/review/scripts/rv.py
```

