# Review: native puppet solver spike

Independent review, 2026-12-10. Everything below was rerun by the reviewer. Scripts and raw outputs are in this folder (`review\`). The builder's files were not changed. All Bforartists runs were headless (`-b --factory-startup -t 1`), on copies of the rigs, with private `BLENDER_USER_RESOURCES` and `TEMP` under `review\work\tmp`.

## Verdict

* **The port is real and exact.** The C++ inner solve computes the same poses as Python on every call I tried: 8 846 recorded calls, 4 963 fresh calls of my own (incl. 1 049 skin / grab-point drags), and 2 798 perturbed calls. Worst difference 1.8e-7 mm and 1.4e-7 degrees. No call is over 0.01 mm or 0.01 degrees.
* **The speed-up of the inner solve is real.** Two runs of mine are within a few percent of the builder's numbers: 13-24x on the bipeds, 37-58x on the tentacle. A quick tuned variant (Cholesky + symmetric product) is another 1.1-1.35x faster, so the factor is conservative.
* **The split and the projection hold up.** I measured them a second way: the solver was replaced in the running window by a lookup of its own results, plus a busy wait that stands in for the C++ time. The measured frame times match the builder's projection within about 10 %.
* **What the evidence supports:** a native solve path makes **drag steps** about 3x faster on light rigs (plain 7.7 to 2.5 ms, tentacle 4.0 to 1.5 ms) and about 1.7x on Rigify (14-17 to 8-9 ms). It does **not** make **Live contact-hold frames** much faster (plain 20 to 15 ms, Rigify 40-44 to 37-39 ms). Those frames spend their time in Python glue code: about 20 rig reads, 2 rig digests and 7-9 Blender evaluations per frame. The solver is a minor part of that.
* **Recommendation: yes, start the native solver branch,** scoped to the solve path (inner solve + grab point + staged + session). In parallel, fix how the Live frame is built, in Python. Do not expect the native solver to fix Rigify Live holds.

## A. Is the verification real?

| check | result |
|---|---|
| Rebuilt the C++ with `/O2` (MSVC 2022, same flags as `build_cpp.bat`) and reran it on all 11 recordings | builds clean; 8 846 of 8 846 calls solved |
| My own driver (`cpp\dump.cpp`) **erases every recorded output array** (`o.*`, `py_solve_s`) before the loaders see the record. It writes the raw C++ results; my own script compares them (`scripts\compare.py`, own `.nsd` reader) | same numbers as the builder: max 4.9e-9 mm, 6.8e-10 deg; 0 calls over 0.01 mm / 0.01 deg (`out\compare_recorded.txt`) |
| Is the comparison joint-complete? | yes: world position of **every joint**, world rotation of every joint, rotation vectors, the root. The builder's replay also does this (max per coordinate; mine is per-joint Euclidean) |
| Could the C++ start from or read the solved pose? | no. The loader reads only inputs. The single output it reads is `o.iters` of a deadline-cut call, used as `max_iter` (the C++ has no clock). The Python replay does the same. With all outputs stripped the results are identical |
| Are the recordings true inputs/outputs? | yes. I replayed 1 278 calls (every 7th, all files) in Python from the arrays only: **1 278 of 1 278 bit-identical** to the result recorded inside Bforartists (`out\py_bitcheck.txt`) |
| Do both sides react to a change of input? | yes. 1 624 calls with the drag target moved 1 mm, 1 174 with one pin target moved 1 mm (28 of them without a pin: one start rotation +0.002 rad). The response is 0.1-17 mm; C++ and Python responses agree within 2.5e-9 mm (`out\perturb*.txt`). Note: in hold calls a 1 mm drag-target change moves nothing (the drag there is a dummy); a pin change does move them |
| Do the results move at all? (a copy of the input would also "agree") | yes: median body movement per drag call 60-150 mm, up to 840 mm |
| The 826 iteration-count mismatches | confirmed and explained. Every one is (Python 1 iteration, 0 rejected) against (C++ 4 iterations, 4 rejected). In all of them the result is the start pose (moved 0.0 mm from press). Python accepts a first step that gains nothing and leaves by `STOP_KEEP`. C++ rejects it by a rounding difference, raises the damping 4 times, then leaves by `rejected > 3`. Both return the start pose; the poses agree to 1.9e-13 mm. Cost then 1.4-2.3, so it is a rounding tie, not a tiny cost. Fresh data adds 2 calls the other way round and 1 call (3 vs 5 iterations) that moved 685 mm and still agrees to 5.7e-13 mm. Side effect: C++ wastes 3 iterations on these calls (about 300 µs instead of 70 µs), so the speed-up is understated there |

Float: confirmed inaccurate (up to 5.9 mm on Rigify drags here, the builder found 11.7 mm on the extra battery). Correction: float **is** about 20-25 % faster (plain 145 µs vs 193 µs); the builder's own table shows that too. The conclusion "use double" stands.

## B. Coverage

**What the 8 846 calls cover.** Joint drags only (no skin / grab-point drag). Both feet pinned on the bipeds, no pins on the tentacle drags. No settle, polish or release in the drag battery: the drags are cancelled. So the tight final solves (`tol 1e-4`) only appear in the hold recordings. Never: rotation pins on plain, frozen hinge joints, the twist ease of the spine (`tw_joints`), `bend_k`, along-bone pins, flicks (several sub-steps), several contacts at once, hand contacts.

**Skin drag (grab point).** This is the window's main gesture in v6.1 (`puppet_window.Drag`, mode "auto" goes through `DragSession.press(grab=...)`). In the inner solve it is small and local: the dragged point is `P[dj] + W[dj] Q[dj] grab`, the last task's Jacobian rows include the dragged joint's own rotation, no orientation hold on the dragged joint, the share rule stays on. About 10 Python lines in `PuppetSolver.solve` plus `bend_k` in `PuppetStaged` (already ported). I added it to a copy of the port (`cpp\puppet_solver_grab.hpp`, about 25 lines, marked `REVIEW (grab point)`). **All 1 049 fresh grab calls agree, worst 1.8e-7 mm**, incl. 161 Rigify calls with `bend_k` and spine twist ease (never exercised before).

**Fresh instances (my recorder `scripts\rv_record.py`, same packer, through the window's own `Drag` path).** 18 scenarios per biped, 9 on the tentacle: four pins (both feet and hands) with hips down / forward, a hand pinned in location and rotation with a chest drag, LOCK joint on the elbow, LOCK stop on the chest, LOCK rotation on the knee, head drags with four pins, chest forward with hips pinned, hips sideways with the chest pinned, a pin switched on and off and a lock switched on mid-drag, flicks, a rotation-pinned foot, 6 grab-point drags (chest off axis twice, upper arm, thigh, head, hips), settle + release on half of them. Holds: a new scene with **three overlapping contacts (both feet and the left hand)**.

| set | calls | compared | max pos mm | max rot deg | over 0.01 | iteration differs (pose diff) |
|---|---|---|---|---|---|---|
| plain drags (incl. 435 grab) | 1 626 | 1 626 | 1.3e-7 | 1.4e-7 | 0 | 126 (5.7e-13 mm) |
| plain holds, 3 contacts | 512 | 512 | 7.4e-10 | 1.6e-10 | 0 | 0 |
| Rigify drags (incl. 455 grab) | 1 483 | 1 483 | 1.8e-7 | 1.4e-7 | 0 | 123 (6.9e-14 mm) |
| Rigify holds, 3 contacts | 654 | 654 | 2.0e-9 | 5.0e-10 | 0 | 0 |
| tentacle drags (incl. 159 grab) | 688 | 688 | 1.9e-10 | 3.1e-11 | 0 | 0 |

Newly exercised paths that agree: grab point, `bend_k`, twist ease, rotation pins on plain (121 calls), frozen hinges (402 plain, 302 Rigify), soft (fading) pins, `no_share`, `chest_free`, tight solves, deadline-cut calls (115). Still never exercised: along-bone pins (the window always passes `along=None`, only map-authored pins could use it), limit modes other than `stops`, and the dormant options the loader refuses. I would not port the dormant ones at all.

## C. Timing

Two runs of mine (14:17 and 14:29; a shared workstation, other jobs running, CPU load 8-80 %). Python: the builder's harness (`replay_py.py`, times `sol.solve` only, 3 passes). C++: rebuilt `replay_rv.exe` and my `dump.exe`, 9 passes. Medians in µs per call.

| recording | Python r1 / r2 | builder Python | C++ r1 / r2 | builder C++ | x (medians) r1 / r2 | builder x | x (means) r1 / r2 | tuned variant µs / x (means) | AVX2 µs |
|---|---|---|---|---|---|---|---|---|---|
| plain drag | 3063 / 3089 | 3026-3103 | 193 / 192 | 194-196 | 15.9 / 16.1 | 15.5-15.9 | 15.4 / 15.9 | 144 / 20.9 | 151 |
| plain hold | 2151 / 2055 | 2051-2189 | 112 / 110 | 111-115 | 19.3 / 18.7 | 18.5-19.1 | 18.3 / 17.9 | 86 / 23.1 | 99 |
| Rigify drag | 3338 / 3343 | 3314-3447 | 175 / 175 | 175-177 | 19.0 / 19.1 | 19.0-19.5 | 19.8 / 20.2 | 135 / 26.9 | 138 |
| Rigify hold | 2298 / 2192 | 2087-2170 | 102 / 102 | 103-104 | 22.5 / 21.5 | 20.1-21.1 | 23.5 / 24.1 | 79 / 30.5 | 84 |
| tentacle drag | 1480 / 1431 | 1294-1411 | 26 / 26 | 24-25 | 57.8 / 55.5 | 53.5-57.6 | 44.0 / 42.5 | 23 / 48.2 | 24 |
| tentacle hold | 1745 / 1768 | 1710-1772 | 43 / 43 | 41-43 | 41.0 / 41.1 | 40.7-41.5 | 42.2 / 44.1 | 38 / 50.8 | 40 |
| fresh plain drag (grab) | 3077 / 3090 | - | 213 / 213 | - | 14.4 / 14.5 | - | 15.1 / 15.3 | - | - |
| fresh plain hold, 3 contacts | 3342 / 3449 | - | 253 / 252 | - | 13.2 / 13.7 | - | 13.7 / 14.3 | 187 / 19.2 | 198 |
| fresh Rigify drag (grab) | 3367 / 3399 | - | 177 / 176 | - | 19.0 / 19.3 | - | 20.4 / 20.7 | - | - |
| fresh Rigify hold, 3 contacts | 3104 / 3107 | - | 154 / 150 | - | 20.2 / 20.7 | - | 19.1 / 19.6 | 118 / 25.3 | 129 |
| fresh tentacle drag (grab) | 1678 / 1638 | - | 44 / 44 | - | 38.0 / 37.3 | - | 39.7 / 40.2 | - | - |

Confirmed: 12-24x on the bipeds, 37-58x on the tentacle; AVX2 7-21 % (builder 5-23 %). Nuances:
* The tentacle's "58x" median is carried by trivial calls. Half the tentacle drag calls (800 of 1 578) are the first stage with the whole trunk frozen: 1 iteration, Python 1.16 ms, C++ 24 µs. On calls that do real work the tentacle factor is 43x. For frame time use the ratio of means: tentacle 42-44x, plain 15-18x, Rigify 20-24x. The fresh 3-contact plain holds are lower: 13-14x.
* **Is it fair?** Yes. The same inputs, same iteration counts except the 826 rounding ties (which make C++ slower), single thread both, Python timed without the recorder, C++ timed without loading, solver construction excluded on both sides (the window caches the solver objects too), warm (median of 3 and 9 passes), no process start.
* **Is the C++ factor conservative?** Yes. The port allocates per iteration (vectors in `apply`, `cost`, `spring_tgt`, temporary Jacobians, a copy `Jf = Jw_.topRows(r)`), and it uses partial-pivot LU on a symmetric positive definite matrix. Swapping only the solve for `LDLT` and the product for a symmetric rank update (`cpp\puppet_solver_fast.hpp`) gives 12-26 % less time with the same accuracy (max 5.4e-9 mm, `out\compare_fast.json`). Removing the allocations would gain more. None of this changes a frame noticeably: the C++ call is already 0.02-0.25 ms.
* **Is the factor about Python?** Yes. Profile of the Python solve (`out\pyprof_plain_drag.txt`): 1 390 µs per iteration. Only about 22 % is the linear algebra, and that part is slow because **the numpy bundled with Bforartists has no optimised BLAS** (`blas: auto`, `lapack_lite`): `J^T J` at 120 x 66 takes 240 µs. The other 78 % is interpreter and small-array numpy overhead: 45 000 `exp_b`, 29 000 `log_b`, 45 000 `np.stack` calls for 1 743 solves. A numpy clean-up could give perhaps 1.5-2x. Numba could get close to C++, but it cannot ship inside Bforartists (LLVM, ties to Python 3.13 / numpy 2.3, about 100 MB, JIT pauses). I did not try numba.

## D. Split and projection

**My own instrumentation** (`scripts\rv_profile.py`): the same scenes and gestures as the builder, in one process, in modes. M0: no wrappers at all. M1: exclusive buckets with more categories (digest, snapshot, restore, Live clean split out). REC: real solves, every inner and staged result stored by a hash of its inputs. M2: the inner solve answered from the store (it costs about 0). M3: the store plus a busy wait of (that call's Python time / speed-up) + 0.02 ms per call, which **emulates a native inner solve called from Python, measured in the real window**. M4: the same for the whole `PuppetStaged.solve`. M5: staged from the store, no wait. M0b: plain again. Hold frames: the Live per-frame cache was cleared before each frame, so every frame is a first visit (see the note below). Every stored lookup hit; no misses.

Medians, ms (Rigify is noisy: M0 14.2, M0b 17.1).

| rig | gesture | today M0 / M0b | builder today | inner from store M2 | **emulated native inner M3** | builder projection | **emulated native staged M4** | builder | no solve at all M5 |
|---|---|---|---|---|---|---|---|---|---|
| tentacle | drag step | 3.97 / 4.03 | 4.25 | 1.42 | **1.46** | 1.4 | **0.99** | 1.1 | 0.89 |
| tentacle | hold frame | 14.5 / 15.1 | 14.6 | 9.08 | **9.54** | 9.3 | **8.01** | 8.5 | 7.80 |
| plain | drag step | 8.09 / 7.59 | 7.36 | 2.08 | **2.52** | 2.4 | **2.08** | 2.1 | 1.61 |
| plain | hold frame | 21.4 / 19.8 | 21.3 | 14.9 | **15.5** | 17.2 | **14.8** | 16.8 | 14.5 |
| Rigify | drag step | 14.2 / 17.1 | 14.6 | 8.65 | **7.78** | 9.4 | **9.29** | 9.1 | 8.91 |
| Rigify | hold frame | 40.4 / 43.8 | 43.4 | 34.4 | **39.0** | 41.5 | **39.5** | 40.9 | 38.9 |

(The builder's projections are means; his "today" column above is his median.)

**Do the buckets add up?** The builder's "other Python" is the remainder, so yes by construction. The wrappers cost little: M1 is within 5 % of M0. Hold frame, M1 means:

| ms per hold frame | inner | staged | read | digest | snapshot | write | restore | eval | rest | total |
|---|---|---|---|---|---|---|---|---|---|---|
| tentacle | 6.40 | 0.79 | 3.56 | 0.74 | 0.19 | 2.18 | 0.05 | 0.35 | 1.34 | 15.6 |
| plain | 5.02 | 0.43 | 7.57 | 1.53 | 0.38 | 3.16 | 0.11 | 0.38 | 1.78 | 20.4 |
| Rigify | 6.69 | 0.54 | 9.94 | **8.11** | 0.46 | 7.44 | 0.27 | 7.40 | 4.61 | 45.5 |

**Is "read" really reading?** Yes: Python RNA reads, not evaluation. A `view_layer.update()` on a clean graph costs 0.0 ms. `joint_world` costs 0.31-0.35 ms per call wherever it is called. Per hold frame there are 67 / 119 / 583 read calls (tentacle / plain / Rigify) and 2 calls of `Rig.digest`. **Correction:** on Rigify, `digest` (the rig change check, 4.2 ms per call, a read) is 8.1 ms per frame. The builder put it in "other Python". So reading the rig is about 40 % of a Rigify hold frame, not 22 %, and "other Python" proper is about 10 %, not 29 %. Plain: reading 46 %, other about 8 %.

**Live cache (not mentioned by the builder).** Live keeps every solved frame. A frame seen again with the same keys costs 0.8 / 1.6 / 3.5 ms (tentacle / plain / Rigify). So playback loops over unchanged keys are already fast today. The hold numbers here are first visits (after any key or contact edit), as the builder measured.

**The projection's estimates.** 50 µs per native call: defensible, even generous (a binding with about 20 small arrays costs 5-30 µs; I used 20 µs). Staged logic = 0: fine (0.3-0.8 ms of Python, about 0.03 ms native). 0.1 ms native read/write: fine **for in-tree C++ only**. A stand-alone extension cannot read pose bones safely. It also leaves the evaluations, which are the real cost on Rigify. The builder's lower bound for Rigify (8.8 ms hold, 3.9 ms drag) keeps today's 8.9 and 2.2 evaluations per frame and step. A native path needs fewer, so the true floor is lower (below).

**The Rigify floor.** The rig has 222 pose bones and 209 constraints. One evaluation costs 1.2 ms after a tag; a frame change costs 0.73 ms. A drag step does about 2.2 write-evaluate-read rounds today: the controls hang under constraint-driven bones, so a write lands in last round's frame. A Live hold frame does 8.9 evaluations (7.4 ms). The floor of any design that writes controls is about one frame change + 1-3 evaluations, which is 2-4.5 ms per hold frame and 1.4-3.5 ms per drag step.

**Can an evaluation-time solve avoid the round trip?** For display, yes. Live holds are display-only by design (they never key), so a solve that runs inside the pose evaluation (after the rig's constraints, like Blender's IK tree) could pose the deform chain in one evaluation, with no control write and no second pass: about 1.2-2 ms on Rigify. The costs: the controls would not show the pose (keying, IK/FK snapping and other tools see a different pose), drags that get keyed still need a control write at release, and it must be a runtime hook with no saved constraint. A new constraint type would be a DNA change and break the "files open in Blender" promise. It is a later design step, not part of the first branch.

### My low / likely / high (median ms, and fps)

(1) native inner solve only, called from the Python window. (2) the whole solve path native (staged + session), Python read/write. (3) everything native except Blender's own evaluation. Hold = a contact-hold frame on its first visit.

| rig | gesture | today | (1) low / likely / high ms | (1) fps | (2) low / likely / high ms | (2) fps | (3) low / likely / high ms | (3) fps |
|---|---|---|---|---|---|---|---|---|
| tentacle | drag step | 4.0 (250 fps) | 1.3 / 1.5 / 1.8 | 770 / 670 / 560 | 0.9 / 1.0 / 1.3 | 1100 / 1000 / 770 | 0.2 / 0.35 / 0.6 | 5000 / 2900 / 1700 |
| tentacle | hold frame | 14.5-15 (68) | 9.0 / 9.5 / 10.5 | 110 / 105 / 95 | 7.5 / 8.0 / 9.0 | 133 / 125 / 111 | 0.3 / 0.7 / 1.5 | 3300 / 1400 / 670 |
| plain | drag step | 7.6-8.1 (128) | 2.2 / 2.5 / 3.0 | 450 / 400 / 330 | 1.9 / 2.1 / 2.5 | 530 / 480 / 400 | 0.4 / 0.6 / 1.0 | 2500 / 1700 / 1000 |
| plain | hold frame | 19.8-21.4 (49) | 14.5 / 15.5 / 17 | 69 / 65 / 59 | 14 / 14.8 / 16 | 71 / 68 / 63 | 0.4 / 0.8 / 1.5 | 2500 / 1250 / 670 |
| Rigify | drag step | 14.2-17 (64) | 7.5 / 8.5 / 10 | 133 / 118 / 100 | 6.5 / 7.7 / 9.5 | 154 / 130 / 105 | 1.4 / 3.5 / 4.5 | 710 / 290 / 220 |
| Rigify | hold frame | 40-44, p95 73-80 (24) | 34 / 37 / 40 | 29 / 27 / 25 | 33 / 36 / 39 | 30 / 28 / 26 | 2.3 / 4.5 / 9 | 430 / 220 / 110 |

(1) and (2) are measured by emulation in the real window (M3, M4) with a margin for the call overhead. Holds stay slow in (1) and (2) because about 15 ms (plain) and 33 ms (Rigify) per frame are Python reads, writes, digests and evaluations around the solve. (3) is estimated. Low assumes a redesigned Live path (one read, one write, 1-2 evaluations); high keeps today's number of evaluations.

## E. Decision

**Enough evidence to start a native solver branch: yes, for the drag path.** The port is exact, the gain on a drag step is 3x on light rigs and about 1.7x on Rigify, and the grab point (the main gesture) is a small addition I have shown to work. **Not enough to promise faster Live holds.** For those, the way the frame is built has to change first, and that can be done in Python today.

**First three build steps, in order**

1. **Stand-alone Python extension module** (pybind11/nanobind or the C API, built against Bforartists' Python 3.13 and numpy 2.3) with the inner solve **including the grab point**. It is a drop-in for `PuppetSolver.solve` in the prototype window behind a switch, with a shadow mode that runs both and logs any difference. *Proves:* the same poses in real sessions incl. skin drags and paths no recording covers; the real end-to-end gain (plain drag 7.7 to 2.5 ms) without rebuilding Bforartists; the call overhead.
2. **Port `PuppetStaged.solve` and the `DragSession` step / settle / polish / release logic** (warm starts, continuation, rescue, sub-steps, fading pins) into the same module. Replace the wall-clock deadline **inside** the inner loop with an iteration budget decided between solves. *Proves:* drag about 1-2 ms; deterministic, replayable sessions (record a whole drag, replay it bit for bit); the session API the in-tree code will need.
3. **In-tree module** under `source/blender/animrig` (Eigen, no DNA change), **gtests built on a curated subset of the recorded instances** (a few MB through LFS, tolerance 1e-6 mm, iteration count not compared), plus a bpy binding for the prototype window. *Proves:* it builds on all three CI platforms; it is the foundation for native rig read/write and, later, an evaluation-time hook for Live display.

**In parallel, in Python (cheap, the biggest hold-frame win):** read the rig once per Live frame instead of about 20 `joint_world` equivalents; skip or cache `Rig.digest` in the Live path (8 ms per Rigify frame); cut the 7-9 `view_layer.update()` calls per frame; reuse one `Drag` / session per frame instead of building a full window drag.

**Main risks**

* The prototype keeps moving (many `REVIEW PATCH` / `V61` switches). The port needs a frozen spec, with the recorded instances as the contract and re-recorded on every prototype change.
* Rounding-decided branches (the `STOP_KEEP` tie, `rho > 0`, the active-set hit test at 1e-9) can split iteration counts. Poses agreed in every case here, but near the known flip cases (the window's flip guard, 744-1494 mm jumps) the two may land in different minima. Test with cost and tolerance, not bits.
* The wall-clock deadline makes the Python results time-dependent (115 deadline-cut calls in my fresh set). They can only be replayed by iteration count.
* On Rigify the ceiling is Blender's evaluation and the number of round trips, not the solver.
* Two implementations during the transition. Keep Python as the reference until step 3 passes.

**What to harden in the Python solver first.** The builder's list of 9 points is not in the spike folder, so I cannot judge it item by item. These are the points that matter from this review, in order:
1. Make the still-mouse / no-gain exit explicit (a deterministic test, not a cost tie at rounding level), so both sides agree on iterations and C++ does not waste 4 rejected steps.
2. Move the deadline out of the inner loop: an iteration budget per call, with the time budget at the session level.
3. Freeze the module globals and `PUPPET_TUNING` switches into one config object passed to the solver. Delete or fence the dormant options (`EXPAND`, soft limit modes, `stopsc` / `stopsr`, `prior_to`, straight / soft reach, `dir` / `ori` / `hpos` priors) before porting; they are untested surface.
4. Decide on along-bone pins: the window never creates them. Either test them or drop them.
5. How the Live frame is built (reads, digests, evaluations per frame; see above). This is not solver hardening, but it is where hold frames spend their time.

## Files

* `cpp\dump.cpp` (raw-result driver, strips outputs), `cpp\puppet_solver_grab.hpp` + `replay_grab.cpp` + `dump_grab.cpp` (grab point), `cpp\puppet_solver_fast.hpp` / `puppet_solver_fastg.hpp` + `dump_fast.cpp` (LDLT variant). `scripts\build_review.bat`, `build_grab.bat`, `build_fast.bat`.
* `scripts\rnsd.py` (own reader), `compare.py`, `pyreplay.py` (bit check, perturbations), `compare_pert.py`, `rv_record.py` + `run_bf_review.sh` (fresh recordings), `run_bench_review.sh` + `agg_bench.py` (timing), `pyprof.py`, `rv_profile.py` (split + ablation).
* `out\compare_recorded.*`, `compare_fresh*.*`, `compare_float.json`, `compare_fast.json`, `py_bitcheck.*`, `perturb*.*`, `bench_r1\`, `bench_r2\`, `bench_summary_review.*`, `pyprof_plain_drag.txt`, `rvprof_<rig>\rvprof_<rig>.json`, `rvrec_<rig>\*.nsd` (fresh instances, scenario list in `scenarios_<rig>.json`), `dump\*.bin` (raw C++ results). Logs in `work\logs`.
