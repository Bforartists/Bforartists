# Not included in this folder

Folder: `kit/v4`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `__pycache__` | 4 | Python caches |
| folders `_exploratory` | 1 | exploration runs, not cited |
| folders `logs` | 4 | raw console output |
| folders `tmp` | 4 | scratch copies and temporary run folders |
| folders `userres* (private settings folders of single runs)` | 61 | scratch |
| JSON files over 30 KB | 33 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| rig inspection dumps over 30 KB | 1 | complete structure of rigs made by third-party add-ons or of whole rig files; bulk that no report cites |
| byte-identical copies | 7 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
kit_v3/results/pinned_rig_pinned.json  145
kit_v3/results/t1_t2_fit_shift_mesh.json  115
kit_v3/results/touch_rig_touch.json  101
kit_v4/results/pinned_rig_pinned.json  277
kit_v4/results/t1_t2_fit_shift_mesh.json  115
kit_v4/results/touch_rig_touch.json  272
results/SUMMARY_V3_V4.json  241
results/v3_fit/t1_t2_fit_shift_mesh.json  115
results/v3_pinned/pinned_rig_pinned.json  277
results/v3_touch/touch_rig_touch.json  281
results/v4L_pinned/pinned_rig_pinned.json  277
results/v4L_touch/touch_rig_touch.json  271
results/v4readorg_fit/t1_t2_fit_shift_mesh.json  113
results/v4_fit/t1_t2_fit_shift_mesh.json  115
results/v4_pinned/pinned_rig_pinned.json  277
results/v4_touch/touch_rig_touch.json  272
review/out/cmp_drag_all.json  56
review/out/drag_all_v3+nolimits.json  122
review/out/drag_all_v3.json  122
review/out/drag_all_v4+nolimits.json  122
review/out/drag_all_v4+readorg.json  122
review/out/drag_all_v4.json  122
review/out/drag_all_v4L.json  122
review/out/drag_all_v4z.json  122
review/out/family_v3+nolimits.json  44
review/out/family_v3.json  44
review/out/family_v4+nolimits.json  45
review/out/family_v4.json  45
review/out/family_v4L.json  45
review/out/family_v4z.json  44
review/out/inspect_controls.json  40
review/out/repeat_cycles_v3.json  253
review/out/repeat_cycles_v4.json  252
```

## Rig inspection dumps over 30 KB (path, size in KB)

```
kit/v4/kit_v3/results/rig_inspect.txt  218
```

## Byte-identical copies (left out = kept file)

```
kit/v4/kit_v3/results/check_map_run.json = kit/v4/kit_v3/results/check_map.json
kit/v4/kit_v4/results/check_map_run.json = kit/v4/kit_v4/results/check_map.json
kit/v4/kit_v4/results/rig_inspect.txt = kit/v4/kit_v3/results/rig_inspect.txt
kit/v4/results/v3_check/check_map.json = kit/v4/kit_v3/results/check_map.json
kit/v4/results/v3_roundtrip/t3_roundtrip.json = kit/v4/kit_v3/results/t3_roundtrip.json
kit/v4/results/v4_check/check_map.json = kit/v4/kit_v4/results/check_map.json
kit/v4/results/v4_roundtrip/t3_roundtrip.json = kit/v4/kit_v4/results/t3_roundtrip.json
```

