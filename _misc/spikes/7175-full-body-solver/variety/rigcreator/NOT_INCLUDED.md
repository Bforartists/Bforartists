# Not included in this folder

Folder: `variety/rigcreator`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `logs` | 2 | raw console output |
| folders `tmp` | 2 | scratch copies and temporary run folders |
| files `*.blend` | 3 | Blender files (rig and scene copies; rigs come from the shared test file, see README) |
| files `*.npz` | 45 | numpy result arrays (binary, large raw per-frame samples) |
| files `*.png` | 6 | pictures over 60 KB (screenshots and large sheets); pictures up to 60 KB are kept |
| JSON files over 30 KB | 19 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| text files over 250 KB | 1 | raw dumps |
| byte-identical copies | 13 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
results/bodyturn/r_rigcreator_v53_bt0.json  78
results/bodyturn/r_rigcreator_v53_bt30.json  79
results/tasks/r_rigcreator_v53_tasks.json  465
results/tasks_base/r_rigcreator_v53_base.json  466
results/tasks_read/r_rigcreator_v53_read.json  458
review/out/blind_base/r_rigcreator_v53_blindbase.json  178
review/out/blind_read/r_rigcreator_v53_blindread.json  175
review/out/rerun_read/r_rigcreator_v53_rerun.json  140
review/out/rigall_def/r_rigify_v53_def.json  338
review/out/rigall_org/r_rigify_v53_org.json  334
review/out/rig_def/r_rigify_v53_def.json  123
review/out/rig_org/r_rigify_v53_org.json  120
review/out/tasks_hg/r_rigcreator_v53_hg.json  472
review/out/tasks_hg23/r_rigcreator_v53_hg23.json  457
review/out/tasks_tw0/r_rigcreator_v53_tw0.json  457
review/out/tasks_tw0s23/r_rigcreator_v53_tw0s23.json  458
review/out/x02m_read/r_rigcreator_v53_x02m.json  40
review/out/x02_read/r_rigcreator_v53_x02read.json  46
review/out/x02_tw0/r_rigcreator_v53_x02tw0.json  42
```

## Text files over 250 KB (path, size in KB)

```
results/rig_inspect.txt  331
```

## Byte-identical copies (left out = kept file)

```
variety/rigcreator/maps/rc_spine1.json = kit/v4_1_engines/rigcreator/maps/rigcreator__biped_light__spine1.json
variety/rigcreator/results/chk1/check_map.json = variety/rigcreator/check/check_rc_spine1.json
variety/rigcreator/results/chk_fix/check_map.json = variety/rigcreator/check/check_rc_fixspine.json
variety/rigcreator/results/chk_read/check_map.json = variety/rigcreator/check/check_rc_read.json
variety/rigcreator/review/maps/rc_read.json = variety/rigcreator/maps/rc_read.json
variety/rigcreator/review/maps/rc_spine1.json = kit/v4_1_engines/rigcreator/maps/rigcreator__biped_light__spine1.json
variety/rigcreator/review/maps/rigify.json = kit/v4/code/maps/rigify__biped_light.json
variety/rigcreator/review/maps/rigify_readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
variety/rigcreator/review/out/chk_read/check_map.json = variety/rigcreator/check/check_rc_read.json
variety/rigcreator/review/out/chk_spine1/check_map.json = variety/rigcreator/check/check_rc_spine1.json
variety/rigcreator/review/scripts/rtcheck.py = window/v5_5/review/scripts/rtcheck.py
variety/rigcreator/review/scripts/rvr.py = window/v5_5/review/scripts/rvr.py
variety/rigcreator/scripts/sumw_src.py = kit/v5_3/review/scripts/sumw.py
```

