# Changelog

Plain log of what was done in this folder, newest last.

## Part 1: restoring the spike

- The folder held a partial recovery: older and corrected scripts mixed, `report_gen.py` with a syntax error, no `RESULTS.md`, no final `results.json`.
- The saved command log of the original run (ordered shell commands and file writes, not included here) was replayed step by step into an empty folder with every
  program start (the Blender executable, PowerShell runs, waiting loops) replaced by a no-op. That reproduces each script as it was after the last
  heredoc/Write plus all later inline patches (sed and python replace commands).
- Two things in the replay needed care: (1) the first replay skipped every step whose text contained the word "until" and so lost the final
  `c_writeback.py` (the version with the `fk1` mode); fixed by skipping only the real wait loops; (2) the final inline patches of `report_gen.py` left a literal
  backslash-n between two statements (a syntax error): those two places were turned into real line breaks, nothing else in the file was changed.
- The restored scripts replaced the partial ones; the partial files are kept in `_partial_before_restore/` together with the replay helper.
- `review/` (check scripts of an independent reviewer) was left untouched.
- The whole pipeline was re-run with `run_all.ps1` (rig generation, rig cost, skeleton, solvers, write-back, report). Results: `results.json`, `RESULTS.md`, `run_status.json`.

## Part 2: rigs we did not build

- New folder `p2/`: `rigio.py` (open library files read only, never saved), `inventory.py`, `guess.py` (the single generic guesser),
  `writer.py` (generic write-back to controls, skeleton builder, drags in the character's own frame), `overrides.py` (the hand-written per-rig table),
  `run_rig.py` (one rig: guess, overrides, cost, write-back, nothing-added check), `report_rigs.py` (builds `RIGS_RESULTS.md`).
- Raw numbers: `p2/results/*.json`. Nothing under `D:\LIBRARY` was written. All runs: background mode, `--disable-autoexec`, timeouts, only own processes.

### Part 1 results of the restored pipeline

`REPRODUCTION.md` lists original numbers next to the rerun. After the first restore run the `a2_rig_cost.py` timings were about 1.6 times slower than the
original while the machine was busy with other work; a standalone rerun (`a2_rerun.json`) and the final full run (`results.json`, `RESULTS.md`, `run_status.json`) match the original.
`_partial_before_restore/replay_from_log.py` is the replay helper (its scratch-folder path was generalised afterwards and the edited helper was not run again).

### Part 2 work log

- Inventory of all six files (`p2/inventory.py`, `p2/results/inv_*.json`). `rain_v2.1.blend` and `MrBHead.blend` do not open with `File > Open` in this build; their data blocks (objects, texts) are read with `bpy.data.libraries.load` (`p2/rigio.py`). A decompressed copy of the Rain file was made once in `rigs_work/` to test whether gzip was the cause (it was not) and deleted again.
- Guesser `p2/guess.py` written once and extended three times while looking at the first guesses (deform-flag fallback, height based spine rule, custom-shape rule, parent-chain rule, IK-overlay rule). The final guess for every rig was produced by the same final code; `p2/overrides.py` holds the hand-written knowledge per rig.
- `p2/writer.py`: generic skeleton builder (synthetic anatomical rest frames, hinge axes, virtual joints), generic write-back (one or two updates per step), IK mode; `p2/drags_gen.py`: the part 1 drags in the character's own frame, scaled by leg length; `p2/run_rig.py`: one rig; `p2/report_rigs.py` + `p2/rig_notes.py`: `RIGS_RESULTS.md`.
- Findings that changed the code while working (all kept as evidence in `RIGS_RESULTS.md`): custom property writes need `rig.update_tag()` before drivers re-evaluate; bone roll breaks the part 1 joint limits; control pivots differ from deform joints.
- Nothing was written under `D:\LIBRARY`; the only Blender processes started were the ones launched through `p2/run_bf.ps1` and `run_all.ps1` (each waits for its own process id and has a timeout).
