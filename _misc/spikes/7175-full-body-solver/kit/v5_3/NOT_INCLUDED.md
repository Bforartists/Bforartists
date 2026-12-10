# Not included in this folder

Folder: `kit/v5_3`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `__pycache__` | 5 | Python caches |
| folders `logs` | 2 | raw console output |
| folders `rigs` | 2 | working copies of rig files (Blender files) |
| folders `tmp` | 2 | scratch copies and temporary run folders |
| files `*.npz` | 282 | numpy result arrays (binary, large raw per-frame samples) |
| files `*.out` | 11 | raw command output |
| files `*.png` | 4 | pictures over 60 KB (screenshots and large sheets); pictures up to 60 KB are kept |
| JSON files over 30 KB | 118 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| byte-identical copies | 201 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
out/abl/r_plain_v53_A.json  283
out/abl/r_plain_v53_B.json  286
out/abl/r_plain_v53_C.json  282
out/abl/r_plain_v53_D.json  285
out/abl/r_rigify_v53_A.json  275
out/abl/r_rigify_v53_B.json  274
out/abl/r_rigify_v53_C.json  274
out/abl/r_rigify_v53_D.json  277
out/b52/r_plain_v52_all.json  294
out/b52/r_rigify_v52_all.json  293
out/base/r_plain_v52_t.json  59
out/base/r_rigify_v52_t.json  48
out/dbg/r_plain_v53_ex0.0001_0.json  59
out/dbg/r_plain_v53_ex0.0001_1.json  59
out/dbg/r_plain_v53_ex0.01_0.json  59
out/dbg/r_plain_v53_ex0.01_1.json  60
out/dbg/r_plain_v53_lm0.0001.json  59
out/dbg/r_plain_v53_lm0.001.json  59
out/dbg/r_plain_v53_lm0.01.json  59
out/dbg/r_plain_v53_n1_0.0001.json  70
out/dbg/r_plain_v53_n1_0.01.json  73
out/dbg/r_plain_v53_n2_1e-3.json  70
out/dbg/r_plain_v53_n2_1e-5.json  70
out/dbg/r_plain_v53_n2_3e-3.json  71
out/dbg/r_plain_v53_n2_3e-4.json  70
out/dbg/r_plain_v53_nt_plain.json  288
out/dbg/r_plain_v53_sr0.0001_1e-5.json  59
out/dbg/r_plain_v53_sr0.0001_3e-4.json  58
out/dbg/r_plain_v53_sr0.01_1e-5.json  60
out/dbg/r_plain_v53_sr0.01_3e-4.json  59
out/dbg/r_rigify_v53_nt_rig.json  275
out/jb/r_plain_v53_jb.json  279
out/jb/r_rigify_v53_jb.json  280
out/lg/r_plain_v53ls0_lg.json  288
out/lg/r_plain_v53ls1_lg.json  287
out/lg/r_rigify_v53ls0_lg.json  286
out/lg/r_rigify_v53ls1_lg.json  289
out/lp/r_plain_v53_lp0.json  88
out/lp/r_plain_v53_lp1.json  85
out/lp/r_plain_v53_lr_skip_lp0_plain.json  73
out/lp/r_plain_v53_lr_skip_lp1_plain.json  73
out/lp/r_rigify_v53_lp0.json  78
out/lp/r_rigify_v53_lp1.json  75
out/lp/r_rigify_v53_lr_skip_lp0_rigify.json  71
out/lp/r_rigify_v53_lr_skip_lp1_rigify.json  68
out/par_a52/rv51_plain_fee.json  177
out/par_a52/rv51_rigify_fee.json  173
out/par_a52/r_plain_v52_misc.json  29
out/par_a53/rv51_plain_fee.json  176
out/par_a53/rv51_rigify_fee.json  173
out/par_a53/r_plain_v53_misc.json  31
out/par_a53/r_rigify_v53_misc.json  30
out/par_f53/rv51_plain_fee.json  178
out/par_f53/rv51_rigify_fee.json  174
out/par_f53/r_plain_v53_misc.json  31
out/par_f53/r_rigify_v53_misc.json  30
out/par_g53/rv51_plain_fee.json  177
out/par_g53/rv51_rigify_fee.json  174
out/par_g53/r_plain_v53_misc.json  31
out/par_g53/r_rigify_v53_misc.json  30
out/rvv/rv51_plain_rl_plain_0.001.json  60
out/rvv/rv51_plain_rl_plain_0.003.json  60
out/rvv/rv51_rigify_rl_rigify_0.001.json  56
out/rvv/rv51_rigify_rl_rigify_0.003.json  57
out/rvv/rv51_rigify_rv_all.json  29
out/rvv/rv51_rigify_rv_base.json  29
out/rvv/rv51_rigify_rv_exp.json  30
out/rvv/rv51_rigify_rv_lam.json  29
out/rvv/rv51_rigify_rv_lp.json  29
out/rvv/rv51_rigify_rv_sr.json  29
out/rvv/rv51_rigify_rv_sw.json  29
out/rvv/r_plain_v53_rlt_0.001.json  281
out/rvv/r_plain_v53_rlt_0.003.json  280
out/rvv/r_rigify_v53_rlt_0.001.json  279
out/rvv/r_rigify_v53_rlt_0.003.json  278
out/solo/r_plain_v52_all.json  290
out/solo/r_plain_v53_all.json  283
out/solo/r_rigify_v52_all.json  294
out/solo/r_rigify_v53_all.json  283
out/sw/r_plain_v53_sr1e-3.json  283
out/sw/r_plain_v53_sr1e-5.json  286
out/sw/r_plain_v53_sr3e-4.json  284
out/sw/r_rigify_v53_sr1e-3.json  275
out/sw/r_rigify_v53_sr1e-5.json  276
out/sw/r_rigify_v53_sr3e-4.json  275
results/s2_v53both_plain/s2_plain_E.json  405
results/s2_v53ex_plain/s2_plain_E.json  405
results/s2_v53sr_plain/s2_plain_E.json  405
results/s2_v53_plain/s2_plain_E.json  405
results/s2_v53_plain/s2_plain_S.json  98
results/s2_v53_rigify/s2_rigify_E.json  437
results/s2_v53_rigify/s2_rigify_N.json  30
results/s2_v53_rigify/s2_rigify_S.json  108
review/out/cause/r_plain_v53bud5_bud5.json  61
review/out/cause/r_plain_v53bud_bud.json  63
review/out/cause/r_plain_v53stop5_stop5.json  67
review/out/elbow/r_plain_v53base_base.json  140
review/out/elbow/r_plain_v53sk100_sk100.json  167
review/out/elbow/r_plain_v53sk10_sk10.json  158
review/out/elbow/r_plain_v53sk30_sk30.json  166
review/out/elbow/r_plain_v53sr02_sr02.json  138
review/out/fade/r_plain_v53_fade2.json  29
review/out/old/r_plain_v52_old.json  479
review/out/old/r_plain_v53_old.json  479
review/out/old/r_rigify_v52_old.json  419
review/out/old/r_rigify_v53_old.json  419
review/out/tasks/r_plain_v51_all.json  370
review/out/tasks/r_plain_v52_all.json  400
review/out/tasks/r_plain_v53_all.json  396
review/out/tasks/r_rigify_v51_all.json  377
review/out/tasks/r_rigify_v52_all.json  390
review/out/tasks/r_rigify_v53_all.json  398
review/out/twitch/r_plain_v53_tw.json  121
review/out/twitch/r_rigify_v53_tw.json  85
review/out/vx/r_plain_v53_vx.json  97
review/out/vx/r_rigify_v53_vx.json  60
review/out/window_headless/headless_plain.json  34
review/out/window_headless/headless_rigify.json  35
```

## Byte-identical copies (left out = kept file)

```
kit/v5_3/code/check_map.py = kit/v5/code/check_map.py
kit/v5_3/code/drag_op.py = kit/v5_1/code/drag_op.py
kit/v5_3/code/drag_run.py = kit/v4/code/drag_run.py
kit/v5_3/code/inspect_rig.py = kit/v4/code/inspect_rig.py
kit/v5_3/code/make_tables.py = kit/v4/code/make_tables.py
kit/v5_3/code/puppet_tests.py = kit/v4/code/puppet_tests.py
kit/v5_3/code/rigtools.py = kit/v4/code/rigtools.py
kit/v5_3/code/rig_tests.py = kit/v5/code/rig_tests.py
kit/v5_3/code/run_headless.py = kit/v5/code/run_headless.py
kit/v5_3/code/solver_study.py = kit/v4/code/solver_study.py
kit/v5_3/code/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
kit/v5_3/code/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
kit/v5_3/code/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
kit/v5_3/code/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
kit/v5_3/code/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
kit/v5_3/code/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
kit/v5_3/code/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
kit/v5_3/code/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
kit/v5_3/out/abl/map_plain_28060.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/abl/map_plain_37140.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/abl/map_plain_4048.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/abl/map_plain_44512.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/b52/map_plain_30716.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/base/map_plain_21632.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/carry/map_plain_17608.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/carry/map_plain_39224.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/carry/map_plain_5536.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/carry/map_plain_60140.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/carry/map_plain_60560.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/carry_final/map_plain_17080.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/carry_final/map_plain_19204.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/carry_final/map_plain_20496.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/carry_final/map_plain_20520.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/carry_final/map_plain_34672.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/carry_final/map_plain_37576.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/carry_final/map_plain_38596.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/carry_final/map_plain_50988.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/carry_final/map_plain_51328.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/carry_final/map_plain_58388.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/carry_final/map_plain_6076.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/carry_final/map_plain_62800.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_13304.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_13308.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_15284.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_17272.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_21056.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_33604.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_34908.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_37900.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_42124.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_43492.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_44564.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_47344.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_49004.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_49460.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_53792.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_54908.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_58548.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_58956.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_61112.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_61512.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_61948.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_62120.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_62692.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/dbg/map_plain_6456.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/elbowpic/map_plain_36576.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/elbowpic/map_plain_40252.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/elbowpic/map_plain_40624.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/elbowpic/map_plain_62884.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/f6/map_plain_22380.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/f6/map_plain_22492.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/f6/map_plain_23000.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/f6/map_plain_62568.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/jb/map_plain_60912.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/lg/map_plain_23208.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/lg/map_plain_4692.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/lg/map_plain_48316.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/lg/map_plain_58924.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/lp/map_plain_22468.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/lp/map_plain_26568.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/lp/map_plain_30780.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/lp/map_plain_43096.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/lp/map_plain_48516.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/lp/map_plain_49112.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/lp/map_plain_49424.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/lp/map_plain_54204.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/lp/map_plain_59236.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/misc/map_plain_26224.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/misc/map_plain_58732.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/ml/map_plain_15652.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/ml/map_plain_19604.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/ml/map_plain_2600.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/ml/map_plain_47608.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/ml/map_plain_53272.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/ml/map_plain_54784.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/ml/map_plain_55444.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/ml/map_plain_56332.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/ml/map_plain_59788.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/ml/map_plain_62028.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/ml/map_plain_62680.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_a52/map_plain_16068.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_a52/map_plain_19380.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_a52/map_plain_45304.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_a52/map_plain_56724.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_a52/map_plain_s1_63428.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_a53/map_plain_11724.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_a53/map_plain_26496.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_a53/map_plain_53936.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_a53/map_plain_56844.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_a53/map_plain_59008.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_a53/map_plain_59828.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_a53/map_plain_s1_35468.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_f53/map_plain_15480.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_f53/map_plain_39524.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_f53/map_plain_44784.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_f53/map_plain_46044.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_f53/map_plain_61396.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_f53/map_plain_61832.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_f53/map_plain_s1_63188.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_g53/map_plain_13836.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_g53/map_plain_16472.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_g53/map_plain_16784.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_g53/map_plain_33352.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_g53/map_plain_38876.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_g53/map_plain_48104.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/par_g53/map_plain_s1_47504.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/po/map_plain_16500.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/po/map_plain_3492.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/po/map_plain_48088.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/po/map_plain_62140.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/po/map_plain_62648.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/po/map_plain_62692.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/po/map_plain_63428.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/rvv/map_plain_35512.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/rvv/map_plain_37996.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/rvv/map_plain_53360.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/rvv/map_plain_58312.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/solo/map_plain_29692.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/solo/map_plain_55968.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/solo/map_plain_56148.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/solo/map_plain_62536.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/sw/map_plain_49004.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/sw/map_plain_54920.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/out/sw/map_plain_58664.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/results/s2_v53both_plain/maps/A_auto_E.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/results/s2_v53ex_plain/maps/A_auto_E.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/results/s2_v53sr_plain/maps/A_auto_E.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/results/s2_v53_plain/maps/A_auto_E.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/results/s2_v53_plain/maps/A_auto_N.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/results/s2_v53_plain/maps/A_auto_S.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/code_window_mem/check_map.py = kit/v5/code/check_map.py
kit/v5_3/review/code_window_mem/drag_op.py = kit/v5_1/code/drag_op.py
kit/v5_3/review/code_window_mem/drag_run.py = kit/v4/code/drag_run.py
kit/v5_3/review/code_window_mem/inspect_rig.py = kit/v4/code/inspect_rig.py
kit/v5_3/review/code_window_mem/make_tables.py = kit/v4/code/make_tables.py
kit/v5_3/review/code_window_mem/puppet.py = kit/v5_3/code/puppet.py
kit/v5_3/review/code_window_mem/puppet_tests.py = kit/v4/code/puppet_tests.py
kit/v5_3/review/code_window_mem/rigtools.py = kit/v4/code/rigtools.py
kit/v5_3/review/code_window_mem/rig_tests.py = kit/v5/code/rig_tests.py
kit/v5_3/review/code_window_mem/run_headless.py = kit/v5/code/run_headless.py
kit/v5_3/review/code_window_mem/solver_study.py = kit/v4/code/solver_study.py
kit/v5_3/review/code_window_mem/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
kit/v5_3/review/code_window_mem/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
kit/v5_3/review/code_window_mem/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
kit/v5_3/review/code_window_mem/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
kit/v5_3/review/code_window_mem/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
kit/v5_3/review/code_window_mem/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
kit/v5_3/review/code_window_mem/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
kit/v5_3/review/code_window_mem/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
kit/v5_3/review/code_window_mem/solver/solve_puppet.py = kit/v5_3/code/solver/solve_puppet.py
kit/v5_3/review/out/carry/map_plain_22468.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/carry/map_plain_35400.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/carry/map_plain_50500.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/cause/map_plain_26252.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/cause/map_plain_46204.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/cause/map_plain_59476.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/elbow/map_plain_16804.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/elbow/map_plain_28288.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/elbow/map_plain_39500.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/elbow/map_plain_59248.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/elbow/map_plain_61556.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/fade/map_plain_26956.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/fade/map_plain_58032.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/fade/map_plain_62436.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/old/map_plain_60892.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/old/map_plain_62228.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/smoke/map_plain_61480.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/tasks/map_plain_57624.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/tasks/map_plain_59688.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/tasks/map_plain_60668.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/twitch/map_plain_52924.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/vx/map_plain_49644.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/w2/map_plain_44708.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/w2/map_plain_62076.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/window_headless/plain_map.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
kit/v5_3/review/out/xmem/plain_map_59180.json = kit/v5_3/review/out/xmem/plain_map_57648.json
kit/v5_3/review/out/xmem_fix/plain_map_36836.json = kit/v5_3/review/out/xmem/plain_map_57648.json
kit/v5_3/scripts/drawr.py = kit/v5_2/review/scripts/drawr.py
kit/v5_3/scripts/drawr_sheets.py = kit/v5_2/review/scripts/drawr_sheets.py
kit/v5_3/scripts/scen5.py = kit/v5/scripts/scen5.py
kit/v5_3/scripts/sumtasks.py = kit/v5_2/review/scripts/sumtasks.py
```

