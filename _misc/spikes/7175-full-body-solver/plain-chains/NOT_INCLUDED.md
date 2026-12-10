# Not included in this folder

Folder: `plain-chains`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `__pycache__` | 4 | Python caches |
| folders `blends` | 2 | generated Blender test files (regenerate with the scripts) |
| folders `logs` | 2 | raw console output |
| folders `tmp` | 2 | scratch copies and temporary run folders |
| folders `userres* (private settings folders of single runs)` | 30 | scratch |
| files `*.npz` | 14 | numpy result arrays (binary, large raw per-frame samples) |
| JSON files over 30 KB | 2 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| byte-identical copies | 20 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
review/out/s2_touch_A_nux.json  56
review/out/s2_touch_A_nuz.json  92
```

## Byte-identical copies (left out = kept file)

```
plain-chains/code/rigtools.py = kit/v4/code/rigtools.py
plain-chains/code/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
plain-chains/code/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
plain-chains/results/maps/A_facts_merged.json = plain-chains/results/maps/A_desc_merged.json
plain-chains/results/maps/A_fitposed_merged.json = plain-chains/results/maps/A_desc_merged.json
plain-chains/results/maps/A_keys_merged.json = plain-chains/results/maps/A_desc_merged.json
plain-chains/results/maps/A_merged.json = plain-chains/results/maps/A_desc_merged.json
plain-chains/results/maps/A_o180_merged.json = plain-chains/results/maps/A_desc_merged.json
plain-chains/results/maps/A_pins_merged.json = plain-chains/results/maps/A_desc_merged.json
plain-chains/results/maps/A_pp_merged.json = plain-chains/results/maps/A_desc_merged.json
plain-chains/results/maps/A_touch_merged.json = plain-chains/results/maps/A_desc_merged.json
plain-chains/results/maps/A_touch_strict.json = plain-chains/results/maps/A_fit_strict.json
plain-chains/results/maps/B_facts_merged.json = plain-chains/results/maps/B_desc_merged.json
plain-chains/results/maps/B_fitposed_merged.json = plain-chains/results/maps/B_desc_merged.json
plain-chains/results/maps/B_keys_merged.json = plain-chains/results/maps/B_desc_merged.json
plain-chains/results/maps/B_merged.json = plain-chains/results/maps/B_desc_merged.json
plain-chains/results/maps/B_o180_merged.json = plain-chains/results/maps/B_desc_merged.json
plain-chains/results/maps/B_pins_merged.json = plain-chains/results/maps/B_desc_merged.json
plain-chains/results/maps/B_pp_merged.json = plain-chains/results/maps/B_desc_merged.json
plain-chains/results/maps/B_touch_merged.json = plain-chains/results/maps/B_desc_merged.json
```

