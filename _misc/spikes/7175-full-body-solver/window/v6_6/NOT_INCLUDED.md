# Not included in this folder

Folder: `window/v6_6`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done. Anything that v6.5 also left out (see [`../v6_5/NOT_INCLUDED.md`](../v6_5/NOT_INCLUDED.md)) is left out here too.

| Left out | Why |
|---|---|
| Blender files (`.blend`: `scenes/*.blend`, rig and session copies, saved test files) | try-out scenes and copies; `scenes/*.py` and `scenes/launch_*.json` rebuild and open them |
| `session`, `tmp`, `logs`, `userres*`, `__pycache__`, `tests/p66/raw`, `.blend1`, `*.log` | working copies made by the launcher, scratch folders, private settings folders of single runs and raw console output |
| `code_pre_merge66`, `code_pre_rv66`, `code_v65_ref` | earlier states of the code; `review/code_patch/*.diff` shows the review's change, and `code_v65_ref` is window v6.5's code (published in `../v6_5/`) |
| code files equal to window v6.5's | `code/` holds only the seven files that changed (see README). The rest of the v6.5 kit code, maps and tests are in `../v6_5/` and earlier folders |
| `review/kit`, `review/kit_rv`, `review/out/*/*.npz`, `*.npy`, `*.blend` | full copies of the code for the review's runs, and binary result arrays |
| JSON files over 30 KB | raw per-step dumps, among them the raw result files of the final headless runs (`tests/out/*_final_*`, `tests/out/base_*`) and the context-menu entry lists |
| `review/live` (all window runs of the review, with their own settings folders) | screenshots and logs of the self-quitting window runs; three pictures are published in `review/pictures/` |
| `tests/live/screens_run7`, `tests/live/userres_run7`, `tests/live/tmp_run7` | the builder's window screenshots (the review's own window pictures replace them) and the run's private folders |
| `tests/p59` to `tests/p65`, `tests/rv`, `tests/rigs`, `tests/scripts`, `tests/t58`, `tests/v57`, earlier `tests/out` | older batteries, published with their rounds; `tests/p60/h60.py` (read by `tests/p66`) is in `../v6_0/` |
| the other pictures of the solver builder's plots (`l1_plain_thigh_out*.png` and the rest of the soft-limits work folder) | two Rigify plots are published; the soft-limits builder's report `REPORT.md` is not part of this record |
| other launcher variants | only `launch_user_window.ps1` and `launch_test_window.ps1` are published |
| `FIX_REPORT_V5_8` to `V6_5W` | published in their own folders |
