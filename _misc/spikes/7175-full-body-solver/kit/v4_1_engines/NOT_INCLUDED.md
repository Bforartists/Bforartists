# Not included in this folder

Folder: `kit/v4_1_engines`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `__pycache__` | 12 | Python caches |
| folders `frozen` | 2 | byte copies of kit folders that are published elsewhere |
| folders `logs` | 19 | raw console output |
| folders `probe` | 1 | probe runs with their own settings folders |
| folders `tmp` | 81 | scratch copies and temporary run folders |
| folders `userres* (private settings folders of single runs)` | 277 | scratch |
| files `*.blend` | 6 | Blender files (rig and scene copies; rigs come from the shared test file, see README) |
| files `*.log` | 50 | raw console logs |
| files `*.npz` | 34 | numpy result arrays (binary, large raw per-frame samples) |
| JSON files over 30 KB | 230 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| text files over 250 KB | 4 | raw dumps |
| rig inspection dumps over 30 KB | 3 | complete structure of rigs made by third-party add-ons or of whole rig files; bulk that no report cites |
| byte-identical copies | 107 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
arp/kit_v3/results/pinned_rig_pinned.json  126
arp/kit_v3/results/t1_t2_fit_shift_mesh.json  107
arp/kit_v3/results/touch_rig_touch.json  84
arp/kit_v41/results/pinned_rig_pinned.json  209
arp/kit_v41/results/t1_t2_fit_shift_mesh.json  106
arp/kit_v41/results/touch_rig_touch.json  178
arp/results/v3_best_pinned/pinned_rig_pinned.json  209
arp/results/v3_best_pr_loc/probe_loc.json  31
arp/results/v3_best_touch/touch_rig_touch.json  195
arp/results/v3_tester_fit/t1_t2_fit_shift_mesh.json  109
arp/results/v3_tester_pinned/pinned_rig_pinned.json  210
arp/results/v3_tester_pr_loc/probe_loc.json  31
arp/results/v3_tester_touch/touch_rig_touch.json  194
arp/results/v41_bestLL_pinned/pinned_rig_pinned.json  209
arp/results/v41_bestLL_touch/touch_rig_touch.json  178
arp/results/v41_tester_fit/t1_t2_fit_shift_mesh.json  109
arp/results/v41_tester_pinned/pinned_rig_pinned.json  209
arp/results/v41_tester_touch/touch_rig_touch.json  178
arp/results_old_pr_run1/v3_best_pr_loc/probe_loc.json  29
arp/results_old_pr_run1/v3_tester_pr_loc/probe_loc.json  29
arp/review/out/drag_animator_v3_animator.json  105
arp/review/out/drag_animator_v41a_animator.json  105
arp/review/out/drag_animator_v41n_animator.json  104
arp/review/out/drag_animator_v41_animator.json  105
arp/review/out/drag_body_v3_body.json  88
arp/review/out/drag_body_v41a_body.json  87
arp/review/out/drag_body_v41n_body.json  87
arp/review/out/drag_body_v41_body.json  87
arp/review/out/drag_clean_v3_clean.json  105
arp/review/out/drag_clean_v41a_clean.json  104
arp/review/out/drag_clean_v41n_clean.json  104
arp/review/out/drag_clean_v41_clean.json  104
arp/review/out/drag_flip_v3_flip.json  122
arp/review/out/drag_flip_v41a_flip.json  120
arp/review/out/drag_flip_v41n_flip.json  120
arp/review/out/drag_flip_v41_flip.json  120
arp/review/out/drag_loc_v3_loc.json  89
arp/review/out/drag_loc_v41a_loc.json  88
arp/review/out/drag_loc_v41n_loc.json  88
arp/review/out/drag_loc_v41_loc.json  88
arp/review/out/drag_tiny_v3_tiny.json  263
arp/review/out/drag_tiny_v41a_tiny.json  258
arp/review/out/drag_tiny_v41n_tiny.json  258
arp/review/out/drag_tiny_v41_tiny.json  258
arp/review/out/drag_twist_v3t_twist.json  73
arp/review/out/drag_twist_v3_twist.json  73
arp/review/out/drag_twist_v41t_twist.json  73
arp/review/out/drag_twist_v41_twist.json  73
arp/review/out/inspect_controls.json  71
arp/review/out/keyed_k_v3_axis.json  71
arp/review/out/keyed_k_v3_axis_lin.json  69
arp/review/out/keyed_k_v3_combo.json  71
arp/review/out/keyed_k_v3_euler_fk.json  71
arp/review/out/keyed_k_v3_euler_fk_const.json  69
arp/review/out/keyed_k_v3_euler_fk_lin.json  70
arp/review/out/keyed_k_v3_euler_ik.json  72
arp/review/out/keyed_k_v3_nla.json  71
arp/review/out/keyed_k_v3_partial.json  70
arp/review/out/keyed_k_v3_quat.json  69
arp/review/out/keyed_k_v3_quat_lin.json  69
arp/review/out/keyed_k_v41_axis.json  65
arp/review/out/keyed_k_v41_axis_lin.json  65
arp/review/out/keyed_k_v41_combo.json  65
arp/review/out/keyed_k_v41_euler_fk.json  65
arp/review/out/keyed_k_v41_euler_fk_const.json  65
arp/review/out/keyed_k_v41_euler_fk_lin.json  65
arp/review/out/keyed_k_v41_euler_ik.json  66
arp/review/out/keyed_k_v41_nla.json  66
arp/review/out/keyed_k_v41_partial.json  65
arp/review/out/keyed_k_v41_quat.json  65
arp/review/out/keyed_k_v41_quat_lin.json  65
arp/review/out/misc_m_v3.json  42
arp/review/out/misc_m_v3_tester.json  42
arp/review/out/misc_m_v41.json  42
arp/review/out/misc_m_v41_LL.json  42
arp/review/out/misc_m_v41_nolim.json  42
arp/review/out/misc_m_v41_sameb0.json  42
arp/review/out/misc_m_v41_tester.json  42
arp/review/out/SUMMARY.json  254
cloudrig/kit_v3_LIKO/results/pinned_rig_pinned.json  128
cloudrig/kit_v3_LIKO/results/t1_t2_fit_shift_mesh.json  110
cloudrig/kit_v3_LIKO/results/touch_rig_touch.json  88
cloudrig/kit_v3_T/results/pinned_rig_pinned.json  126
cloudrig/kit_v3_T/results/t1_t2_fit_shift_mesh.json  132
cloudrig/kit_v3_T/results/touch_rig_touch.json  84
cloudrig/kit_v4_1_LIKO/results/pinned_rig_pinned.json  233
cloudrig/kit_v4_1_LIKO/results/t1_t2_fit_shift_mesh.json  109
cloudrig/kit_v4_1_LIKO/results/touch_rig_touch.json  194
cloudrig/kit_v4_1_LIKOR/results/pinned_rig_pinned.json  233
cloudrig/kit_v4_1_LIKOR/results/t1_t2_fit_shift_mesh.json  109
cloudrig/kit_v4_1_LIKOR/results/touch_rig_touch.json  194
cloudrig/kit_v4_1_T/results/pinned_rig_pinned.json  241
cloudrig/kit_v4_1_T/results/t1_t2_fit_shift_mesh.json  123
cloudrig/kit_v4_1_T/results/touch_rig_touch.json  194
cloudrig/results/CASE_TABLE.json  52
cloudrig/results/SUMMARY.json  118
cloudrig/results/dd_v3_LIKO/d_drags_v3_LIKO.json  33
cloudrig/results/dd_v3_LIKOR/d_drags_v3_LIKOR.json  33
cloudrig/results/dd_v3_T/d_drags_v3_T.json  33
cloudrig/results/dd_v4_1_LIKO/d_drags_v4_1_LIKO.json  33
cloudrig/results/dd_v4_1_LIKOR/d_drags_v4_1_LIKOR.json  33
cloudrig/results/dd_v4_1_T/d_drags_v4_1_T.json  33
cloudrig/results/rt_v3_LIKOR_pinned/pinned_rig_pinned.json  242
cloudrig/results/rt_v3_LIKOR_touch/touch_rig_touch.json  215
cloudrig/results/rt_v3_LIKO_pinned/pinned_rig_pinned.json  234
cloudrig/results/rt_v3_LIKO_touch/touch_rig_touch.json  216
cloudrig/results/rt_v3_T_pinned/pinned_rig_pinned.json  240
cloudrig/results/rt_v3_T_touch/touch_rig_touch.json  215
cloudrig/review/out/mv_A_T.json  55
cloudrig/review/out/mv_B_T.json  53
cloudrig/review/out/mv_C_T.json  53
cloudrig/review/out/mv_v3_T.json  57
cloudrig/review/out/mv_v4_1_T.json  55
cloudrig/review/out/reg_A_LIKOR.json  162
cloudrig/review/out/reg_A_T.json  181
cloudrig/review/out/reg_B_LIKOR.json  162
cloudrig/review/out/reg_B_T.json  180
cloudrig/review/out/reg_C_LIKOR.json  162
cloudrig/review/out/reg_C_T.json  181
cloudrig/review/out/reg_v3_LIKO.json  165
cloudrig/review/out/reg_v3_LIKOR.json  165
cloudrig/review/out/reg_v3_T.json  186
cloudrig/review/out/reg_v3_T_g05.json  43
cloudrig/review/out/reg_v3_T_g1.json  43
cloudrig/review/out/reg_v3_T_g15.json  43
cloudrig/review/out/reg_v4_1_LIKO.json  161
cloudrig/review/out/reg_v4_1_LIKOR.json  162
cloudrig/review/out/reg_v4_1_T.json  181
cloudrig/review/out/reg_v4_1_T_g05.json  42
cloudrig/review/out/reg_v4_1_T_g1.json  42
cloudrig/review/out/reg_v4_1_T_g15.json  42
cloudrig/review/out/reg_v4_LIKO.json  165
cloudrig/review/out/reg_v4_LIKOR.json  165
cloudrig/review/out/reg_v4_T.json  185
mixamo/kit_v3_best/results/pinned_rig_pinned.json  136
mixamo/kit_v3_best/results/t1_t2_fit_shift_mesh.json  105
mixamo/kit_v3_best/results/touch_rig_touch.json  90
mixamo/kit_v41_best/results/pinned_rig_pinned.json  243
mixamo/kit_v41_best/results/t1_t2_fit_shift_mesh.json  105
mixamo/kit_v41_best/results/touch_rig_touch.json  206
mixamo/results/fit_v3/t1_t2_fit_shift_mesh.json  105
mixamo/results/pinned_v3_best/pinned_rig_pinned.json  243
mixamo/results/pinned_v3_tester/pinned_rig_pinned.json  243
mixamo/results/pinned_v41_tester/pinned_rig_pinned.json  243
mixamo/results/starts_v3_best/starts_all.json  118
mixamo/results/starts_v3_tester/starts_all.json  118
mixamo/results/starts_v41_best/starts_all.json  111
mixamo/results/starts_v41_tester/starts_all.json  111
mixamo/results/touch_v3_best/touch_rig_touch.json  220
mixamo/results/touch_v3_tester/touch_rig_touch.json  220
mixamo/results/touch_v41_tester/touch_rig_touch.json  206
mixamo/results/twist_v41/twist.json  32
mixamo/results/wide_axis_v3/touch_rig_touch.json  42
mixamo/results/wide_axis_v41/touch_rig_touch.json  40
mixamo/results/wide_euler_v3/touch_rig_touch.json  108
mixamo/results/wide_euler_v41/touch_rig_touch.json  101
mixamo/results/wide_quat_v3/touch_rig_touch.json  168
mixamo/results/wide_quat_v41/touch_rig_touch.json  160
mixamo/review/out/v3_a/body.json  211
mixamo/review/out/v3_a/clean.json  63
mixamo/review/out/v3_a/fkloc.json  543
mixamo/review/out/v3_a/hips2.json  95
mixamo/review/out/v3_a/roll.json  132
mixamo/review/out/v3_b/combo.json  156
mixamo/review/out/v3_b/keyed.json  347
mixamo/review/out/v3_b/mixed.json  45
mixamo/review/out/v3_b/partial.json  172
mixamo/review/out/v3_rm/rotmodes.json  290
mixamo/review/out/v41_a/body.json  203
mixamo/review/out/v41_a/clean.json  63
mixamo/review/out/v41_a/fkloc.json  555
mixamo/review/out/v41_a/hips2.json  92
mixamo/review/out/v41_a/roll.json  138
mixamo/review/out/v41_b/combo.json  150
mixamo/review/out/v41_b/flip.json  30
mixamo/review/out/v41_b/keyed.json  345
mixamo/review/out/v41_b/mixed.json  45
mixamo/review/out/v41_b/partial.json  171
mixamo/review/out/v41_rm/rotmodes.json  288
mixamo/review/out/v41_wide_clean/clean.json  63
rigcreator/kits/v3_spine1/results/pinned_rig_pinned.json  69
rigcreator/kits/v3_spine1/results/t1_t2_fit_shift_mesh.json  116
rigcreator/kits/v3_spine1/results/touch_rig_touch.json  46
rigcreator/kits/v3_tester/results/pinned_rig_pinned.json  66
rigcreator/kits/v3_tester/results/t1_t2_fit_shift_mesh.json  116
rigcreator/kits/v3_tester/results/touch_rig_touch.json  45
rigcreator/kits/v4_1_spine1/results/pinned_rig_pinned.json  210
rigcreator/kits/v4_1_spine1/results/t1_t2_fit_shift_mesh.json  115
rigcreator/kits/v4_1_spine1/results/touch_rig_touch.json  213
rigcreator/kits/v4_1_tester/results/pinned_rig_pinned.json  204
rigcreator/kits/v4_1_tester/results/t1_t2_fit_shift_mesh.json  115
rigcreator/kits/v4_1_tester/results/touch_rig_touch.json  204
rigcreator/results/SUMMARY.json  60
rigcreator/results/TABLE_NUMBERS.json  63
rigcreator/results/cases_v3_spine1/cases_rest_loc_bodyturn_scale_knee_feet_pitch.json  207
rigcreator/results/cases_v3_tester/cases_rest_loc_bodyturn_scale_knee_feet_pitch.json  207
rigcreator/results/cases_v41_spine1/cases_rest_loc_bodyturn_scale_knee_feet_pitch.json  199
rigcreator/results/cases_v41_spine1_live/cases_rest_loc_bodyturn_scale_knee_feet_pitch.json  199
rigcreator/results/cases_v41_tester/cases_rest_loc_bodyturn_scale_knee_feet_pitch.json  199
rigcreator/results/fit_read/t1_t2_fit_shift_mesh.json  115
rigcreator/results/keys_v3_spine1/keys.json  65
rigcreator/results/keys_v41_spine1/keys.json  63
rigcreator/results/rt_v3p_pinned_s1/pinned_rig_pinned.json  210
rigcreator/results/rt_v3p_pinned_scalelen/pinned_rig_pinned.json  33
rigcreator/results/rt_v3p_pinned_t/pinned_rig_pinned.json  204
rigcreator/results/rt_v3p_touch_s1/touch_rig_touch.json  229
rigcreator/results/rt_v3p_touch_t/touch_rig_touch.json  221
rigcreator/results/rt_v41_pinned_scalelen_off/pinned_rig_pinned.json  33
rigcreator/results/rt_v41_pinned_scalelen_on/pinned_rig_pinned.json  33
rigcreator/review/out/c_v3_spine1/rows.json  965
rigcreator/review/out/c_v3_tester/rows.json  947
rigcreator/review/out/c_v41L_spine1/rows.json  410
rigcreator/review/out/c_v41L_tester/rows.json  391
rigcreator/review/out/c_v41_spine1/rows.json  980
rigcreator/review/out/c_v41_tester/rows.json  930
rigcreator/review/out/d180_box/rows.json  65
rigcreator/review/out/d180_v3/rows.json  57
rigcreator/review/out/d180_v41/rows.json  65
rigcreator/review/out/hg15_v41/rows.json  90
rigcreator/review/out/hg_v3/rows.json  646
rigcreator/review/out/hg_v41/rows.json  563
rigcreator/review/out/qcurve/qcurve.json  146
rigcreator/review/out/qdrag_nofloor/qdrag.json  141
rigcreator/review/out/qdrag_v3/qdrag.json  150
rigcreator/review/out/qdrag_v41/qdrag.json  142
rigcreator/review/out/smoke_clean/rows.json  37
rigcreator/review/out/smoke_keys/rows.json  407
rigcreator/review/out/x_nofloor/rows.json  149
rigcreator/review/out/x_v3/rows.json  176
rigcreator/review/out/x_v41/rows.json  151
```

## Text files over 250 KB (path, size in KB)

```
rigcreator/kits/v3_spine1/results/rig_inspect.txt  331
rigcreator/kits/v3_tester/results/rig_inspect.txt  331
rigcreator/kits/v4_1_spine1/results/rig_inspect.txt  331
rigcreator/kits/v4_1_tester/results/rig_inspect.txt  331
```

## Rig inspection dumps over 30 KB (path, size in KB)

```
kit/v4_1_engines/arp/kit_v3/results/rig_inspect.txt  138
kit/v4_1_engines/cloudrig/kit_v3_LIKO/results/rig_inspect.txt  116
kit/v4_1_engines/mixamo/kit_v3_best/results/rig_inspect.txt  46
```

## Byte-identical copies (left out = kept file)

```
kit/v4_1_engines/arp/kit_v41/results/check_map_run.json = kit/v4_1_engines/arp/kit_v41/results/check_map.json
kit/v4_1_engines/arp/kit_v41/results/rig_inspect.txt = kit/v4_1_engines/arp/kit_v3/results/rig_inspect.txt
kit/v4_1_engines/arp/results/check_map.json = kit/v4_1_engines/arp/kit_v41/results/check_map.json
kit/v4_1_engines/arp/results/check_map_first.json = kit/v4_1_engines/arp/kit_v41/results/check_map.json
kit/v4_1_engines/arp/results/check_best_read/check_map.json = kit/v4_1_engines/arp/kit_v41/results/check_map.json
kit/v4_1_engines/cloudrig/kit_v3_T/results/check_map_run.json = kit/v4_1_engines/cloudrig/kit_v3_T/results/check_map.json
kit/v4_1_engines/cloudrig/kit_v3_T/results/rig_inspect.txt = kit/v4_1_engines/cloudrig/kit_v3_LIKO/results/rig_inspect.txt
kit/v4_1_engines/cloudrig/kit_v4_1_LIKO/results/check_map_run.json = kit/v4_1_engines/cloudrig/kit_v4_1_LIKO/results/check_map.json
kit/v4_1_engines/cloudrig/kit_v4_1_LIKO/results/rig_inspect.txt = kit/v4_1_engines/cloudrig/kit_v3_LIKO/results/rig_inspect.txt
kit/v4_1_engines/cloudrig/kit_v4_1_LIKOR/results/check_map_run.json = kit/v4_1_engines/cloudrig/kit_v4_1_LIKOR/results/check_map.json
kit/v4_1_engines/cloudrig/kit_v4_1_LIKOR/results/rig_inspect.txt = kit/v4_1_engines/cloudrig/kit_v3_LIKO/results/rig_inspect.txt
kit/v4_1_engines/cloudrig/kit_v4_1_T/results/check_map_run.json = kit/v4_1_engines/cloudrig/kit_v4_1_T/results/check_map.json
kit/v4_1_engines/cloudrig/kit_v4_1_T/results/rig_inspect.txt = kit/v4_1_engines/cloudrig/kit_v3_LIKO/results/rig_inspect.txt
kit/v4_1_engines/cloudrig/results/check_v3_T/check_map.json = kit/v4_1_engines/cloudrig/kit_v3_T/results/check_map.json
kit/v4_1_engines/cloudrig/results/check_v4_1_LIKO/check_map.json = kit/v4_1_engines/cloudrig/kit_v4_1_LIKO/results/check_map.json
kit/v4_1_engines/cloudrig/results/check_v4_1_LIKOR/check_map.json = kit/v4_1_engines/cloudrig/kit_v4_1_LIKOR/results/check_map.json
kit/v4_1_engines/cloudrig/results/check_v4_1_T/check_map.json = kit/v4_1_engines/cloudrig/kit_v4_1_T/results/check_map.json
kit/v4_1_engines/cloudrig/review/code_A/check_map.py = kit/v4/code/check_map.py
kit/v4_1_engines/cloudrig/review/code_A/drag_op.py = kit/v4/code/drag_op.py
kit/v4_1_engines/cloudrig/review/code_A/drag_run.py = kit/v4/code/drag_run.py
kit/v4_1_engines/cloudrig/review/code_A/inspect_rig.py = kit/v4/code/inspect_rig.py
kit/v4_1_engines/cloudrig/review/code_A/make_tables.py = kit/v4/code/make_tables.py
kit/v4_1_engines/cloudrig/review/code_A/puppet_tests.py = kit/v4/code/puppet_tests.py
kit/v4_1_engines/cloudrig/review/code_A/rigtools.py = kit/v4/code/rigtools.py
kit/v4_1_engines/cloudrig/review/code_A/rig_tests.py = kit/v4_1/code/rig_tests.py
kit/v4_1_engines/cloudrig/review/code_A/run_headless.py = kit/v4/code/run_headless.py
kit/v4_1_engines/cloudrig/review/code_A/solver_study.py = kit/v4/code/solver_study.py
kit/v4_1_engines/cloudrig/review/code_A/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
kit/v4_1_engines/cloudrig/review/code_A/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
kit/v4_1_engines/cloudrig/review/code_A/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
kit/v4_1_engines/cloudrig/review/code_A/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
kit/v4_1_engines/cloudrig/review/code_A/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
kit/v4_1_engines/cloudrig/review/code_A/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
kit/v4_1_engines/cloudrig/review/code_A/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
kit/v4_1_engines/cloudrig/review/code_B/check_map.py = kit/v4/code/check_map.py
kit/v4_1_engines/cloudrig/review/code_B/drag_op.py = kit/v4/code/drag_op.py
kit/v4_1_engines/cloudrig/review/code_B/drag_run.py = kit/v4/code/drag_run.py
kit/v4_1_engines/cloudrig/review/code_B/inspect_rig.py = kit/v4/code/inspect_rig.py
kit/v4_1_engines/cloudrig/review/code_B/make_tables.py = kit/v4/code/make_tables.py
kit/v4_1_engines/cloudrig/review/code_B/puppet_tests.py = kit/v4/code/puppet_tests.py
kit/v4_1_engines/cloudrig/review/code_B/rigtools.py = kit/v4/code/rigtools.py
kit/v4_1_engines/cloudrig/review/code_B/rig_tests.py = kit/v4_1/code/rig_tests.py
kit/v4_1_engines/cloudrig/review/code_B/run_headless.py = kit/v4/code/run_headless.py
kit/v4_1_engines/cloudrig/review/code_B/solver_study.py = kit/v4/code/solver_study.py
kit/v4_1_engines/cloudrig/review/code_B/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
kit/v4_1_engines/cloudrig/review/code_B/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
kit/v4_1_engines/cloudrig/review/code_B/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
kit/v4_1_engines/cloudrig/review/code_B/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
kit/v4_1_engines/cloudrig/review/code_B/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
kit/v4_1_engines/cloudrig/review/code_B/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
kit/v4_1_engines/cloudrig/review/code_B/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
kit/v4_1_engines/cloudrig/review/code_C/check_map.py = kit/v4/code/check_map.py
kit/v4_1_engines/cloudrig/review/code_C/drag_op.py = kit/v4/code/drag_op.py
kit/v4_1_engines/cloudrig/review/code_C/drag_run.py = kit/v4/code/drag_run.py
kit/v4_1_engines/cloudrig/review/code_C/inspect_rig.py = kit/v4/code/inspect_rig.py
kit/v4_1_engines/cloudrig/review/code_C/make_tables.py = kit/v4/code/make_tables.py
kit/v4_1_engines/cloudrig/review/code_C/puppet_tests.py = kit/v4/code/puppet_tests.py
kit/v4_1_engines/cloudrig/review/code_C/rigtools.py = kit/v4/code/rigtools.py
kit/v4_1_engines/cloudrig/review/code_C/rig_tests.py = kit/v4_1/code/rig_tests.py
kit/v4_1_engines/cloudrig/review/code_C/run_headless.py = kit/v4/code/run_headless.py
kit/v4_1_engines/cloudrig/review/code_C/solver_study.py = kit/v4/code/solver_study.py
kit/v4_1_engines/cloudrig/review/code_C/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
kit/v4_1_engines/cloudrig/review/code_C/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
kit/v4_1_engines/cloudrig/review/code_C/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
kit/v4_1_engines/cloudrig/review/code_C/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
kit/v4_1_engines/cloudrig/review/code_C/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
kit/v4_1_engines/cloudrig/review/code_C/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
kit/v4_1_engines/cloudrig/review/code_C/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
kit/v4_1_engines/cloudrig/review/maps/LIKO.json = kit/v4_1_engines/cloudrig/maps/cloudrig__biped_light__LIKO.json
kit/v4_1_engines/cloudrig/review/maps/LIKOR.json = kit/v4_1_engines/cloudrig/maps/cloudrig__biped_light__LIKOR.json
kit/v4_1_engines/cloudrig/review/maps/T.json = kit/v4_1_engines/cloudrig/maps/cloudrig__biped_light__T.json
kit/v4_1_engines/cloudrig/review/out/check_v4_1_LIKOR/check_map.json = kit/v4_1_engines/cloudrig/kit_v4_1_LIKOR/results/check_map.json
kit/v4_1_engines/cloudrig/review/out/check_v4_1_T/check_map.json = kit/v4_1_engines/cloudrig/kit_v4_1_T/results/check_map.json
kit/v4_1_engines/mixamo/kit_v3_best/results/check_map_run.json = kit/v4_1_engines/mixamo/kit_v3_best/results/check_map.json
kit/v4_1_engines/mixamo/kit_v41_best/results/check_map_run.json = kit/v4_1_engines/mixamo/kit_v41_best/results/check_map.json
kit/v4_1_engines/mixamo/kit_v41_best/results/rig_inspect.txt = kit/v4_1_engines/mixamo/kit_v3_best/results/rig_inspect.txt
kit/v4_1_engines/mixamo/results/check_best/check_map.json = kit/v4_1_engines/mixamo/kit_v41_best/results/check_map.json
kit/v4_1_engines/mixamo/results/check_tester/check_map.json = kit/v4_1_engines/mixamo/kit_v41_best/results/check_map.json
kit/v4_1_engines/mixamo/results/roundtrip_v3/t3_roundtrip.json = kit/v4_1_engines/mixamo/kit_v3_best/results/t3_roundtrip.json
kit/v4_1_engines/mixamo/review/rig/mixamo_best.json = kit/v4_1_engines/mixamo/maps/mixamo_best.json
kit/v4_1_engines/mixamo/review/rig/mixamo_tester.json = kit/v4_1_engines/mixamo/maps/mixamo_tester.json
kit/v4_1_engines/rigcreator/kits/v3_spine1/results/check_map_run.json = kit/v4_1_engines/rigcreator/kits/v3_spine1/results/check_map.json
kit/v4_1_engines/rigcreator/kits/v3_tester/results/check_map_run.json = kit/v4_1_engines/rigcreator/kits/v3_tester/results/check_map.json
kit/v4_1_engines/rigcreator/kits/v4_1_spine1/results/check_map_run.json = kit/v4_1_engines/rigcreator/kits/v4_1_spine1/results/check_map.json
kit/v4_1_engines/rigcreator/kits/v4_1_tester/results/check_map_run.json = kit/v4_1_engines/rigcreator/kits/v4_1_tester/results/check_map.json
kit/v4_1_engines/rigcreator/results/rt_v41_touch_scalelen_on/touch_rig_touch.json = kit/v4_1_engines/rigcreator/results/rt_v41_touch_scalelen_off/touch_rig_touch.json
kit/v4_1_engines/rigcreator/results/rt_v41_touch_unwr_live1/touch_rig_touch.json = kit/v4_1_engines/rigcreator/results/rt_v41_touch_unwr_live0/touch_rig_touch.json
kit/v4_1_engines/rigcreator/review/patch/v41_nofloor/check_map.py = kit/v4/code/check_map.py
kit/v4_1_engines/rigcreator/review/patch/v41_nofloor/drag_op.py = kit/v4/code/drag_op.py
kit/v4_1_engines/rigcreator/review/patch/v41_nofloor/drag_run.py = kit/v4/code/drag_run.py
kit/v4_1_engines/rigcreator/review/patch/v41_nofloor/inspect_rig.py = kit/v4/code/inspect_rig.py
kit/v4_1_engines/rigcreator/review/patch/v41_nofloor/make_tables.py = kit/v4/code/make_tables.py
kit/v4_1_engines/rigcreator/review/patch/v41_nofloor/puppet_tests.py = kit/v4/code/puppet_tests.py
kit/v4_1_engines/rigcreator/review/patch/v41_nofloor/rigtools.py = kit/v4/code/rigtools.py
kit/v4_1_engines/rigcreator/review/patch/v41_nofloor/rig_tests.py = kit/v4_1/code/rig_tests.py
kit/v4_1_engines/rigcreator/review/patch/v41_nofloor/run_headless.py = kit/v4/code/run_headless.py
kit/v4_1_engines/rigcreator/review/patch/v41_nofloor/solver_study.py = kit/v4/code/solver_study.py
kit/v4_1_engines/rigcreator/review/patch/v41_nofloor/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
kit/v4_1_engines/rigcreator/review/patch/v41_nofloor/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
kit/v4_1_engines/rigcreator/review/patch/v41_nofloor/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
kit/v4_1_engines/rigcreator/review/patch/v41_nofloor/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
kit/v4_1_engines/rigcreator/review/patch/v41_nofloor/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
kit/v4_1_engines/rigcreator/review/patch/v41_nofloor/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
kit/v4_1_engines/rigcreator/review/patch/v41_nofloor/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
kit/v4_1_engines/rigcreator/review/rig/map_spine1.json = kit/v4_1_engines/rigcreator/maps/rigcreator__biped_light__spine1.json
kit/v4_1_engines/rigcreator/review/rig/map_spine1_read.json = kit/v4_1_engines/rigcreator/maps/rigcreator__biped_light__spine1_read.json
kit/v4_1_engines/rigcreator/review/rig/map_tester.json = kit/v4_1_engines/rigcreator/maps/rigcreator__biped_light__tester.json
```

