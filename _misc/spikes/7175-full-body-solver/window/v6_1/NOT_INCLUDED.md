# Not included in this folder

Folder: `window/v6_1`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done. Counts are file counts of the work folder (which also holds the earlier window versions' test scripts and a copy of the v6.0 review).

| Left out | Count | Why |
|---|---|---|
| Blender files (`.blend`, `.blend1`) | 69 | the two try-out scenes and a plain-Blender copy of the tentacle wall (`scenes/`), rig copies the launchers and tests start from, scenes saved by the save / open tests (`tests/out/p61_*`, `review/out/`), the reviewer's working copies (`review/work`). `tests/p61/mkscenes61.py` and `scenes/launch_*.json` rebuild and open the scenes |
| tmp folders | 8 | scratch |
| logs | 239 | raw console output of the runs (`logs`, `tests/logs`, `review/logs`, `review/reg/logs`) |
| session and userres* | 16 | working copies made by the launcher and private settings folders of single runs |
| `__pycache__` | 32 | Python caches |
| numpy data (`.npy`) | 4 | per-frame arrays behind result tables |
| export files of the review | 4 | `exp.fbx`, `exp.glb`, `exp.bvh`, `exp.abc` (`review/out/ex_*`); the review did not read the exports back |
| `code_pre_rv61` | 3 | state of the code before the review patch; `review/code_patch/*.diff` shows the change |
| `review/code_patch` full copies | 53 | full file copies of the code next to the three `.diff` files; `code/` holds the patched state |
| `review/work` | 67 | three Blender files of the animator's v6.0 hands-on (start file, quit save, autosave) and the rebuilt delivered v6.0 code, used by the round-trip scripts |
| `review/_v60_review_copy` | 138 | the copy of the v6.0 review that sat in the folder; it is published with window v6.0 (`../v6_0/review/`) |
| `review/reg` raw output | 44 | raw results of the regression runs; `REG_RESULTS.md` and the scripts (`review/reg/scripts/`) are kept |
| JSON files over 30 KB | 42 | raw per-frame or per-step dumps (listed below), among them the two files of the final headless run on the patched code (`tests/out/rv61_final_plain`, `rv61_final_rigify`) |
| PNG pictures not selected | 9 | seven pictures of the work folder's `pictures/` that are copies of ones already published (`keymap_dopesheet_like.png` in `window/v5_9/pictures/`, four `v60_*` plots in `window/v6_0/pictures/`) or plots of the v5.9 round (the two tip plots), and two tiny black render captures; this round has no pictures of its own, so two plots were drawn from the numbers in the builder's table and the review (see `EDITS.md`) |
| `FIX_REPORT_V5_8.md`, `FIX_REPORT_V5_9.md`, `FIX_REPORT_V6_0.md` | 3 | the work folder also holds the earlier fix reports; they are published in `window/v5_8`, `window/v5_9` and `window/v6_0` |
| byte-identical to a published file | 197 | files that are the same bytes as a published file (or as the same-named file of `window/v6_0`); listed in `KIT.md` |

The rig files the launchers start from (the plain biped, the Rigify light biped, the tube rigs, Auto-Rig Pro, CloudRig, Mixamo and Rig Creator test rigs) are not part of this record, and no add-on code is in it.

`launch_*.json` in `scenes/` names `tentacle_wall.blend` and `biped_steps.blend`, which must be built first (`tests/p61/mkscenes61.py`).

## JSON files over 30 KB (path, size in KB in the work folder)

```
review/out/iq_autosave_1216/quit_autosave_1216.json  46
review/out/iq_quit/quit_quit.json  46
review/out/iq_start/quit_start.json  46
review/out/pie_plain/pie_plain.json  40
review/out/pie_rigify/pie_rigify.json  38
review/out/pie_tent/pie_tentacle.json  49
review/out/piep_tent/pie_tentacle.json  37
review/out/rt61_steps_baked_1/final_poses_baked.json  241
review/out/rt61_steps_first_1/final_poses_first.json  241
review/out/rt61_steps_inside_1/final_poses_inside.json  242
review/out/rt61_steps_multi_1/final_poses_multi.json  241
review/out/rt61_steps_outside_1/final_poses_outside.json  241
review/out/rt61_steps_random_1/final_poses_random.json  241
review/out/rt61_steps_random_2/final_poses_random.json  241
review/out/rt61_steps_stale_1/final_poses_stale.json  241
review/out/rt61_steps_wholepose_1/final_poses_wholepose.json  241
review/out/rt61_tent_inside/final_poses_inside.json  193
review/out/rt61_tentacle_baked_1/final_poses_baked.json  193
review/out/rt61_tentacle_first_1/final_poses_first.json  193
review/out/rt61_tentacle_multi_1/final_poses_multi.json  193
review/out/rt61_tentacle_multi_2/final_poses_multi.json  193
review/out/rt61_tentacle_outside_1/final_poses_outside.json  193
review/out/rt61_tentacle_random_1/final_poses_random.json  193
review/out/rt61_tentacle_random_2/final_poses_random.json  193
review/out/rt61_tentacle_random_3/final_poses_random.json  193
review/out/rt61_tentacle_stale_1/final_poses_stale.json  193
review/out/rt61_tentacle_wholepose_1/final_poses_wholepose.json  193
review/out/rtp_steps_first_1/final_poses_first.json  241
review/out/rtp_steps_inside_1/final_poses_inside.json  242
review/out/rtp_steps_multi_1/final_poses_multi.json  241
review/out/rtp_steps_random_2/final_poses_random.json  241
review/out/rtp_tentacle_inside_1/final_poses_inside.json  193
review/out/rtp_tentacle_multi_2/final_poses_multi.json  193
review/out/rtp_tentacle_random_1/final_poses_random.json  193
review/out/rtp_tentacle_stale_1/final_poses_stale.json  193
tests/out/p61_final_plain/headless_plain.json  44
tests/out/p61_final_plain_noguard/headless_plain.json  44
tests/out/p61_final_rigify/headless_rigify.json  46
tests/out/p61_final_rigify_noguard/headless_rigify.json  46
tests/out/rv61_final_plain/headless_plain.json  44
tests/out/rv61_final_rigify/headless_rigify.json  46
tests/out/v60_rerun_rigify/headless_rigify.json  46
```
