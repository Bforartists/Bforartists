# Not included in this folder

Folder: `window/v6_4`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Why |
|---|---|
| Blender files (`.blend`; 9 in the work folder: the two scenes, three rig copies, three variety rigs) | the try-out scenes and rig copies the launchers and tests start from. `scenes/launch_*.json` and `scenes/tentacle_wall.py` rebuild and open the scenes (as in v6.3) |
| `session`, `tmp`, `logs` folders, `__pycache__` | working copies made by the launcher, scratch folders and raw console output of the runs |
| `code_pre_rv64` | state of the code before the review patch; `review/code_patch/puppet_window.py.diff` shows the change |
| `review/run_code`, `review/code_patch` full copies (`puppet_window.py`, `TRY_ME.md`), `review/launch_copy` | full copies of the code, of the text and of the launcher next to the `.diff` files and to `code/`; `code/` holds the patched state |
| JSON files over 30 KB | raw per-step dumps, among them the final headless run files (`tests/out/rv64p_final_*`, `rv64_final_*`, `rv64_native_*`, `rv63p_final_*`, `review/out/fin_plain`, `fin_rigify*`, `nat_*`; the comparison is published as `tests/p64/out/rv64p_final_compare.txt` and `review/out/hl_compare.txt`) and `tests/out/p64_ctx_steps/entries_steps.json` (34 KB). Kept although over 30 KB: the key map dumps and the step lists of the keymap finding (`review/out/km_dump_Bforartists.json`, `km_dump_init.json`, `fin_rv64_steps/rv64.json`, `fin_rv64_tentacle/rv64.json`) |
| `tests/p64/raw` | a second copy of the builder's `tests/out/p64_*` outputs |
| `review/out` folders `deliv_rv64_steps`, `k_steps_fin`, `fin_ctx_*`, `fin_plain`, `fin_rigify`, `fin_rigify_b`, `nat_plain`, `nat_rigify`, `plain_map.json` | raw run outputs over 30 KB or duplicates of kept runs |
| `review/logs` console logs (`*.log`) | raw console output; the exit codes (`hl_batch1.txt`, `hl_batch2.txt`, `batch3.txt`) and the solve counts (`native_nat_*.log.summary.json`) are kept |
| `tests/logs`, `tests/rigs`, `tests/out` of earlier rounds and of the final runs | raw logs, rig copies, earlier outputs |
| other launcher variants | only `launch_user_window.ps1` and `launch_test_window.ps1` are published |
| `FIX_REPORT_V5_8/V5_9/V6_0/V6_1W/V6_2W/V6_3W.md` | published in their own folders |
| byte-identical to a published file | see `KIT.md`; small files (3 KB or less) that equal an earlier file are kept |

No picture was made in this round.
