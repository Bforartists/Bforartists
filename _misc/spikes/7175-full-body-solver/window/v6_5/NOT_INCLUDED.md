# Not included in this folder

Folder: `window/v6_5`. Everything below was left out of the published copy of the work folders. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Why |
|---|---|
| Blender files (`.blend`: the two scenes, the rig copies) | the try-out scenes and rig copies the launchers and tests start from. `scenes/launch_*.json` and `scenes/tentacle_wall.py` rebuild and open the scenes (as in v6.3) |
| `session`, `tmp`, `logs` folders, `__pycache__` | working copies made by the launcher, scratch folders and raw console output of the runs |
| `code_pre_rv65` | state of the code before the review patch; `review/code_patch/puppet_window.py.diff` shows the change |
| `review/run_code`, `review/launch_copy`, `review/code_patch` full copies (`puppet_window.py`, `TRY_ME.md`) | full copies of the code, of the text and of the launcher next to the `.diff` files and to `code/`; `code/` holds the patched state |
| the builder's `pictures/` (21 PNG: before and after at UI scale 1 and 1.5, 4x crops, the opacity series) and `tests/out/p65_pics*` | the builder's renders were drawn into a plain 8-bit buffer and carry an alpha artefact (review finding 2); the review's pictures replace them. Five of the review's pictures are published; the other 13 in the review's `review/pictures/` and the PNG files of its `review/out/cmp3` and `review/out/g_*/png` are not |
| JSON files over 30 KB | raw per-step dumps, among them the raw result files of the final headless runs (`tests/out/rv64p_final_*`, `rv65p_final_*`, `review/out/rv65_plain_*`, `rv65_rigify_*`), `tests/out/p65_ctx_steps/entries_steps.json`, `review/out/fin_ctx_steps/entries_steps.json`, and the key map replay step lists `review/out/fin_rv64_*`. The comparison of the final runs is published as `tests/p65/out/rv65p_final_compare.txt` |
| `review/logs` console logs (`*.log`) | raw console output; the exit codes (`batch2.txt`, `hl_batch1.txt`, `hl_alt.txt`, `hl_v64_alone.txt`) are kept |
| `tests/logs`, `tests/rigs`, `tests/out` of earlier rounds and of the final runs, `tests/p59` to `tests/p64`, `tests/rv`, `tests/scripts`, `tests/t58`, `tests/v57` | raw logs, rig copies, earlier outputs and older battery scripts; the older scripts are published with their rounds (window v6.3 and earlier; `tests/p64` with window v6.4). `tests/run*.sh` (small runners) are kept |
| other launcher variants | only `launch_user_window.ps1` and `launch_test_window.ps1` are published |
| `FIX_REPORT_V5_8` to `V6_4W` | published in their own folders |
| part B: `orig_code`, `tmp`, `logs`, the sweep outputs `out/a*` to `out/i*` and the per-run result folders, the builder's 32 plots (`pictures/k_*.png`), the review's other 28 plots, `review/scratch`, `review/out` run folders, `review/code_rk` (a full copy of the code) | raw per-step dumps, intermediate sweeps, and copies of code that `code/solver/` already holds; the tables made from them are published |
| part B: `launch_priority_window.ps1` | the builder's way to start the experiment in a copy of v6.4; `launch_user_window.ps1` of the review replaces it |
| byte-identical to a published file | see `KIT.md`; small files (3 KB or less) that equal an earlier file are kept |
