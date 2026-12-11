# Edits made to copied files

The files in this folder are copies of the work folder. Only the edits below were made. Nothing else was changed (Python files compile as before; JSON files parse as before). The numbers in the result files refer to the original runs.

| File | Edit |
|---|---|
| `REPORT_MOTION_VIEW_V1.md` | the local work folder path became `<work>/motion-view-v1/`; the build line now reads "Bforartists 5.3.0 (Blender 5.4.0 Alpha core)" (the original said "Bforartists 5.4.0 Alpha") |
| `TRY_ME.md` | the start block gained one line that sets `$env:BFORARTISTS` to the build folder (`<bforartists>`); the example path of `-Blend` became `<path to your file>.blend` |
| `launch_motion_view.ps1` | the Bforartists build folder is no longer a fixed local path. It comes from the new parameter `-Bforartists <folder>` or from `$env:BFORARTISTS` (the executable is `<folder>\bin\bforartists.exe`); the old variable `MOTIONVIEW_BFA_EXE` was removed; the usage comment names the parameter |
| `tests/run_test.sh`, `tests/run_rigs_speed.sh` | the default executable is `$BFORARTISTS/bin/bforartists.exe` (override with `BFA_EXE`); `run_rigs_speed.sh` reads the rig files from the folder in `MV_RIGS` |
| `review/REVIEW.md` | the full path of a large file in the temp folder became `<temp>\quit.blend`; in the same environment note the drive letter became "the system drive" |
| `review/code_patch/tests_SUMMARY_patched_run.txt` | the file `review/code_patch/v1/tests/out/SUMMARY.txt` of the work folder, renamed (the `v1` copy itself is not published) |

Role words: the original texts already name "the builder" and "the reviewer"; no wording had to be changed.

Not changed on purpose: the diff headers in `review/code_patch/*.diff` still name the work folder's relative paths (`code/...`, `review/code_patch/v1/code/...`, with file times); the plots and pictures; the scripts `code/`, `tests/*.py`, `review/scripts/*.py`.
