# Not included (step 1)

The record keeps text only: sources, scripts, result tables and the review. Left out of `step1/` (counts and sizes taken from the work folder):

| Left out | Files | Size |
|---|---|---|
| compiled output (.pyd, .exp, .lib, .obj) of 9 builds | 36 | 62.4 MB |
| JSON over 30 KB (per-call replay, comparison and fuzz dumps) | 54 | 99.5 MB |
| per-call comparison dumps and session json of the builder (small summaries are kept) | 29 | 0.3 MB |
| console logs (.log) and work/logs | 182 | 13.0 MB |
| scratch result files (review/out/tmp_*.json) | 3 | 23 KB |
| review session runs (review/out/runs/: per-run json, summaries, budget dumps) | 314 | 14.5 MB |
| recorded trajectories (.npz) | 45 | 137.3 MB |
| Python caches | 4 | 95 KB |
| copy of the prototype window code, test helpers, rig and scene files (win_copy/, review/win62/) | 170 | 7.9 MB |
| builder's own src/ and shim/ (the reviewed files in src/, shim/ are published instead) | 4 | 0.1 MB |
| scratch settings folders | 10 | 1 KB |
| **total** | **851** | **335.1 MB** |

Also left out, by rule: any `.pyd`, `.obj`, `.lib`, `.exe`, recorded solver dumps (`rec_*`, `.nsd`), logs, build folders, `.csv` (the repository stores `*.csv` through Git LFS, and this record keeps no LFS objects) and anything over the size caps (JSON over 30 KB, other text over 200 KB; kept above the JSON cap: `review/out/b_continuity_A.json` 82 KB and `b_continuity_C.json` 43 KB, the sources of the continuity numbers of the README). No pictures exist in the work folder, so no picture is published.

## What the scripts need and cannot get from this record

- **The recorded solver instances** (`.nsd`, the builder's 8 846 and the review's 4 963 calls) are in the work folder of the spike (`NS_WORK/out/rec_*`, see `../NOT_INCLUDED.md`); they are not part of this record either. The replay, fuzz and comparison scripts read them.
- **The window code** (`win_copy/code`: the puppet window v6.1 prototype and its tests, and `review/win62/code`: the v6.2 code the review used) and the rig files (`tests/rigs/*.blend`, `scenes/*.blend`). The scripts refer to them as `$S/win_copy/...` and `$R/win62/...` (in the `.sh` files) or through `PUPPET_WIN`, `PUPPET_CODE`, `PUPPET_TESTS`. The window code is published (or will be published) in its own pull requests under `window/`; the rig files are not published.
- **A compiled `puppet_native.pyd`.** Build it with `scripts/build_module.bat` or `review/scripts/build_rvs.bat`; nothing compiled is published.
- Folders and tools come from environment variables: `NS1_ROOT` (this `step1` folder, for the `.sh` files), `NS_WORK` (the folder that holds `step1` and the spike's `out/`), `BFORARTISTS_EXE`, `BFORARTISTS_PYTHON`, `PUPPET_WIN`, `PUPPET_SHIM`, `PUPPET_CODE`, `PUPPET_TESTS`, `VCVARS64`, `BFA_SRC`, `PUPPET_BFA_EXE`, `PUPPET_PLAIN_BLEND`, `PUPPET_RIGIFY_BLEND`.
- Nothing was run after the staging edits (Bforartists was not started and nothing was built). Python files parse, JSON files parse, shell scripts pass `bash -n`, the launcher parses as PowerShell; the `.bat` files were not run.
