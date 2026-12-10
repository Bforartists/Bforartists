# Not included in this folder

Folder: `variety/arp`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `__pycache__` | 1 | Python caches |
| folders `logs` | 2 | raw console output |
| folders `tmp` | 2 | scratch copies and temporary run folders |
| files `*.blend` | 4 | Blender files (rig and scene copies; rigs come from the shared test file, see README) |
| files `*.npz` | 30 | numpy result arrays (binary, large raw per-frame samples) |
| files `*.png` | 8 | pictures over 60 KB (screenshots and large sheets); pictures up to 60 KB are kept |
| JSON files over 30 KB | 6 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| byte-identical copies | 5 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
results/tasks/r_arp_v53_tasks.json  458
results/tasks2/r_arp_v53_tasks.json  456
review/results/facts_rev.json  53
review/results/erratic/r_arp_v53_erratic.json  71
review/results/erratic2/r_arp_v53_erratic2.json  71
review/results/joints6/r_arp_v53_joints6.json  84
```

## Byte-identical copies (left out = kept file)

```
variety/arp/maps/arp_best_read_v4.json = kit/v4_1_engines/arp/maps/arp__best_read.json
variety/arp/results/rig_inspect.txt = kit/v4_1_engines/arp/kit_v3/results/rig_inspect.txt
variety/arp/results/check_fk/check_map.json = variety/arp/check/check_map_fk_file.json
variety/arp/results/check_v4map/check_map.json = variety/arp/check/check_map_ik_stored_file.json
variety/arp/scripts/drawr.py = kit/v5_2/review/scripts/drawr.py
```

