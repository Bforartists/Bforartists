# Not included

The record keeps text only: sources, scripts, summary tables and the review. Left out (counts and sizes taken from the work folder):

| Left out | Files | Size | Why |
|---|---|---|---|
| raw C++ result dumps (.bin) of the reviewer | 64 | 190.1 MB | binary raw results, regenerable |
| work/ and review/work/: build output (.obj, .exe), logs, scratch copies, perturbed instances (.nsd, .npz) | 80 | 137.0 MB | build output, logs, scratch |
| out/rec_*: the recorded solver instances of the builder (.nsd, and the scenario/log files next to them) | 23 | 112.6 MB | about 111 MB of recorded solver instances; binary data, regenerable |
| review/out/rvrec_*: the reviewer's fresh recorded instances (.nsd) | 5 | 66.7 MB | binary data (66.7 MB), regenerable |
| JSON over 30 KB (per-call profile and timing data, comparison dumps) | 68 | 38.5 MB | bulky data (per-call profiles, comparison dumps); the summary tables made from them are kept |
| per-call timing CSV (one row per solver call) | 76 | 7.7 MB | bulky per-call data; the per-run summaries (`.txt` next to them) and the summary tables made from them are kept |
| compiled programs (.exe) | 7 | 4.0 MB | binary programs; build with the `.bat` files |
| rigs/: the rig files (5 Blender files: a plain biped, a Rigify biped, a tentacle in front of a wall, two variants) | 5 | 0.8 MB | Blender files (binary, and rig files of the shared test set) |
| __pycache__ (Python caches) | 3 | 45 KB | caches |
| logs (.log) | 4 | 2 KB | raw console output |
| **total** | **335** | **557.3 MB** | |

Also left out, by rule: anything over the caps (JSON over 30 KB, other text over 250 KB), every `.csv` (the repository stores `*.csv` through Git LFS, and this record keeps no LFS objects), `.npz`, `.npy`, `.obj`, `.pdb`, `.lib`, `.pyd`, `.blend`, private settings folders. No pictures were found in the work folder, so there are no pictures in the record.

## The recorded solver instances (111 MB) are not in the record

The 8 846 instances the builder recorded (`out/rec_*/*.nsd`, 23 files, 112.6 MB with the files next to them) and the reviewer's fresh ones (`review/out/rvrec_*/*.nsd`, 66.7 MB) are binary data in the neutral `.nsd` format and are too bulky for this record. The tables in `out/` and `review/out/` are what was computed from them. To regenerate them:

1. Get the rig files (a plain biped, a Rigify biped, a tentacle in front of a wall, and a variant of it; they are Blender files and are not included) into `<work>/rigs` and the puppet window v6.1 prototype (`PUPPET_CODE` = its `code` folder, `PUPPET_TESTS` = its `tests/p61` folder). That prototype is not in this folder: it is being published in a separate pull request under `window/v6_1/` of the 7175 spike folder. The instances cannot be regenerated from this record alone.
2. Set `NS_WORK=<work>` (the folder with `cpp`, `scripts`, `out`, `rigs`) and `BFORARTISTS=<bforartists>` (the build folder), then run `scripts/run_rec.sh` (records the drag and hold passes of the plain and the Rigify biped through `scripts/bf_record.py`). The other recordings (tentacle, the finer hold pass, the `extra` battery) use the same `bf_record.py` with its options (`sub=`, `extra=1`, `tag=`, `skipdrag=1`, `skiphold=1`, `nmove=`); the exact command lines of those runs are not saved as scripts in the folder.
3. Build the port with `scripts/build_cpp.bat` (and `build_cpp_avx2.bat`), set `VCVARS64` and `BFA_SRC` first. Timing: `scripts/run_bench.sh`; tables: `scripts/aggregate_bench.py`; profiles inside Bforartists: `scripts/run_profiles.sh`; projection: `scripts/project.py`.
4. The reviewer's data: `review/scripts/run_bf_review.sh` with `review/scripts/rv_record.py` (fresh instances), `run_bench_review.sh` and `agg_bench.py` (timing), `compare.py` (comparison with the C++ dumps made by `review/cpp/dump.cpp`), `pyreplay.py` and `compare_pert.py` (bit check, perturbation), `pyprof.py`, `rv_profile.py` (split and emulation).

## Files left out, by folder (for the large groups)

### raw C++ result dumps (.bin) of the reviewer (64 files, 190.1 MB)

- `review/out/bench_r1/`: 11 files
- `review/out/bench_r2/`: 27 files
- `review/out/dump/`: 26 files

### work/ and review/work/: build output (.obj, .exe), logs, scratch copies, perturbed instances (.nsd, .npz) (80 files, 137.0 MB)

- `review/work/`: 5 files
- `review/work/logs/`: 9 files
- `review/work/pert/`: 22 files
- `review/work/pertpin/`: 16 files
- `work/`: 2 files
- `work/logs/`: 26 files

### out/rec_*: the recorded solver instances of the builder (.nsd, and the scenario/log files next to them) (23 files, 112.6 MB)

- `out/rec_plain/cpp_drag.csv`
- `out/rec_plain/cpp_hold.csv`
- `out/rec_plain/plain_drag.nsd`
- `out/rec_plain/plain_hold.nsd`
- `out/rec_plain/record_plain.json`
- `out/rec_plain_fine/plain_hold_fine.nsd`
- `out/rec_plain_fine/record_plain_hold_fine.json`
- `out/rec_plain_x/plain_extra.nsd`
- `out/rec_rigify/cpp_drag.csv`
- `out/rec_rigify/cpp_hold.csv`
- `out/rec_rigify/record_rigify.json`
- `out/rec_rigify/rigify_drag.nsd`
- `out/rec_rigify/rigify_hold.nsd`
- `out/rec_rigify_fine/record_rigify_hold_fine.json`
- `out/rec_rigify_fine/rigify_hold_fine.nsd`
- `out/rec_rigify_x/rigify_extra.nsd`
- `out/rec_tentacle/cpp_drag.csv`
- `out/rec_tentacle/cpp_hold.csv`
- `out/rec_tentacle/pyreplay_hold.json`
- `out/rec_tentacle/record_tentacle.json`
- `out/rec_tentacle/tentacle_drag.nsd`
- `out/rec_tentacle/tentacle_hold.nsd`
- `out/rec_tentacle_x/tentacle_extra.nsd`

### review/out/rvrec_*: the reviewer's fresh recorded instances (.nsd) (5 files, 66.7 MB)

- `review/out/rvrec_plain/plain_drag.nsd`
- `review/out/rvrec_plain/plain_hold3.nsd`
- `review/out/rvrec_rigify/rigify_drag.nsd`
- `review/out/rvrec_rigify/rigify_hold3.nsd`
- `review/out/rvrec_tentacle/tentacle_drag.nsd`

### JSON over 30 KB (per-call profile and timing data, comparison dumps) (68 files, 38.5 MB)

- `out/`: 1 files
- `out/bench/`: 27 files
- `out/cprof_plain/`: 1 files
- `out/cprof_rigify/`: 1 files
- `out/cprof_tentacle/`: 1 files
- `out/prof_plain_r1/`: 1 files
- `out/prof_plain_r2/`: 1 files
- `out/prof_rigify_r1/`: 1 files
- `out/prof_rigify_r2/`: 1 files
- `out/prof_tent/`: 1 files
- `out/prof_tentacle_r1/`: 1 files
- `out/prof_tentacle_r2/`: 1 files
- `review/out/`: 5 files
- `review/out/bench_r1/`: 11 files
- `review/out/bench_r2/`: 11 files
- `review/out/rvprof_plain/`: 1 files
- `review/out/rvprof_rigify/`: 1 files
- `review/out/rvprof_tentacle/`: 1 files

### per-call timing CSV (one row per solver call) (76 files, 7.7 MB)

- `out/bench/`: 60 files (`<rig>_<kind>_r<repeat>_cpp.csv`, `_cppf.csv` for float, `<rig>_<kind>_avx2.csv`)
- `review/out/bench_r1/`: 8 files
- `review/out/bench_r2/`: 8 files

### compiled programs (.exe) (7 files, 4.0 MB)

- `cpp/replay.exe`
- `cpp/replay_avx2.exe`
- `review/cpp/dump.exe`
- `review/cpp/dump_avx2.exe`
- `review/cpp/dump_fast.exe`
- `review/cpp/dump_grab.exe`
- `review/cpp/replay_rv.exe`

### rigs/: the rig files (5 Blender files: a plain biped, a Rigify biped, a tentacle in front of a wall, two variants) (5 files, 0.8 MB)

- `rigs/biped_steps.blend`
- `rigs/plain_A.blend`
- `rigs/rigify__biped_light.blend`
- `rigs/tentacle_wall.blend`
- `rigs/tentacle_wall_v61w.blend`

### __pycache__ (Python caches) (3 files, 45 KB)

- `review/scripts/__pycache__/rnsd.cpython-313.pyc`
- `scripts/__pycache__/nsd.cpython-313.pyc`
- `scripts/__pycache__/nspack.cpython-313.pyc`

### logs (.log) (4 files, 2 KB)

- `out/bench/load.log`
- `out/bench/load_fine.log`
- `review/out/bench_r1/load.log`
- `review/out/bench_r2/load.log`
