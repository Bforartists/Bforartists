# Review of step 1: native puppet solver (puppet_native.pyd + native_shim.py)

Independent review, 2026-12-10. I rebuilt the module from source and used only my own build. Every number below was measured again. Scripts, raw outputs and patches are in this folder (`review\`). I did not change the builder's files. All Bforartists runs were headless (`-b --factory-startup -t 1`), on copies, with private `BLENDER_USER_RESOURCES` and `TEMP` under `review\work\tmp`.

## In short

The port is exact and fast. The C++ gives the same poses as Python on all 13 809 recorded calls. In the window it makes a drag step about 3x faster on light rigs. It also behaves better than Python for an animator: no drift while the mouse is still, and far smaller jumps at release.

But the robustness claim does not hold. I found four ways to crash the module or read freed memory at the Python boundary, plus one crash inside the solver. None of them can happen through the window's own calls. All are fixed in `review\patch\`, and the fixed build gives bit-identical results on all 13 809 calls.

**Verdict: yes, `PUPPET_NATIVE=1` can be offered as an optional launcher switch, with the patched build and the patched shim.** The shim still needs one small fix: it lets the clock limit the native solve, which brings back load dependence. The launcher needs one extra `--python` line. Both are ready. Shadow mode is not what the animator should run (see the end).

## Verdict

* **Switch it on for the hands-on: yes,** as `-Native 1` on the launcher, with `review\build\patched\puppet_native.pyd` and `review\patch\shim\native_shim.py` (or the builder's files after he applies the patches).
* **Must fix first (all done here, proven by rebuild and tests):** findings 1 to 4 (memory safety, C++) and finding 6 (shim budget). The C++ fixes change no result: the SHA-1 over all 13 809 replayed results is the same before and after.
* **Should fix:** finding 5 (small undefined behaviour in the loader), 7 (silent fallback), 8 (the checked build shows a modal dialog on an assert), 9 (launcher switch), 10 (the shim overhead is under-reported).
* **What the animator will feel:** drag steps 3x faster on the plain biped, the tentacle and the stepping biped; 1.6x on Rigify. First-visit Live hold frames only 1.1-1.7x faster (Rigify 1.08x, plain 1.30x, steps 1.37x, tentacle 1.68x): Python around the solve dominates. Fast mouse jumps are followed at once instead of easing in. Releases no longer pop.

## Confirmed numbers (mine next to the builder's)

| check | builder | mine |
|---|---|---|
| recorded replay, calls | 13 809 | 13 809 of 13 809 solved, 0 errors |
| worst difference, recorded | 1.8e-7 mm | 1.7e-7 mm, 1.4e-7 deg; 0 calls over 0.01 mm |
| same call twice / fresh object vs reused object | - | bit-identical (13 809 / 2 767 checked) |
| deadline-cut calls replayed with Python's iteration count | - | 128, all equal, cut flag equal |
| assert-enabled build, all recorded calls | - | no assert |
| live shadow, calls per scene | 8.3k-16k | 8.3k-16.1k (my rounds=2 sessions with operator drags and Live holds) |
| live shadow, calls over 0.01 mm | 2-11 per scene, up to 26 mm | plain 9, Rigify 2, tentacle 0, steps 9; max 25.9 mm |
| clock-cut calls (Python cut, native finishes) | 4-5 %, median 1.2 mm, p95 25-35 mm, max 568-762 mm | 0.6-4.5 %; median 0.2-5.4 mm, p95 22-157 mm, max 213-588 mm |
| native calls cut by the shim's clock budget | never in 35 000 | 0 of 117 216 without load; **1-4 per session under load** (finding 6) |
| shim overhead per call | 10-13 µs by the shim's own counters | 19-39 µs (the shim's timer leaves out the settings check, finding 10) |
| fuzz, assert-enabled build | 500 000, no crash | original build: **20 of 20 chunks crash** (access violation, assert, divide by zero). Patched: 200 000 trials, 0 crashes |
| memory | steady over 10 000 solves | see "Memory" |

### C. Timing inside Bforartists (headless, the builder's gestures, 3 interleaved repeats, order flipped per repeat, my build, nothing else of mine running)

| rig | gesture | mode 0 median ms (min / mid / max of 3) | mode 1 median ms (min / mid / max) | speed-up | p95 ms 0 / 1 | builder 0 -> 1 | patched build + shim, mode 1 (1 run) | failed gestures |
|---|---|---|---|---|---|---|---|---|
| plain | drag step | 7.42 / 7.58 / 7.93 | 2.23 / 2.27 / 2.33 | 3.34x | 13.8 / 2.7 | 7.6 -> 2.3 (3.30x) | 2.29 | 0 |
| plain | first-visit hold frame | 19.61 / 19.67 / 19.90 | 14.49 / 15.12 / 15.45 | 1.30x | 22.3 / 17.1 | 19.2 -> 15.2 (1.26x) | 15.17 | 0 |
| rigify | drag step | 15.56 / 15.97 / 16.43 | 9.73 / 9.92 / 10.21 | 1.61x | 25.0 / 14.0 | 15.3 -> 9.6 (1.59x) | 9.92 | 0 |
| rigify | first-visit hold frame | 36.71 / 37.80 / 42.20 | 33.67 / 35.11 / 36.39 | 1.08x | 70.8 / 61.4 | 37.2 -> 31.4 (1.18x) | 35.85 | 0 |
| tentacle | drag step | 4.17 / 4.20 / 4.25 | 1.30 / 1.31 / 1.33 | 3.21x | 7.1 / 1.5 | 4.1 -> 1.3 (3.15x) | 1.34 | 0 |
| tentacle | first-visit hold frame | 14.15 / 14.55 / 14.71 | 8.53 / 8.67 / 8.89 | 1.68x | 16.2 / 9.5 | 14.5 -> 8.7 (1.67x) | 8.95 | 0 |
| steps | drag step | 7.76 / 7.89 / 8.04 | 2.30 / 2.31 / 2.35 | 3.41x | 14.3 / 3.0 | 7.6 -> 2.3 (3.30x) | 2.34 | 0 |
| steps | first-visit hold frame | 21.87 / 22.48 / 22.91 | 16.20 / 16.45 / 16.71 | 1.37x | 39.0 / 18.9 | 21.9 -> 16.0 (1.37x) | 16.35 | 0 |

Confirmed within a few percent, except the Rigify hold frame: 1.08x here against 1.18x (its spread over repeats is large, 36.7-42.2 ms). The patched build and shim cost nothing (last column, one run). Shim overhead per call: 19-39 µs against C calls of 180-260 µs (finding 10).


## Faults, most severe first

### 1. Crash: a list or dict handed in can be changed while it is read (must fix)
`src\puppet_native.cpp:108-119` (`flatten`), `:412-434` (pins), `:436-446` (drag), `:449-457` (`pin_rot_w`), `:477-482` (`frame_carry`), `:491-529` (`soft_pins`, `soft_rot`).
The loader reads lists with `PySequence_Fast`, which returns the list itself, then keeps its length and borrowed items. Reading an item can run Python code (`__float__`, `__index__`). That code can empty the list, so the next read touches freed memory. Dicts are read with `PyDict_Next`, whose borrowed key and value die when a key's `__index__` deletes the entry. Proven: 4 different access violations (`review\scripts\boundary_poc.py`, `out\a_boundary_default.json`).
The window never does this (it passes tuples, numpy arrays and plain ints; no Python code runs while the loader reads). It is still undefined behaviour at the boundary.
Fix: every sequence is read from a tuple snapshot (`PySequence_Tuple`) and every dict from `PyDict_Items`. Both own their items.

### 2. Use after free: `__init__` on an object that is solving (must fix)
`src\puppet_native.cpp:539-555` (`solver_init` deletes `self->impl` without looking at the busy flag), `:587-593` (`stats()` reads the workspace sizes while a solve may resize them).
A second thread calling `__init__` while the first solves with the GIL released, or Python code run during the argument parsing, frees the solver under the running call. Proven: access violation (thread case) and garbage `vector too long` (re-entrant case).
Fix: `__init__` claims the busy flag and refuses while a solve runs; `stats()` reports the workspace only when idle; every entry point now also catches `...`.

### 3. Read past the end: a skeleton with no rotating joint (must fix)
`src\puppet_solver.hpp:701` `d.cwiseAbs().tail(nd_ - 3).maxCoeff()` on an empty block. Release build: reads one double past the end of `d`. Checked build: `EIGEN ASSERT FAILED ... "you are using an empty matrix"` (Redux.h:445). Python raises `ValueError` on the same input.
Fix: the loader refuses such a skeleton (as Python fails too), and the line guards `nd_ > 3`.

### 4. Crash: integer divide by zero when a call has no task row (must fix)
`src\puppet_solver.hpp:656` `selfadjointView<Lower>().rankUpdate(Jf.transpose())` with 0 rows. For 48 or more degrees of freedom Eigen's blocking heuristic divides by the depth 0: `0xC0000094`. Found by my fuzz. It is in the builder's default build too (checked: `step1\build\default`); his LU build survives. A call has no row when there is no drag, no pin, no hold and no spring: the window always has a drag, so it cannot happen there.
Fix: with no row, `A = 0, b = 0` (what Python computes).

### 5. Small undefined behaviour in the loader (should fix)
`src\puppet_native.cpp:315-319`: `(int)` of a double for `NPASS` (checked after the cast), `SHARED_DRAG` and `SW_SKIP_PINNED` (never checked). An out-of-range double cast to int is undefined. `:89-106, :141-149`: an element is read with the size of its format letter, not the buffer's `itemsize`; `'l'` is read as 4 bytes (wrong on Linux and macOS); the element count is multiplied without an overflow check.
Fix: range checks before the cast; reads by `itemsize`, refused when it does not fit the letter; overflow-safe count.

### 6. The shim's clock budget brings back load dependence (must fix before hands-on)
`shim\native_shim.py:176-180`. The native code never reads the clock, but the shim turns the Python deadline into an iteration budget: remaining time / measured time per iteration. The staged solver caps every inner solve at 40 iterations. Without load the smallest budget I saw was 31 (2 calls of 117 216 below the cap; none cut). With my own CPU load (14 busy processes on 16 cores) the budget fell below the cap in 2-61 calls per session and cut 1-4 calls (budget 1).
A cut call returns a half-solved pose, and the result then depends on machine load again.
Fix (patched shim): `PUPPET_NATIVE_BUDGET=none` is the default. The native solve always runs to its own cap (at most about 2-5 ms per call, measured max 5.2 ms). `clock` keeps the builder's rule.

### 7. Fallbacks are silent until exit (should fix)
`shim\native_shim.py:183-185`. If the window passes a keyword the module does not know (a future window change), every call falls back to Python. Nobody sees it until the exit summary, and that summary is written only when `PUPPET_NATIVE_LOG` is set.
Fix: one console line the first time each reason occurs.

### 8. The checked build cannot report an assert without a dialog (should fix)
`scripts\build_module.bat:16, 22`. Without `/MD` the module links the static CRT. A failed assert in the checked build opens the "Microsoft Visual C++ Runtime Library" dialog of the module's own CRT and waits for a click. The fuzz's guard (`ucrtbase._set_abort_behavior`) does not reach that CRT. My first fuzz run hit this. A dialog from my own child process stood for about 9 minutes until I stopped my own process. "MSVC run-time checks ON" is also not true: there is no `/RTC`, and it cannot be combined with `/O2`.
Fix: my checked builds force-include `review\scripts\rvs_assert.h`, so an assert prints one line and exits with code 3.
The builder's fuzz also used only the recorded skeletons and never ran Python code during parsing. That is why it missed findings 1-4.

### 9. The launcher cannot switch it on (needed for the hands-on)
`v6_2_window\launch_user_window.ps1` has no hook. The shim must be imported before the window registers.
Fix: `review\patch\launcher\launch_user_window.ps1` (full copy + `.diff`) with `-Native 0|1|shadow`, and `review\patch\launcher\native_boot.py` (a `--python` script placed before `launch_user.py`). `-Native 0` is exactly the old start.

### 10. The shim overhead is under-reported (should fix)
`shim\native_shim.py:141, 162`: the "shim wall" timer starts after `_nat_get()`, so the settings signature built on every call (`_sig`, 5 µs) and the geometry check (7 µs together) are not counted.
Measured on real calls on a quiet machine: proxy call minus bare C call = 19 µs (plain), 19-39 µs (Rigify), on C calls of 180-260 µs. Small next to the 3-7 ms saved per step.

## B. The pose differences that matter to an animator

### (1) "Rounding ties"
I captured every shadow call over 0.01 mm that the clock did not cut, with its inputs. I scored both poses again with Python's own cost function (a 0-iteration Python solve started at each pose). All of them follow one pattern:

* Python: 1 iteration, 0 rejected, keeps the start pose (moved 0.00 mm), cost = start cost.
* Native: 4-9 iterations (2-7 rejected), then a real descent.
* **The native pose always has the lower cost by Python's own cost: 0.2 % to 57 % lower** (0.0548 to 0.0234 in the worst case). The first step really is a rounding tie (Python accepts it and `STOP_KEEP` keeps the start pose). But what follows is not a tie: native keeps going downhill, Python stops in a stall.
* All are skin drags (grab point) on loose sub-solves of the staged solver. 5 distinct events on the plain rig (3.7, 8.0, 19.0, 20.5, 25.9 mm), 1 on Rigify (3.0 mm). They repeat identically in every round.
* Joints that move: the hand tips and the head tip (both hands about 18-20 mm together: the torso turns a little more).

**Do ties make pops in a drag?** No. I compared every drag of mode 0 and mode 1 with the same mouse path. In no drag does mode 1 jump 20 mm more than mode 0 on a frame where the mouse moved less than 50 mm. All drags where mode 1 jumps more had mouse steps of 140-690 mm (flicks).

### Step-to-step continuity (long sessions, 4 scenes, 2 repeats per mode, 408-528 drags each)
Measured on every frame the window shows: largest joint move minus the mouse step; settle and polish ticks (mouse still); the jump from the last shown pose to the released pose.

| scene | flip-guard pops 0 / 1 | moves > 25 mm beyond the mouse 0 / 1 | drift while the mouse is still, max mm 0 / 1 | release jump of window drags, p95 / max mm, 0 | same, 1 | drags where mode 1 jumps 20 mm more (all on mouse steps > 50 mm) / mode 0 more | releases where mode 0 jumps 5 mm more / mode 1 more |
|---|---|---|---|---|---|---|---|
| plain | 12 / 12 | 164 / 173 | 182 / 27 | 132 / 837 | 14 / 220 | 16-18 / 8-10 | 23-26 / 0 |
| Rigify | 11 / 11 | 310 / 315 | 363 / 363 | 112 / 850 | 29 / 850 | 7-9 / 4 | 15-16 / 1 |
| tentacle | 4 / 4 | 11 / 10 | 535 / 544 | 7 / 43 | 7 / 43 | 0-1 / 0-1 | 0-1 / 1 |
| steps | 12 / 12 | 166 / 173 | 182 / 27 | 132 / 837 | 14 / 220 | 15-16 / 8 | 20-21 / 0 |

**Answer: native is smoother where it matters and adds no pops of its own.**
* With a still mouse, Python keeps catching up (up to 182 mm per tick on the plain rig). Native is already there (27 mm max).
* At release, Python often jumps (p95 132 mm, max 837 mm on the plain rig: the pending pose is solved tight after the button is up). Native: p95 14 mm.
* The price: on a fast mouse jump native shows the whole move in that frame (plain drag 130: hand tip 1149 mm on a 247 mm mouse step), where Python shows 381 mm and then pops 837 mm at release. Same end pose, earlier. The flip guard (`> max(60 mm, 12 x mouse step)`) catches the same 12 / 11 / 4 / 12 frames in both modes.
* The big still-mouse moves on Rigify and the tentacle (363, 535-544 mm) are the same in both modes (window behaviour, not the solver).
* Press: the first shown pose is identical in 95 % of drags; 2-6 drags per scene differ by more than 5 mm, all flicks.

### (2) Clock-cut calls, pending, settle, release
The window logic is unchanged and still works. Mode 1 is simply rarely pending: the native solve finishes inside the step's time budget. What changes, checked in my runs:
* **Release:** the tight solve takes 1.3-3.5 ms instead of 33-123 ms. `stopped_early` no longer happens. The released pose is closer to the shown pose (table above).
* **Flick:** a 1.2 m one-event flick is followed in the same frame (1171 mm hand move, 33 mm left) instead of over 6 ticks (148 mm, then catch-up). It is not a pop by the window's own rule: the mouse moved that far.
* **Fade (pin switched off mid-drag):** time based (700 ms) in both modes. Native takes about 290 back-to-back settle calls to cover 700 ms instead of about 110. The window's 30 ms timer is not affected.
* **Released pose mode 0 vs mode 1:** p95 1.6-4.5 mm, max 18-44 mm. The drags over 10 mm are (a) the pin-fade gesture, which differs from itself run to run in both modes; (b) drags where Python itself is not repeatable (clock cuts, 11-22 mm between two Python runs); (c) a few flicks with 147-666 mm mouse steps, where Python's cut sub-steps "count as passed" and land 10-22 mm elsewhere.
* **The headless tests' flipped flags:** on the newest window (v6.2), the same 18-20 flags flip in both rigs and in both repeats, and only in three tests:
  * `3b_cancel_while_pending` (9 flags, `pending_at_cancel`, `pending_after_first_step`, `all_were_pending`: True to False). The test wants to cancel while a 600 mm drag is still pending; native finishes the first step, so nothing is pending. Cancel itself works (the pose comes back). **Harmless; the test loses its case.**
  * `16_release_stopped_early` (9-10 flags: `stopped_early`, `pending_before_release`, `forced_flag_true`, `default_flags`). The release solve now takes 1-8 ms, so even the forced 1 ms cap is barely passed, and the 250 ms cap never. The released pose is much better: largest joint move at release 1023 mm to 15 mm (plain 1200 mm case), miss before release 1052 mm to 33 mm. **A behaviour change the animator will notice as "no pop at release".** With the patched shim (no clock budget) the release can pass a cap by one native staged solve (measured at most about 7 ms).
  * `10_detail ... flick/pending_at_end` (Rigify, and in shadow): also flips between two Python runs. **Timing noise.**
  * Mode 0 against itself flips 0 (plain) and 3 (Rigify) of these flags; mode 1 against itself flips none.
  * `17 ... pending_after_fade` (the builder saw it on plain; not in my v6.2 runs): a test artifact. The fade is timed (700 ms) but the test stops after 300 back-to-back `settle()` calls: native needs 284-300 such calls to cover 700 ms, Python 108-123. In the window a 30 ms timer drives the fade, not a call count.
  * Non-flag numbers: Python's own run-to-run noise changes 98-152 pose numbers; native-to-native 15-22. No non-timing boolean or string differs between modes (as the builder said).

### (3) Determinism
* The module itself is deterministic: same call, same bits (13 809 calls twice; fresh vs reused objects; 4 threads on 4 objects = serial). It never reads the clock.
* Through the builder's shim it is not, under load (finding 6). With the patched shim the native path has no clock.
* A whole session is still not bit-identical, because the window's Python session reads the clock: the pin fade (700 ms) and the step time budget. Mode 1 twice: 476/484, 400/408, 497/505, 520/528 drags bit-identical (plain, Rigify, tentacle, steps). Mode 0 twice: 423/484, 370/408, 491/505, 479/528. Every non-identical mode 1 drag is the pin-fade gesture, and the first difference is the frame the pin is switched off. Mode 1 under heavy load vs without load: 475/484 identical (plain) with the builder's shim (1 extra drag differs at a polish tick), and 475/484 with the patched shim (0 native calls cut; the one extra drag is a flick whose number of sub-steps per mouse event follows the window's own step time budget); mode 0: 384/484.

## D. The shim

* **Coverage.** In mode 1 every solve went through the native path, in all scenes: I counted calls to the Python `PuppetSolver.solve` and to the old `solve_gen` solver that bypass the proxy, and the count is 0. That covers operator drags (plain, Ctrl, Alt, skin), Live contact holds (they build `PW.Drag` directly), the staged guard and rescue solves, and the "press_e+" bare solver. Map checks use `R.make_solver()` = the old `solve_gen` solver, which is not ported and stays Python (by design; it is not the puppet solver). The flip guard does not solve (it blends poses).
* **State sync.** Every attribute that `PuppetSolver.solve` reads is in the shim's signature, including those the staged solver sets after `make_inner` (`hold_when_pinned`, `twist_k`, `_tw_joints`, swivel fields), and all module globals it reads. The only skeleton arrays the window changes in place are `S.off` and `S.rest_len` (`Rig.refresh_lengths`), which the shim checks every call. A new rig, a second armature or a sidebar solver switch builds new solver objects, which the class patch converts. There is no `importlib.reload` in the window, so a re-register keeps the patch. Not tested live: file reload and undo in a real window.
* **Off and failure.** `PUPPET_NATIVE` unset: nothing is patched, classes are the originals (`out\probe\unset.json`). Missing module folder: one line (`puppet_native not available: ...`), mode 0. Bad value: one line, mode 0. Shown on the newest window code.
* **Newest window (v6.2)** (copy of `<window v6.2>\code`; its `maps\T12__tilt30.json` is missing there, I took the builder's copy):
  * `tests_headless.py`, plain and Rigify, modes 0 (twice), shadow, 1 (twice), and 1 with the patched build and shim: all pass, the flags as described in B(2). Shadow: 0 fallbacks. Mode 1: 12 fallbacks per run, all `tol=None` (test 13, the old solver path), as the builder said.
  * Drag sessions (the builder's gestures, operator drags and Live holds, 232-284 drags each), modes 0, shadow, 1, and 1 patched: 0 failed gestures, 0 bypass, 0 budget cuts. Shadow: 5 / 1 / 5 calls over 0.01 mm (plain / Rigify / steps), max 25.9 mm: the same tie pattern. Continuity as on v6.1: same flip-guard pops (5 / 7 / 5 both modes), still-mouse drift max 182 to 21 mm (plain), release p95 25 to 5 mm (plain), 46 to 5 mm (steps); mode 1 never jumps 20 mm more on a mouse step under 50 mm. Patched vs builder's shim: 263/268, 227/232, 279/284 drags bit-identical (the rest: the pin-fade gesture). Tentacle (270 drags): shadow 4 927 calls, 0 over 0.01 mm; mode 1 and patched: 0 fallbacks, 0 bypass, 0 cuts; release max 10.4 to 3.3 mm.
  * The launcher path: `--python native_boot.py --python tests_headless.py` with the patched build and shim: `native_shim: mode 1 (native rvs_patched 1.0-step1, budget none)`, 13 188 calls native, 12 fallbacks (`tol=None`), tests pass. With `PUPPET_NATIVE` unset: no line, nothing patched.

## Memory
Private bytes of the process over 20 000 solves, 10 000 failing calls (bad index, `prior_to`) and 2 100 objects made and dropped (N = 60), in three rounds: original build 19.8-20.5 MB, patched 20.4-20.9 MB, no growth (`out\a_mem_*.json`). Refcounts of every input object are unchanged after 12 000 failing calls (`error_paths_no_leak`).

## Patches (`review\patch\`, lines marked `RVS1 (finding N)`)

| file | diff | what |
|---|---|---|
| `src\puppet_native.cpp` | `puppet_native.cpp.diff` | findings 1, 2, 3 (loader refusal), 5 |
| `src\puppet_solver.hpp` | `puppet_solver.hpp.diff` | findings 3, 4 |
| `shim\native_shim.py` | `native_shim.py.diff` | findings 6, 7 |
| `launcher\launch_user_window.ps1` | `launch_user_window.ps1.diff` | finding 9 (to replace `v6_2_window\launch_user_window.ps1`) |
| `launcher\native_boot.py` | `native_boot.py.diff` | finding 9 (new file) |
| `scripts\rvs_assert.h` + `scripts\build_rvs.bat` | - | finding 8 (checked builds without a dialog) |

Proof: rebuilt (`review\build\patched`, `patched_checked`; MSVC 2022, same flags, no warning). All 13 809 recorded calls give bit-identical results (same SHA-1 `4cde57a5...` as the unpatched build). Every proof case passes (`out\a_boundary_patched*.json`). 200 000 fuzz trials on the assert-enabled patched build: 0 crashes (`out\a_fuzz_patched_checked.json`). The original assert-enabled build crashes in 20 of 20 chunks of the same fuzz (`out\a_fuzz_orig_checked.json`). Window sessions and the headless tests with the patched build and shim: see D and C.

## How to switch it on

After copying the patched launcher over the window's own `launch_user_window.ps1` (keep the original):

```
.\launch_user_window.ps1 -Rig plain -Native 1
.\launch_user_window.ps1 -Rig rigify -Native 1
.\launch_user_window.ps1 -Launch <launch.json> -Native 1
```

Publishing edit: the launcher in this record has no local default paths. `-NativeDir` (folder of `puppet_native.pyd`), `-NativeShim` (folder of `native_shim.py`) and `-NativeBoot` (`native_boot.py`) must be given with `-Native 1` or `-Native shadow`; the reviewed build is the one made from `src\` of this folder, the reviewed shim is `shim\native_shim.py`, and `launcher\native_boot.py` is the boot script. The rig files come from the environment variables `PUPPET_PLAIN_BLEND` and `PUPPET_RIGIFY_BLEND`, the executable from `PUPPET_BFA_EXE`.

The environment the launcher sets for the window (and restores in the caller's console afterwards):

```
PUPPET_NATIVE=1                       (0 = off, shadow = Python answers, C++ beside it, differences logged)
PUPPET_NATIVE_DIR=<folder of puppet_native.pyd>
PUPPET_SHIM=<folder of native_shim.py>
PUPPET_NATIVE_CODE=<v6_2_window>\code
PUPPET_NATIVE_LOG=<v6_2_window>\logs\native_<rig>_<time>.log   (mode 1: the summary .json at exit; shadow: every call)
PUPPET_NATIVE_BUDGET=none
```

and the command line gains `--python <native_boot.py>` before `--python <window>\code\launch_user.py`. Nothing is copied into the Bforartists install.

## Warnings for the hands-on

1. A fast flick is followed in the same frame. The body can swing a long way in one frame when the mouse jumps; there is no eased catch-up as in Python. The release no longer jumps afterwards.
2. In some skin (grab point) drags of the chest the pose ends up to about 26 mm different at a hand or head tip. This is a lower-cost pose, not a pop.
3. "Release stopped early" practically never appears now.
4. Rigify gains only about 1.6x per drag step; Live hold frames only 1.1x (Rigify) to 1.7x (tentacle). The rest is Python around the solver.
5. A pin switched off mid-drag still fades over 700 ms, as before.
6. If the console prints `native_shim: Python answers a solve ...`, note what you were doing: that path is not native.
7. Windows only; the build is not signed; it lives in the review folder.

## Shadow first?
No, not for the animator. In shadow mode Python answers, so the animator feels today's speed (a bit slower: both solvers run) and sees nothing new. Shadow is a tool for us. I ran it for 60 000 calls on the four scenes and the newest window; it found only the tie pattern above. Use shadow for 5 minutes first only on a rig we have never run (not plain, Rigify, tentacle or the stepping biped), and read its log before switching to `-Native 1`.

## Not tested
* A real window (I never opened one): tablet input, the 30 ms timer, the overlay, undo, file reload and add-on re-register in a live session (reasoned only, see D).
* Rigs other than the plain biped, Rigify light, the tentacle and the stepping biped (the variety rigs: ARP, quadruped, Rig Creator).
* The v6.2 explicit-edit features in a drag session beyond what the builder's gestures touch.
* Linux and macOS builds (finding 5 matters there).
* Sessions longer than about 3 minutes, and memory over hours.

## Files
* `scripts\build_rvs.bat` (my builds: `build\default`, `checked`, `patched`, `patched_checked`), `rvs_assert.h`.
* `scripts\replay_rvs.py` (own reader, own arguments, own comparison) -> `out\a_replay_*.json`.
* `scripts\boundary_poc.py` (proof cases), `fuzz_rvs.py` (aimed fuzz), `mem_rvs.py` -> `out\a_boundary_*.json`, `a_fuzz_*.json`, `a_mem_*.json`.
* `scripts\rvs_session.py` (records every shown pose, the shadow differences with both costs re-scored, the shim budgets, bypass counts) + `rvs_run.sh`, `batch_a.sh`, `batch_bc.sh`; `analyze_traj.py` -> `out\b_continuity_*.json`; raw runs in `out\runs\<tag>\`.
* `scripts\probe_shim.py`, `probe_overhead.py` -> `out\probe\`.
* `scripts\agg_timing_rvs.py` -> `out\c_timing.*`; `cmp_hl_rvs.py` -> `out\d_hl_*.json`.
* `win62\` = copy of `<window v6.2>\code` (read only at the source) + the builder's test helpers, rigs and scenes, + `maps\T12__tilt30.json` from the builder's copy.
* `scripts\batch_d.sh` (launcher path, memory, quiet overhead probe, patched shim under load), `batch_e.sh` (tentacle on v6.2) -> `out\runs\D_*`, `C_s_tentacle_*`, `out\b_load_patched.json`, `out\b_continuity_C*.json`, `out\d_hl_plain.json`, `out\d_hl_rigify.json`.
