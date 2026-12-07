# 7171 measure: find a rig's controls by measuring it

Everything lives on D:. Nothing was written to C: and nothing in `D:\LIBRARY` was saved. Report: `FIRST_REPORT.md`.

## Layout

| folder | content |
|---|---|
| `code/measure.py` = `code/measure_frozen.py` | the generic measurer (v1). Frozen copy, sha in `results/FREEZE.txt` and `results/SHA256.txt` |
| `code/measure_v2.py` | second version (analysis changes only, same collection step). Diff: `results/V1_to_V2.diff` |
| `code/measure_dev.py` | the working copy used during development (not the frozen one) |
| `code/rigload.py` | opens the library rigs read only. **Rig names live here, not in measure.py** |
| `code/run_measure.py` | runs a measurer on one rig inside Blender, writes `results/<tag>_<rig>.json` and `_resp.npz` |
| `code/run_guess.py` | runs the old name guesser `guess.py` (imported read only from the earlier spike, no overrides) |
| `code/truth.py`, `code/score.py` | ground truth (the working skeleton JSONs) and scoring A, B, guess-only, body, mirror |
| `code/label.py` | optional stretch C: name-free joint labelling |
| `code/step_study.py` | step size and one-sided / two-sided evidence |
| `code/lib_test.py` | linked + library override test (in memory) |
| `code/hash_test.py` | negative control for the "rig unchanged" hash |
| `code/reanalyse.py`, `code/variants.py` | offline re-analysis of saved collections, ordering variants |
| `code/switch_report.py`, `code/summary.py`, `code/make_tables.py`, `code/compare_results.py`, `code/show.py` | reports |
| `scripts/bf.sh` | headless run, fresh `BLENDER_USER_RESOURCES` on D: per run, kills nothing but its own timeout |
| `results/` | raw JSON per rig, `TABLES.md`, switch reports, step studies |
| `logs/` | stdout/stderr of every run |
| `rigs/rigify_human.blend` | the Rigify human generated here, with a rigid stand-in mesh (own file) |

Result tags: `devF` = development rigs, frozen v1. `heldF` = held-out rigs, frozen v1. `devV2`, `heldV2` = version 2 (offline re-analysis of the same collections).
`dev_*`, `libdev_*` are runs of the working copy during development.

## One command each

```
scripts/online_all.sh      # Blender part, about 15 minutes (Rain alone about 10): Rigify rig, guess.py, measurements, step study, library test, hash test
scripts/offline_all.sh     # plain python, seconds: v2 re-analysis, scoring, labelling, switch reports, TABLES.md
scripts/run_one.sh devF measure_frozen sky      # one rig, frozen measurer
scripts/run_heldout.sh                          # the six held-out rigs, each timed alone
python code/score.py heldF cartoon rain         # scores for some rigs
```

`online_all.sh` was assembled from commands that each ran; it was **not run again as one chain** (not checked as a whole). `offline_all.sh` was run as one chain.
