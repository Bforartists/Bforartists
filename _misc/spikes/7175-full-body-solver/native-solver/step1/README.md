# Native puppet solver, step 1: a C++ module behind the prototype window

Issue #7175 (research task, stays open). Status: research record, 2026-12-10. Build used: Bforartists 5.3.0 (Blender 5.4.0 Alpha core), Windows, MSVC 2022, headless runs only. Nothing here changes Bforartists itself; the module is not part of the program and is loaded by the prototype window only when a switch is set. This folder follows the native solver spike (`../README.md`, section 3.8 "recommended build steps": step 1 = a stand-alone Python extension with a switch and a shadow mode).

## 1. Overview

The puppet solver of the posing prototype (the part that turns "drag this hand, keep both feet planted" into joint rotations) is written in Python with numpy. The spike showed that a C++ port of its inner solve gives the same poses and is much faster. Step 1 puts that port into a real, loadable form: a stand-alone CPython extension module `puppet_native` (C++17 and Eigen, no Bforartists source file touched) and a Python shim, `native_shim.py`, that lets the prototype window call it without editing the window's files. The shim has three modes: 0 (off, the window is exactly as before), 1 (the C++ module answers every solve it supports; Python answers the rest) and shadow (Python answers, the C++ module runs beside it and every difference is logged). An independent review rebuilt the module, replayed 13 809 recorded solver calls, timed the window in all modes and attacked the module's boundary. The port gives the same poses on all 13 809 calls (worst difference 1.7e-7 mm, repeats bit-identical). In the window a drag step becomes about 3 times faster on light rigs and 1.6 times on Rigify; a Live hold frame gains only 1.1 to 1.7 times, because the Python around the solver dominates there. With a still mouse the pose no longer drifts on (Python up to 182 to 194 mm per tick depending on the repeat, C++ 27 mm in both) and the jump at release is far smaller (p95 Python 132 to 188 mm depending on the repeat, C++ 14 mm in both, plain biped). The review also found four ways to crash the module or read freed memory at the Python boundary (none reachable through the window's own calls), one crash inside the solver and one shim fault that brought back load dependence; all are fixed in the published (reviewed) files, and the fixed module gives bit-identical results. The builder's own narrative report does not exist as a file: this README is written from the review, the sources and the result files in `out/` and `review/out/`.

## 2. In plain language

### 2.1 What is in the module

- `src/puppet_native.cpp`: the CPython extension (C API and buffer protocol, no numpy C API). Class `NativePuppetSolver(skeleton, settings, globals)`, method `solve(...)` with the same inputs as the Python `PuppetSolver.solve` plus an optional iteration budget, `set_geometry(off, rest_len)`, `stats()`. It includes the grab point (skin drag) and the tuned linear solve (LDLT with a symmetric product) that the spike's port did not have (they were review copies there). Double precision only. It never reads the clock, holds no global state, releases the GIL during a solve, and refuses (exception) anything it does not port or any bad input instead of returning a wrong result.
- `src/puppet_solver.hpp`, `src/nsd.hpp`: the solver port of the spike and the neutral record reader (these are the reviewed, patched versions; `review/patch/*.diff` shows what the review changed).
- `shim/native_shim.py`: switches the window's solver factory from outside (no window file is edited). Environment: `PUPPET_NATIVE` (0 | 1 | shadow), `PUPPET_NATIVE_DIR` (folder of `puppet_native.pyd`), `PUPPET_NATIVE_LOG`, `PUPPET_NATIVE_BUDGET` (`none` is the default after the review).
- `launcher/native_boot.py` and `launcher/launch_user_window.ps1`: the boot script the window needs before it registers, and the launcher with `-Native 0|1|shadow`. The launcher here has no local default paths (see `EDITS.md`).

### 2.2 Same poses?

Yes. Source: `review/out/a_replay_patched.json` (`total`), `review/out/a_replay_default.json`, `out/a_replay/builder_default.txt`, `out/a_replay/review_default.txt`.

| check | result | file |
|---|---|---|
| recorded calls replayed | 13 809 of 13 809 solved, 0 errors (8 846 recorded by the builder plus 4 963 recorded again by the review) | `a_replay_patched.json` |
| worst difference to the recorded Python result | 1.7e-7 mm and 1.4e-7 degrees; 0 calls over 0.01 mm (the builder's 8 846 alone: 1.1e-8 mm) | `a_replay_patched.json`, `builder_default.txt` |
| same call twice, fresh object against reused object | bit-identical (13 809 calls, 2 767 fresh-object checks) | `a_replay_patched.json` |
| calls the clock had cut in Python, replayed with Python's iteration count | 128, all equal, cut flag equal | `a_replay_patched.json` |
| build with Eigen asserts on, all recorded calls | no assert | `a_replay_checked.json` |
| unpatched module against patched module | the SHA-1 over all replayed results is the same (`4cde57a597e66202fd0e5570f09d7f60739acdfb`) | `a_replay_default.json`, `a_replay_patched.json` |

The iteration count differs on 1 075 calls (826 of the builder's 8 846, 249 of the review's 4 963). It is a rounding tie in the first iteration (Python 1 iteration, native 4 to 9); on those calls the poses agree to 5.7e-13 mm at worst (`iter_differs_max_pos_mm` in `a_replay_patched.json`).

### 2.3 How much faster inside Bforartists

Headless runs of the builder's gestures, 3 interleaved repeats, order flipped per repeat; median in ms, Python (mode 0) to C++ (mode 1). Source: `review/out/c_timing.md` (the review's runs) and `out/d_timing.md` (the builder's runs).

| rig | gesture | review, mode 0 to mode 1 | speed-up | builder, mode 0 to mode 1 |
|---|---|---|---|---|
| plain biped | drag step | 7.6 to 2.3 | 3.34x | 7.56 to 2.34 |
| Rigify biped | drag step | 16.0 to 9.9 | 1.61x | 15.31 to 9.60 |
| tentacle | drag step | 4.2 to 1.3 | 3.21x | 4.14 to 1.31 |
| stepping biped | drag step | 7.9 to 2.3 | 3.41x | 7.55 to 2.26 |
| plain biped | Live hold frame (first visit) | 19.7 to 15.1 | 1.30x | 19.21 to 15.21 |
| Rigify biped | Live hold frame (first visit) | 37.8 to 35.1 | 1.08x | 37.16 to 31.37 |
| tentacle | Live hold frame (first visit) | 14.6 to 8.7 | 1.68x | 14.47 to 8.70 |
| stepping biped | Live hold frame (first visit) | 22.5 to 16.5 | 1.37x | 21.86 to 15.96 |

The two series agree within a few percent, except the Rigify hold frame (1.08x in the review's runs against 1.18x in the builder's; its spread over repeats is large, 36.7 to 42.2 ms, review `c_timing.md`). The review's patched build with the patched shim cost nothing extra (one run each, `c_timing.md`, last column).

Why Rigify and the hold frames gain so little: the solver is only a part of those frames. A hold frame reads the rig, writes the controls and waits for Blender's evaluation, all in Python; on Rigify, reading the rig alone is about 40 % of a hold frame (the spike's review, `../review/REVIEW.md`). A faster solver cannot remove that. The shim itself adds 19 to 39 microseconds per call, next to C++ calls of 180 to 260 microseconds (`review/out/probe/overhead_*.json`).

### 2.4 What the animator feels

Source: `review/REVIEW.md` (section B and the continuity table), `review/out/b_continuity_A.json`, `review/out/b_continuity_C.json`.

- Drift with a still mouse: Python keeps catching up (up to 182 to 194 mm per tick on the plain biped, depending on the repeat); C++ is already there (27 mm at most, in both repeats). Source `b_continuity_A.json`, `still_dm_max`: 181.6 and 193.9 in the two repeats of mode 0, 26.9 in both repeats of mode 1. The review's table prints the first repeat only.
- Release: Python often jumps when the button comes up, because the pending pose is solved tight only then (p95 132 to 188 mm depending on the repeat, max 837 mm on the plain biped). C++ p95 14 mm, max 220 mm, the same in both repeats. Source: `by_source.puppet_window.release_p95` in `b_continuity_A.json`: 132.4 and 187.9 in the two repeats of mode 0, 13.8 in both of mode 1. The review's table prints the first repeat only. Over all releases of the run (`release_jump_p95`): Python 22.8 and 38.5 mm, C++ 5.1 mm in both.
- A fast flick is followed in the same frame instead of over several ticks. The body can swing a long way in one frame when the mouse jumps; the flip guard catches the same frames in both modes (12 / 11 / 4 / 12 on the four scenes).
- Skin (grab point) drags of the chest on the plain biped can end up to 25.9 mm different at a hand or head tip. The C++ pose has the lower cost by Python's own cost function (0.2 to 57 % lower): Python stalls on a rounding tie, the C++ solve keeps going downhill.
- Calls the clock cut in Python differ from C++ because the C++ call runs to its iteration cap instead: 0.6 to 4.5 % of calls, median 0.2 to 5.4 mm, p95 22 to 157 mm, max 213 to 588 mm (review table "clock-cut calls").

### 2.5 What the review found and fixed in the module

Four ways to crash the module or read freed memory at the Python boundary, one crash inside the solver, and some small undefined behaviour. None can happen through the window's own calls (it passes tuples, numpy arrays and plain numbers). All are fixed in the published files (marked `RVS1 (finding N)` in the sources):

1. a list or dict handed in can be changed by Python code while the loader reads it (use after free; 4 different access violations in `review/out/a_boundary_default.json`);
2. `__init__` on an object that is solving frees the solver under the running call;
3. a skeleton with no rotating joint reads one double past the end (the loader now refuses it, as Python raises too);
4. integer divide by zero when a call has no task row (`rankUpdate` with 0 rows, 48 or more degrees of freedom);
5. small undefined behaviour in the loader (out-of-range double to int casts; elements read with the size of the format letter instead of the buffer's item size).

Fuzz of the module boundary on an assert-enabled build (`review/out/a_fuzz_orig_checked.json`, `a_fuzz_patched_checked.json`): the original checked build crashed in 20 of 20 chunks (20 000 trials); the patched build ran 200 000 trials with 0 crashes. `review/out/a_fuzz_patched_checked_small.json` is an earlier, smaller run of the patched build (4 000 trials, 3 of 8 chunks crashed with `0xc0000094`, the divide by zero of fault 4) made before that fix was in; it is kept as part of the record and does not describe the delivered state. The C++ fixes change no result: the replay hash above is the same before and after. Also fixed in the shim: its clock budget turned the Python deadline into an iteration budget, which brought back load dependence (1 to 4 native calls cut per session under CPU load); the default is now `PUPPET_NATIVE_BUDGET=none` (the native solve always runs to its own cap, measured at most about 5.2 ms per call). A silent fallback to Python now prints one console line per reason. Memory over 20 000 solves, 10 000 failing calls and 2 100 objects made and dropped does not grow (`review/out/a_mem_patched.json`).

### 2.6 What was not tested

- A real window: tablet input, undo, file reload, add-on re-register in a live session (only reasoned in the review). No hands-on result was recorded at the time of this staging.
- Other rigs than the plain biped, the Rigify light biped, the tentacle and the stepping biped (the variety rigs were not run).
- Long sessions (the longest were about 3 minutes) and memory over hours.
- Linux and macOS (finding 5 matters there; the build script is for Windows and MSVC only).
- Along-bone pins, limit modes other than "stops" and several dormant options were never exercised (the module refuses what it does not port).

## 3. Technical details

### 3.1 Third-party code

Eigen is not vendored here. The module was built against the Eigen headers of the Bforartists library folder (`lib/windows_x64/eigen/include/eigen3`, version header 3.5.0.1, a development snapshot after 3.4; the library build recipe `build_files/build_environment/cmake/versions.cmake` pins Eigen commit `8a1083e9bf41b91fdea6546681f806154efdc25a`). A system install of Eigen with the same headers should work as well; no other Eigen version was tried. Python headers and import library come from the same library folder (Python 3.13). The solver includes only `Eigen/Dense`.

### 3.2 Build

`scripts/build_module.bat [default|avx2|lu|lu_avx2|checked]` (MSVC 2022, `/O2 /std:c++17`, `/DEIGEN_DONT_PARALLELIZE`); the result must stay named `puppet_native.pyd`. It needs the environment variables `VCVARS64` (path of `vcvars64.bat`) and `BFA_SRC` (the Bforartists source folder with the library folder). The review's builds: `review/scripts/build_rvs.bat` (`default`, and `checked` with `review/scripts/rvs_assert.h` forced in, so an assert prints one line and exits with code 3 instead of opening a dialog). `default` is the tuned linear solve (LDLT with a symmetric product), plain SSE2 x64; the `avx2`, `lu` and `lu_avx2` variants were built to compare (the builder's robustness run per variant: `out/e_robust_default.txt` and `out/e_robust_*.json`; the spike's section 3.5 discusses the variants).

### 3.3 Switching it on

```
$env:PUPPET_BFA_EXE = "<bforartists executable>"; $env:PUPPET_PLAIN_BLEND = "<plain biped .blend>"
.\launch_user_window.ps1 -Rig plain -Native 1 -NativeDir <folder of puppet_native.pyd> -NativeShim <folder of native_shim.py> -NativeBoot <path of native_boot.py>
```

The launcher is a patched copy of the window's own `launch_user_window.ps1` (the review's diff is `review/patch/launch_user_window.ps1.diff`). It does not run from this folder: copy it into the puppet window v6.2 folder (keep the window's original), next to that window's `code/` folder, because it starts `code/launch_user.py` from its own folder and writes `session/`, `tmp/`, `logs/` there. It sets `PUPPET_NATIVE`, `PUPPET_NATIVE_DIR`, `PUPPET_SHIM`, `PUPPET_NATIVE_CODE`, `PUPPET_NATIVE_LOG`, `PUPPET_NATIVE_BUDGET=none` for the window, restores the caller's environment, and puts `--python native_boot.py` before the window's own script. `-Native 0` (the default) is exactly the old start and needs none of the three `-Native*` paths; with `-Native 1|shadow` all three are required. It always needs `PUPPET_BFA_EXE` (the executable); `-Rig plain` needs `PUPPET_PLAIN_BLEND`, `-Rig rigify|rigify_def` needs `PUPPET_RIGIFY_BLEND` (the rig files); the generic form `-Blend <file.blend> -Map <map.json|auto>` needs neither. The window code (`code/` of the puppet window v6.2) is not part of this record.

### 3.4 Reconstructing the delivered state

The main files are the reviewed state: `src/`, `shim/`, `launcher/`. The builder's earlier state is not published; `review/patch/*.diff` are the review's diffs from the builder's files to the reviewed files (`puppet_native.cpp.diff`, `puppet_solver.hpp.diff`, `native_shim.py.diff`, `launch_user_window.ps1.diff`, `native_boot.py.diff`), with the local paths replaced by placeholders. The published files also carry a licence header and the path edits of `EDITS.md`, so the diffs apply with an offset, not byte for byte.

### 3.5 Scripts and results

- `scripts/`: the builder's drivers: replay of recorded instances through the module (`replay_module.py`), comparison, fuzz (`fuzz.py`, `robust.py`), headless window tests under the shim (`run_hl.sh`), drag sessions (`session.py`, `run_session.sh`), timing (`run_timing.sh`, `agg_timing.py`). They need the recorded instances (`.nsd`, not published), the window copy and the rig files; see `NOT_INCLUDED.md`. Folders come from `NS_WORK`, `NS1_ROOT`, `BFORARTISTS_EXE`, `BFORARTISTS_PYTHON`, `PUPPET_WIN`, `PUPPET_SHIM`.
- `review/scripts/`: the reviewer's own reader and replay (`replay_rvs.py`), boundary proofs (`boundary_poc.py`), aimed fuzz (`fuzz_rvs.py`), memory (`mem_rvs.py`), session recorder (`rvs_session.py`), continuity analysis (`analyze_traj.py`), shim probes, batch runners.
- `out/`: the builder's result tables (replay, timing, robustness) and per-session summaries. `review/out/`: the review's result tables.

## 4. Limits and what comes next

Limits: one Windows machine, shared with other jobs (CPU load before a run 0 to 58 % in the builder's runs, `out/c_sessions/*/run.txt`; the review's load runs added 14 busy processes on 16 cores on purpose), one compiler (MSVC 2022), one Eigen snapshot; the module is not signed and lives outside the install; only the inner solve is native.

Next steps (from the review, and the window v6.3 review):

1. Tidy the Python Live path: read the rig once per Live frame, cache the rig change check, cut repeated evaluations. This is where the hold frames lose their time.
2. Port the staged solve and the drag session logic into the same module, with an iteration budget instead of the wall-clock deadline.
3. An in-tree module under `source/blender/animrig`, with no DNA change (no file format change), tests on a curated set of recorded instances and a binding for the prototype window.
4. A prioritised (level-based) IK design for limits that give way gradually. The Python weighted-sum solver could not deliver that (window v6.3 review); a native solver is the place to build it.
