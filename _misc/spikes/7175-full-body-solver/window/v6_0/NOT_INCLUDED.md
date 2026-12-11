# Not included in this folder

Folder: `window/v6_0`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done. Counts are file counts of the work folder (the work folder also holds earlier window versions' texts and 66 MB of raw kit battery output, which is why a few counts are large).

| Left out | Count | Why |
|---|---|---|
| Blender files | 13 | Blender files: the three scene files in `scenes/` (the two try-out scenes and a plain-Blender copy of the tentacle wall), six rig copies the launchers and tests start from, four cost-test scenes. `scenes/tentacle_wall.py` and `review/scripts/mkscenes.py` build the scenes |
| tmp folders | 69 | scratch copies, probes, temporary scenes and run folders |
| logs and .log files | 229 | raw console output of the runs |
| session and userres* | 24 | working copies made by the launcher and private settings folders of single runs |
| __pycache__ | 16 | Python caches |
| numpy data | 19 | per-frame arrays behind the result tables |
| code_pre_rv60 | 4 | state of the code before the review patch; `review/code_patch/*.diff` shows the change |
| scenes_pre_rv60 | 2 | the scene files as delivered before the review (Blender files); the review found their keys stored "minus the layer" (finding 1) |
| review/code_patch | 64 | full file copies of the patched code and scratch; the four `.diff` files are kept, and `code/` holds the patched state |
| review/work | 4 | the two scenes made again with the patch (Blender files) |
| review/kit | 299 | raw results and scratch of the kit battery (66 MB of per-frame arrays and JSON); `KIT_RESULTS.md` and the scripts (`review/kit/scripts/`, with the flip guard prototype `flip.py`) are kept |
| review/reg out | 61 | raw results and scratch of the regression runs; `REG_RESULTS.md` and the scripts (`review/reg/scripts/`) are kept |
| review/reg_patch | 27 | raw results of the regression runs on the patched code |
| JSON files over 30 KB | 12 | raw per-frame or per-step dumps (listed below). The two files of the final headless run on the patched code, `tests/out/rv60_final_plain/headless_plain.json` and `rv60_final_rigify/headless_rigify.json`, are among them |
| PNG pictures not selected | 9 | three plots made in the v5.9 round (`keymap_dopesheet_like.png` is byte-identical to the one in `window/v5_9/pictures/`; the two tip plots show the v5.9 cache method) and six tiny black test captures of test K; 11 pictures are kept |
| FIX_REPORT_V5_8.md | 2 | the work folder also holds the two earlier fix reports; they are published in `window/v5_8` and `window/v5_9` |
| byte-identical | 84 | files that are the same bytes as a file already published in this record (listed in `KIT.md`) |

The rig files the launchers start from (the plain biped, the Rigify light biped, the tube rigs, Auto-Rig Pro, CloudRig, Mixamo and Rig Creator test rigs) are not part of this record, and no add-on code is in it.

The two scenes made again by the reviewer (`tentacle_wall_rv.blend`, `biped_steps_rv.blend`) and the delivered scenes are Blender files and are not included; `launch_*.json` in `scenes/` names `tentacle_wall.blend` and `biped_steps.blend`, which must be built first (see `README.md`).

## JSON files over 30 KB (path, size in KB in the work folder)

```
tests/out/h_plain/bones_plain.json  88
tests/out/h_tool/bones_tool.json  88
tests/out/plain60/headless_plain.json  44
tests/out/plain_v59/headless_plain.json  44
tests/out/plain_v59b/headless_plain.json  44
tests/out/plain_v59_kit61/headless_plain.json  44
tests/out/rigify60/headless_rigify.json  46
tests/out/rigify_v59/headless_rigify.json  46
tests/out/rv60_final_plain/headless_plain.json  44
tests/out/rv60_final_rigify/headless_rigify.json  46
tests/out/ta/ta.json  44
tests/out/tL_KEYS/keymap_KEYS.json  38
```

## PNG pictures not selected

```
pictures/keymap_dopesheet_like.png
pictures/tip_distance_to_plant.png
pictures/tip_travel_per_frame.png
tests/out/tK_plain/r_0010.png
tests/out/tK_plain/r_0011.png
tests/out/tK_plain/r_0012.png
tests/out/tK_tube/r_0010.png
tests/out/tK_tube/r_0011.png
tests/out/tK_tube/r_0012.png
```
