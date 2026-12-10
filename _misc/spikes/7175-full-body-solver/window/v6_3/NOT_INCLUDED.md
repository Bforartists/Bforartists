# Not included in this folder

Folder: `window/v6_3`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done. Counts are approximate file counts of the work folder (which also holds the earlier window versions' test scripts and outputs).

| Left out | Count | Why |
|---|---|---|
| Blender files (`.blend`, `.blend1`) | 195 | the try-out scenes and rig copies the launchers and tests start from, scenes saved by the save / open tests, the reviewers' working copies. `tests/p61/mkscenes61.py` and `scenes/launch_*.json` rebuild and open the scenes |
| tmp and logs folders | about 870 files | scratch and raw console output of the runs |
| `__pycache__` | 28 | Python caches |
| numpy data (`.npy`, `.npz`) | 126 | per-frame arrays behind result tables, among them the arrays of the deterministic T01 to T17 comparison (`review/out/t17_*`, `tests/p63/out/*`); the comparisons quoted in `README.md` were run on them |
| JSON files over 30 KB | about 320 | raw per-frame or per-step dumps, among them the final headless run files (`tests/out/rv63p_final_*`, `rv63_final_*`, `rv62_final_*`; the comparison is published as `tests/p63/out/rv63p_final_compare.txt`), the Ctrl and Alt raw rows (`tests/out/p63_ctrl_*`) and the pull raw files |
| `review/out` raw per-run folders | 158 files, 200 MB | the pull and battery outputs of the review's designs (`e1` to `h6`, `pull_*`, `t17_*`, `base`, `b63`); the tables made from them are kept (`review/out/item2_agg.txt`, `sum_round2.txt`) |
| `review/item1/out`, `review/item34/out` raw rows | about 900 files | per-case rows of the Ctrl and Alt runs and of the pie, state, round-trip and random-session runs; `review/item1/out/TABLES.txt` and `review/item34/out/colour/` are kept |
| `review/reg` raw output and logs | about 1170 files | raw outputs and logs of the regression runs; the summaries (`review/reg/logs/summary_*.txt`, `hl_stable.txt`, `hl_compare.txt`, `launcher_dryrun*.txt`) and the scripts are kept |
| `code_pre_rv63` | 68 | state of the code before the review patch; `review/code_patch/*.diff` shows the change |
| `review/code_patch` full copies, `review/code_patch_full`, `review/item1/code*`, `review/item2/code`, `review/item34/code` | about 700 | full copies of the code next to the `.diff` files; `code/` holds the patched state. The review's solver with its experiments is kept as `review/item2/solve_puppet_experiment.py` |
| `review/item1/*.diff`, `review/item34/puppet_window.py.diff`, `review/item34/TRY_ME.md` | 5 | intermediate copies of the separate runs; the merged patch is `review/code_patch/` and the text is `TRY_ME.md` |
| PNG pictures not selected | 26 | copies of plots published with earlier rounds, the many variants of the review's marker and hover renders (the before / after renders and the final marker sheets are kept), and one further pull plot (`review/pictures/rv63_item2_uarm_back_plain.png`) |
| `tests/out` of earlier rounds, `tests/logs`, `tests/rigs` | - | outputs of the v6.1 and v6.2 batteries (published with those rounds where small) |
| other launcher variants | - | only `launch_user_window.ps1` and `launch_test_window.ps1` are published |
| `FIX_REPORT_V5_8/V5_9/V6_0/V6_1W/V6_2W.md` | 5 | published in their own folders |
| byte-identical to a published file | see `KIT.md` | files that are the same bytes as a published file |
