# Not included in this folder

Folder: `window/v6_2`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done. Counts are approximate file counts of the work folder (which also holds the earlier window versions' test scripts).

| Left out | Count | Why |
|---|---|---|
| Blender files (`.blend`, `.blend1`) | 197 | the two try-out scenes and a plain-Blender copy of the tentacle wall (`scenes/`), rig copies the launchers and tests start from, scenes saved by the save / open tests, the reviewer's working copies. `tests/p61/mkscenes61.py` and `scenes/launch_*.json` rebuild and open the scenes |
| tmp folders | 103 files | scratch |
| logs | 841 files | raw console output of the runs (`logs`, `tests/logs`, `review/logs`, `review/reg/logs`) |
| session and userres* | 12 files | working copies made by the launcher and private settings folders of single runs |
| `__pycache__` | 46 | Python caches |
| numpy data (`.npy`) | 4 | per-frame arrays behind result tables |
| `code_pre_rv62` | 6 | state of the code before the review patch; `review/code_patch/*.diff` shows the change |
| `review/code_patch` full copies, `review/code_patch_full` | 6 + 54 | full file copies of the code next to the `.diff` files; `code/` holds the patched state |
| `review/proto` | 54 | the review's prototype copy of the code with the rejected rules (c) and (d); the result tables `review/out/e1_*` are kept |
| `review/_v61_review_copy` | 142 | the copy of the v6.1 review that sat in the folder; it is published with window v6.1 (`../v6_1/review/`) |
| `review/reg` raw output | 31 | raw results of the regression runs; `REG_RESULTS.md` (a pointer to them) and the scripts (`review/reg/scripts/`) are kept. The summary of the regression is in `review/REVIEW.md` and `FIX_REPORT_V6_2W.md` |
| JSON files over 30 KB | 132 | raw per-frame or per-step dumps: 101 in `review/out`, 31 in `tests/out`, among them the final headless run files (`tests/out/p62_final_*/headless_*.json`, `rv62_final_*`) |
| PNG pictures not selected | 7 | copies of plots already published with earlier rounds (`keymap_dopesheet_like.png` in `window/v5_9/pictures/`, `v60_*` plots in `window/v6_0/pictures/`, the two tip plots of the v5.9 round) |
| other launcher variants | - | only `launch_user_window.ps1` and `launch_test_window.ps1` are published |
| `FIX_REPORT_V5_8/V5_9/V6_0/V6_1W.md` | 4 | published in their own folders |
| byte-identical to a published file | see `KIT.md` | files that are the same bytes as a published file |
