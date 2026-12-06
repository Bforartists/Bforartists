# Spike 7175: full body posing with pins

Research spike on whether a solver on a reduced body skeleton (about 22 joints) can drag a character with both feet pinned and write the result to the rig's own controls, without adding anything to the rig. Start with `FINDINGS.md`. It is a record, not a feature: the code is throwaway. All numbers are headless (no drawing, no GPU, no viewport).

## Folder

- `FINDINGS.md`: the reviewed findings.
- `RESULTS.md`, `REPRODUCTION.md`, `CHANGELOG.md`: part 1 report, rerun check, what was done.
- `RIGS_RESULTS.md`: part 2 report (starts with "Corrections after review").
- `RIGS_ROUND2.md`: part 3, three more rig files (Mixamo, Body Mechanics, wooden doll), reviewed.
- top level `*.py`, `run_all.ps1`: part 1 (generated Rigify human).
- `p2\`: part 2 (six other rigs). `p2\results\` holds the raw numbers.
- `review\`, `review2\`: the independent checks of part 1 and part 2.
- `p2odymech`, `p2\mixamo`, `p2\woodendoll`: the part 3 runs. `p2eview3\`: their independent checks.

## Running part 1 (Rigify human)

Needs a Bforartists build. The build path is named at the top of `run_all.ps1`, change it to yours. Python 3 with numpy is needed for the report.

    powershell -File run_all.ps1

It runs these in order, each in background mode: `a1_make_rig.py` (generate the Rigify human, save `rig.blend`), `a2_rig_cost.py` (cost of a rig update), `b0_skeleton.py` (reduced skeleton), `b_run.py` (solvers on drags D1 to D6), `c_writeback.py` (write to the rig and compare deform bones). Then `report_gen.py` writes `RESULTS.md` from `results.json`.

## Running part 2 (six rigs)

The rigs are not included. Their paths are in `p2\rigio.py` and point to a local library, change them. The six used: a plain game skeleton FBX, the Animation Fundamentals "sky" rig, Rain v2, a cartoon character rig, a game character rig, and MrBHead.

One script per step, through `p2\run_bf.ps1` (background mode, auto execution off, timeout). The rig keys are listed in `p2\rigio.py`. The docstring of each script gives its arguments; they were not rechecked for this README.

    powershell -File p2\run_bf.ps1 inventory.py 300 <key> <out.json>
    powershell -File p2\run_bf.ps1 run_rig.py 1800 <key> guess <out.json>
    powershell -File p2\run_bf.ps1 run_rig.py 1800 <key> full <out.json>

`guess` stops after the rig description guess. `full` also runs the overrides (`p2\overrides.py`), the cost test, the write-back and the "nothing added" check. `p2\report_rigs.py` rebuilds `RIGS_RESULTS.md`, which overwrites the corrections added after the review, so copy them first.

The review scripts in `review2\` read copies of the rigs from `review2\work\`, which is not part of the record.

## Rigs used and credits

The rig files are not part of this folder. Only names, measurements and scripts are.

| Rig | Author, source | Licence |
|---|---|---|
| Animation Fundamentals rigs (`sky`) | Blender Studio, cloud.blender.org | CC-BY-SA 4.0 |
| Rain v2 | Blender Studio | CC-BY |
| Fantasy Cartoon Character | Shados, blendswap.com/blends/view/50358 | CC-BY 3.0 |
| MrBHead | author not recorded with the file | CC0, as named in the file |
| Body Mechanics Rigs | author not recorded with the file | CC0, as named in the file |
| Wooden doll character | DUDEgram | CC-BY, as named in the file |
| X Bot | Mixamo, Adobe | Mixamo terms: free to use, the file is not redistributed |

Two more rigs were measured locally and are named only as "plain game skeleton" and "game character
rig". Their raw result files are left out.

## Notes

- The library files were opened read only and never saved.
- Nothing was added to any rig; only custom property values were changed for the FK tests and restored.
- The file-open failures in part 2 come from a bug in the build used, not from the rigs (see `FINDINGS.md`).
