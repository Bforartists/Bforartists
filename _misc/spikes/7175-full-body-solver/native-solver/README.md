# Native (C++) puppet solver spike: same poses, how much faster

Issue #7175. Status: research spike plus an independent review, 2026-12-10. Build used: Bforartists 5.3.0 (Blender 5.4.0 Alpha core), Windows, headless runs only. Nothing here changes Bforartists; it is a record of a test.

## 1. Overview

The puppet solver of the posing prototype (the part that turns "drag this hand, keep both feet planted" into joint rotations) is written in Python with numpy. This spike ported only its inner solve to C++ (Eigen, double precision) and asked three things: does the port give the same poses, how much faster is it, and what does that buy in a real frame. The answers, as confirmed or corrected by the independent review: the port is exact (8 846 recorded calls and 4 963 fresh calls of the reviewer agree to 1.8e-7 mm at worst, no call over 0.01 mm); the inner solve is 13 to 24 times faster on the two bipeds and about 43 times faster on real tentacle work; a drag step becomes about 3 times faster on light rigs and about 1.7 times on Rigify; a Live contact-hold frame hardly changes (plain 20 to 15 ms, Rigify 40 to 37 ms), because those frames spend their time reading the rig, writing the controls and waiting for Blender's evaluation, not in the solver. The review recommends starting a native branch scoped to the solve path (drag path first) and fixing how the Live frame is built, in Python, in parallel. The builder's narrative report was never saved as a file and is not part of this record: everything below comes from the result tables, the scripts and the review.

## 2. In plain language

### 2.1 What was tested

- 🧩 The prototype's solver (Python) was recorded while it worked: every call, with all inputs and the result it gave.
- 🔁 The same inputs were then fed to the C++ port, outside Bforartists, and the poses were compared joint by joint (position and rotation of every joint).
- ⏱️ Both versions were timed on the same calls, one thread each, several repeats.
- 🔬 A second way to ask "what does it buy in a real frame": inside the running window the solver was replaced by a lookup of its own results plus a wait that stands in for the C++ time. The frame times were then measured, not computed.
- 🕵️ A separate reviewer redid all of it with an own comparison script and an own C++ driver, and added skin (grab point) drags that the first recordings did not contain.

### 2.2 Same poses?

Yes. The C++ code returns the same poses as the Python code on every call tried.

| set | calls | worst position difference | worst rotation difference | calls over 0.01 mm / 0.01 degrees |
|---|---|---|---|---|
| recorded by the builder (3 rigs) | 8 846 | 4.8e-9 mm | 3.9e-10 degrees | 0 |
| fresh calls of the reviewer, incl. 1 049 grab-point (skin) drags | 4 963 | 1.8e-7 mm | 1.4e-7 degrees | 0 |
| reviewer's perturbed calls (target moved 1 mm) | 2 798 | C++ and Python responses agree within 2.5e-9 mm | | 0 |

### 2.3 How much faster is the solve itself?

Per call of the inner solve, one thread. The Python and C++ columns are the reviewer's two runs (r1 / r2); the builder's runs are within a few percent. "Factor (median)" is the ratio of medians; "factor (mean)" is the ratio of means, which is the one to use for frame times.

| rig and gesture | Python (ms per call) | C++ (ms per call) | factor (median) | factor (mean) |
|---|---|---|---|---|
| plain biped, drag | 3.06 / 3.09 | 0.193 / 0.192 | 15.9 / 16.1 | 15.4 / 15.9 |
| plain biped, hold | 2.15 / 2.06 | 0.112 / 0.110 | 19.3 / 18.7 | 18.3 / 17.9 |
| Rigify biped, drag | 3.34 / 3.34 | 0.175 / 0.175 | 19.0 / 19.1 | 19.8 / 20.2 |
| Rigify biped, hold | 2.30 / 2.19 | 0.102 / 0.102 | 22.5 / 21.5 | 23.5 / 24.1 |
| tentacle, drag | 1.48 / 1.43 | 0.026 / 0.026 | 57.8 / 55.5 | 44.0 / 42.5 |
| tentacle, hold | 1.75 / 1.77 | 0.043 / 0.043 | 41.0 / 41.1 | 42.2 / 44.1 |

One correction from the review: the tentacle's "58 times" is carried by trivial calls (800 of its 1 578 drag calls are the first stage with the whole trunk frozen, one iteration). On calls that do real work the tentacle factor is about 43 times. The honest summary is 12 to 24 times on the bipeds and about 43 times on real tentacle work.

### 2.4 What it means for dragging

A drag step is: read the rig, solve, write the controls, let Blender evaluate. Medians in ms; the "native" columns are measured in the running window with the emulation of section 2.1, not computed. Rigify is noisy (today's value was 14.2 in one run and 17.1 in the next).

| rig | today (Python) | native inner solve | native solve path (inner solve plus staged logic) | frames per second, today to native inner (reviewer's table) |
|---|---|---|---|---|
| tentacle | 4.0 | 1.5 | 1.0 | 250 to 670 |
| plain biped | 7.6 to 8.1 | 2.5 | 2.1 | 128 to 400 |
| Rigify biped | 14.2 to 17.1 | 7.8 | 9.3 (noise, see below) | 64 to 118 |

The Rigify "native solve path" value (9.3 ms) is higher than the "native inner solve" value (7.8 ms), although it should be lower. This is run-to-run noise on the Rigify drag, not a cost of the staged logic: in the same run the drag step with the inner solve answered from a store at no cost measured 8.65 ms, and with no solve at all 8.9 ms. Each value is the median of one run. The reviewer's likely values for Rigify are 8.5 ms (native inner solve) and 7.7 ms (native solve path), see 3.8.

So dragging gets about 3 times faster on light rigs and about 1.7 times on Rigify, where Blender's own evaluation of a heavy rig (222 pose bones, 209 constraints) is the ceiling.

### 2.5 What it means for live contact holds

A "Live" hold frame is a frame inside a contact, solved when it is first visited (after any key or contact edit). Median ms per frame. Frames seen again with unchanged keys come from a cache and cost only 0.8 / 1.6 / 3.5 ms (tentacle / plain / Rigify) today.

| rig | today (measured) | native inner solve (measured, emulated in the window) | everything native except Blender's evaluation (ESTIMATE, low / likely / high) |
|---|---|---|---|
| tentacle | 14.5 to 15 (about 68 fps) | 9.5 (about 105 fps) | 0.3 / 0.7 / 1.5 |
| plain biped | 19.8 to 21.4 (about 49 fps) | 15.5 (about 65 fps) | 0.4 / 0.8 / 1.5 |
| Rigify biped | 40 to 44 (about 24 fps) | 39.0 measured, 37 likely in the review's summary (about 27 fps) | 2.3 / 4.5 / 9 |

The solver is not the bottleneck here. Reading the rig, writing the controls and Blender's evaluations take most of the frame. A faster solver alone changes a Rigify hold frame from about 40 to 44 ms to about 37 to 39 ms. The last column is only reachable if the whole path is native (rig reading and writing included) and the number of evaluations per frame is cut; it is an estimate, not a measurement.

### 2.6 What it does not prove

- 🚫 The C++ port has never run inside Bforartists. The in-window numbers use a lookup plus a wait as a stand-in for the C++ call.
- 🚫 The "everything native" column of 2.5 is an estimate, and for Rigify it assumes fewer evaluations than today's.
- 🚫 It does not make Live hold frames on Rigify fast. That needs a change of how the frame is built, which can be done in Python today.
- 🚫 It does not cover everything the Python solver can do: along-bone pins, limit modes other than "stops" and several dormant options were never exercised (see 3.6).
- 🚫 Measured on one Windows workstation with MSVC 2022 only; the machine was shared and other jobs were running (CPU load 8 to 85 %). No other compiler or platform is recorded.
- 🚫 Near the known flip cases of the window (744 to 1494 mm jumps) the two implementations may land in different minima; poses agreed in every case here.

## 3. Technical details

### 3.1 Method

- **Port.** `cpp/puppet_solver.hpp` is a step-for-step C++17 port of `PuppetSolver.solve` (kit v6.1, `solver/solve_puppet.py`) with Eigen, no algorithm change: task rows (pins, soft fading pins, drag), orientation tasks, share rule, mass springs, `root_k`, swivel by finite differences, posture prior with twist ease and bend stiffening, hard widened stops (limit mode "stops") with the active-set passes, Nielsen damping. `cpp/nsd.hpp` reads the neutral `.nsd` format, `cpp/replay.cpp` replays recorded instances, compares with the recorded Python result and times the solve. The header comment of `puppet_solver.hpp` (and of its review copies) says "see REPORT": that is the builder's narrative report, which was never saved as a file and is not part of this record. The scope it refers to is described in this section and in 3.6.
- **Recording.** `scripts/bf_record.py` (through `scripts/nspack.py`) wraps `PuppetSolver.solve` in a headless Bforartists (`-b --factory-startup -t 1`) and writes every call's complete inputs and outputs as plain arrays. The packer raises on anything it does not know, so an input cannot go missing silently. Rigs: a plain biped (30 joints, 66 degrees of freedom), a Rigify biped (27 joints, 57), a tentacle (13 joints, 39). Recording kinds: `drag` (battery of cancelled drags; both feet pinned on the bipeds, no pins on the tentacle), `hold` (a Live contact-hold pass), `holdfine` (a hold pass with a finer sub-step), `extra` (branches the plain drags do not reach: pin rotation, fading pins, limb root twist ease, `no_share`, `chest_free`, hang and room carry, mid joints).
- **Python replay outside Bforartists** (`scripts/replay_py.py`, Bforartists' own Python 3.13 and numpy 2.3) from the arrays alone. It reproduces the recorded result bit for bit (3.3); the timing of the same Python call inside and outside Bforartists differs by a ratio of 0.94 to 1.10.
- **Timing.** Single thread (`OPENBLAS/OMP/MKL_NUM_THREADS=1`), Python 3 passes, C++ 9 passes (median per call over passes), interleaved, three repeats, CPU load sampled before each block. Timer around `sol.solve` only; solver construction excluded on both sides (the window caches solver objects too); no process start; C++ timed without loading.
- **Split inside Bforartists.** `scripts/bf_profile.py` times the buckets of a drag step and of a Live hold frame (solver maths, staged logic, rig read, control write, Blender update, frame baseline, remaining Python). `scripts/project.py` turns them into projections with two ESTIMATES: 50 microseconds per Python-to-native call (`NATIVE_CALL_US`) and 0.10 ms for native rig read plus write (`NATIVE_RW_MS`).
- **Review.** The reviewer rebuilt the C++ with `/O2`, wrote an own driver that erases every recorded output array before the loaders see the record (`review/cpp/dump.cpp`) and an own comparison (`review/scripts/compare.py`, own `.nsd` reader), repeated the timing twice, re-recorded fresh instances through the window's own `Drag` path (`review/scripts/rv_record.py`) and instrumented the window again in six modes (`review/scripts/rv_profile.py`): M0 no wrappers; M1 exclusive buckets; REC real solves stored by a hash of their inputs; M2 inner solve answered from the store (costs about 0); M3 the store plus a busy wait of (that call's Python time divided by the speed-up) plus 0.02 ms, which emulates a native inner solve called from Python in the real window; M4 the same for the whole `PuppetStaged.solve`; M5 staged from the store, no wait. Every lookup hit.

### 3.2 The split of a frame, with the review's corrections

Builder's shares of today's mean (`out/profile_tables.md`):

| rig | gesture | solver maths | staged logic | read | write | Blender update | frame baseline | other Python |
|---|---|---|---|---|---|---|---|---|
| tentacle | drag step | 70 % | 7 % | 4 % | 14 % | 3 % | 0.0 % | 1 % |
| tentacle | hold frame | 41 % | 5 % | 23 % | 14 % | 2 % | 0.5 % | 14 % |
| plain | drag step | 73 % | 4 % | 5 % | 15 % | 2 % | 0.0 % | 1 % |
| plain | hold frame | 25 % | 2 % | 38 % | 15 % | 2 % | 0.6 % | 18 % |
| Rigify | drag step | 44 % | 2 % | 6 % | 21 % | 21 % | 0.0 % | 6 % |
| Rigify | hold frame | 14 % | 1 % | 22 % | 16 % | 16 % | 1.5 % | 29 % |

The review's own instrumentation (M1, ms per hold frame, means; the wrappers cost little, M1 is within 5 % of M0):

| ms per hold frame | inner | staged | read | digest | snapshot | write | restore | eval | rest | total |
|---|---|---|---|---|---|---|---|---|---|---|
| tentacle | 6.40 | 0.79 | 3.56 | 0.74 | 0.19 | 2.18 | 0.05 | 0.35 | 1.34 | 15.6 |
| plain | 5.02 | 0.43 | 7.57 | 1.53 | 0.38 | 3.16 | 0.11 | 0.38 | 1.78 | 20.4 |
| Rigify | 6.69 | 0.54 | 9.94 | **8.11** | 0.46 | 7.44 | 0.27 | 7.40 | 4.61 | 45.5 |

Corrections that stand (the review corrects the builder):

- **Rig reading on Rigify is about 40 % of a hold frame, not 22 %.** `Rig.digest` (the rig change check, 4.2 ms per call, two calls per frame, a Python RNA read) costs 8.1 ms per frame and the builder had put it into "other Python". "Other Python" proper is about 10 % on Rigify (not 29 %) and about 8 % on plain; reading is 46 % of a plain hold frame.
- "Read" really is reading: a `view_layer.update()` on a clean graph costs 0.0 ms; `joint_world` costs 0.31 to 0.35 ms per call; a hold frame makes 67 / 119 / 583 read calls (tentacle / plain / Rigify).
- **Solved frames are cached.** Live keeps every solved frame; a frame seen again with the same keys costs 0.8 / 1.6 / 3.5 ms. The builder did not mention it. The hold numbers in this record are first visits.
- **The builder's lower bound for Rigify (8.8 ms hold, 3.9 ms drag) is not a floor**, because it keeps today's 8.9 evaluations per hold frame and 2.2 per drag step. A drag step does about 2.2 write-evaluate-read rounds because the controls hang under constraint-driven bones, so a write lands in the previous round's frame. A native path needs fewer. **The Rigify floor of any design that writes controls is one frame change plus one to three evaluations: about 2.3 to 4.5 ms per hold frame and 1.4 to 3.5 ms per drag step** (one evaluation costs 1.2 ms after a tag, a frame change 0.73 ms).
- The projection's estimates hold up: 50 microseconds per native call is defensible, even generous (a binding with about 20 small arrays costs 5 to 30 microseconds; the review used 20); staged logic at 0 is fine (0.3 to 0.8 ms of Python, about 0.03 ms native); 0.1 ms for native rig read and write is fine **for in-tree C++ only**, because a stand-alone extension cannot read pose bones safely and it leaves the evaluations, which are the real cost on Rigify.
- The builder's projection (means) and the review's emulation agree within about 10 %:

| rig | gesture | today M0 / M0b | builder's projection, native inner | emulated native inner (M3) | builder's projection, native staged | emulated native staged (M4) | no solve at all (M5) |
|---|---|---|---|---|---|---|---|
| tentacle | drag step | 3.97 / 4.03 | 1.4 | 1.46 | 1.1 | 0.99 | 0.89 |
| tentacle | hold frame | 14.5 / 15.1 | 9.3 | 9.54 | 8.5 | 8.01 | 7.80 |
| plain | drag step | 8.09 / 7.59 | 2.4 | 2.52 | 2.1 | 2.08 | 1.61 |
| plain | hold frame | 21.4 / 19.8 | 17.2 | 15.5 | 16.8 | 14.8 | 14.5 |
| Rigify | drag step | 14.2 / 17.1 | 9.4 | 7.78 | 9.1 | 9.29 | 8.91 |
| Rigify | hold frame | 40.4 / 43.8 | 41.5 | 39.0 | 40.9 | 39.5 | 38.9 |

The Rigify drag row is the noisy one (today 14.2 and 17.1 in the same run; M4 above M3, see 2.4); there the projection and the emulation of the native inner solve differ by more than 10 % (9.4 against 7.78 ms).

The builder's own projection of a hold frame (`out/projection.md`, ms) with its estimates: today 15.2 / 22.3 / 47.9 (tentacle / plain / Rigify), native inner solve 9.3 / 17.2 / 41.5, plus staged logic 8.5 / 16.8 / 40.9, plus native read and write 3.0 / 5.1 / 23.0, lower bound (only Blender's evaluation plus native solve) 0.66 / 0.96 / 8.82. The last two columns rest on the estimates above, and the lower bound for Rigify is corrected as described.

### 3.3 Verification tables

Builder: C++ (double) against the recorded Python result, every instance (`out/bench_summary.md`; 8 846 instances in 11 recordings).

| rig | kind | instances | max position diff mm | 99th pct mm | max rotation diff deg | instances over 0.01 mm / 0.01 deg | iteration count differs | of which pose differs more than 0.01 mm |
|---|---|---|---|---|---|---|---|---|
| plain | drag | 1743 | 4.82e-09 | 2.47e-11 | 3.93e-10 | 0 | 176 | 0 |
| plain | hold | 124 | 6.63e-12 | 4.11e-12 | 9.38e-13 | 0 | 0 | 0 |
| plain | holdfine | 480 | 1.07e-11 | 4.27e-12 | 1.51e-12 | 0 | 0 | 0 |
| plain | extra | 956 | 1.08e-10 | 2.75e-11 | 1.49e-11 | 0 | 225 | 0 |
| rigify | drag | 1745 | 2.39e-10 | 3.17e-11 | 4.31e-11 | 0 | 200 | 0 |
| rigify | hold | 180 | 2.66e-09 | 1.50e-10 | 6.84e-10 | 0 | 0 | 0 |
| rigify | holdfine | 360 | 2.66e-09 | 6.24e-12 | 6.84e-10 | 0 | 0 | 0 |
| rigify | extra | 950 | 1.19e-10 | 3.91e-11 | 1.68e-11 | 0 | 225 | 0 |
| tentacle | drag | 1578 | 1.33e-12 | 6.66e-13 | 1.36e-13 | 0 | 0 | 0 |
| tentacle | hold | 374 | 1.33e-12 | 1.06e-12 | 4.02e-13 | 0 | 0 | 0 |
| tentacle | extra | 356 | 7.13e-11 | 4.64e-12 | 7.71e-12 | 0 | 0 | 0 |

The Python replay from the arrays alone matches the result recorded inside Bforartists bit for bit on all 8 846 (0.0 in every row of `out/bench_summary.md`). The reviewer repeated this on 1 278 calls (every 7th, all files): 1 278 of 1 278 bit-identical (`review/out/py_bitcheck.txt`).

Reviewer: the same comparison with an own driver and an own reader (`review/out/compare_recorded.txt`): max 4.9e-9 mm and 6.8e-10 degrees on the same 8 846 calls, 0 over 0.01. The comparison is joint-complete (world position and world rotation of every joint, rotation vectors, the root). The C++ cannot read the answer: the loader reads only inputs; the single output it reads is `o.iters` of a deadline-cut call, used as `max_iter` (the C++ has no clock), and the Python replay does the same. With all outputs stripped the results are identical. The results do move (median body movement per drag call 60 to 150 mm, up to 840 mm), so agreement is not a copy of the input. Perturbation: 1 624 calls with the drag target moved 1 mm and 1 174 calls with one pin target moved 1 mm: the response is 0.1 to 17 mm, and the C++ and Python responses agree within 2.5e-9 mm (`review/out/perturb*.txt`; in hold calls a drag-target change moves nothing because the drag there is a dummy).

Reviewer's fresh instances (18 scenarios per biped, 9 on the tentacle, through the window's own `Drag` path: four pins, rotation pins, locks, head and chest drags, pins switched on and off mid-drag, flicks, six grab-point drags, settle and release; holds with three overlapping contacts: both feet and the left hand):

| set | calls | compared | max pos mm | max rot deg | over 0.01 | iteration differs (pose diff) |
|---|---|---|---|---|---|---|
| plain drags (incl. 435 grab) | 1 626 | 1 626 | 1.3e-7 | 1.4e-7 | 0 | 126 (5.7e-13 mm) |
| plain holds, 3 contacts | 512 | 512 | 7.4e-10 | 1.6e-10 | 0 | 0 |
| Rigify drags (incl. 455 grab) | 1 483 | 1 483 | 1.8e-7 | 1.4e-7 | 0 | 123 (6.9e-14 mm) |
| Rigify holds, 3 contacts | 654 | 654 | 2.0e-9 | 5.0e-10 | 0 | 0 |
| tentacle drags (incl. 159 grab) | 688 | 688 | 1.9e-10 | 3.1e-11 | 0 | 0 |

These 4 963 calls contain 1 049 grab-point drags (435 + 455 + 159), including 161 Rigify calls with `bend_k` and spine twist ease. Newly exercised and in agreement: grab point, `bend_k`, twist ease, rotation pins on plain (121 calls), frozen hinges (402 plain, 302 Rigify), soft fading pins, `no_share`, `chest_free`, tight solves, 115 deadline-cut calls.

**The 826 iteration-count mismatches** (176 + 225 + 200 + 225 in the builder's table) are confirmed and explained by the review. Every one is Python 1 iteration, 0 rejected, against C++ 4 iterations, 4 rejected. In all of them the result is the start pose (moved 0.0 mm from the press): Python accepts a first step that gains nothing and leaves by `STOP_KEEP`; C++ rejects it by a rounding difference, raises the damping four times and leaves by `rejected > 3`. Both return the start pose and the poses agree to 1.9e-13 mm. The cost in these calls is 1.4 to 2.3, so it is a rounding tie, not a tiny cost. The reviewer's fresh data adds 2 calls the other way round and 1 call (3 against 5 iterations) that moved 685 mm and still agrees to 5.7e-13 mm. Side effect: C++ wastes three iterations on these calls (about 300 microseconds instead of 70), so the speed-up is understated there.

### 3.4 Timing tables

Builder (`out/bench_summary.md`): microseconds per inner solve call, single thread; median and 95th percentile over the calls; spread = min to max over three repeats.

| rig | kind | calls | Python+numpy median | Python p95 | C++ double median | C++ double p95 | C++ float median | speed-up (median, double) | speed-up range | speed-up p95/p95 | speed-up float |
|---|---|---|---|---|---|---|---|---|---|---|---|
| plain | drag | 1743 | 3028 (3026..3103) | 4928 (4816..5173) | 196 (194..196) | 320 (317..320) | 149 (147..150) | 15.6x | 15.5..15.9 | 15.6x | 20.5x |
| plain | hold | 124 | 2090 (2051..2189) | 4811 (4759..4837) | 111 (111..115) | 283 (283..284) | 115 (114..116) | 18.8x | 18.5..19.1 | 17.0x | 18.2x |
| plain | holdfine | 480 | 2359 (2148..2545) | 5209 (4781..5835) | 121 (112..127) | 286 (285..290) | 118 (115..118) | 19.2x | 18.5..21.1 | 18.2x | 20.5x |
| plain | extra | 956 | 2861 (2861..2861) | 4848 (4848..4848) | 243 (243..243) | 348 (348..348) | 190 (190..190) | 11.8x | 11.8..11.8 | 13.9x | 15.0x |
| rigify | drag | 1745 | 3365 (3314..3447) | 6400 (6289..6569) | 175 (175..177) | 364 (363..366) | 134 (134..136) | 19.2x | 19.0..19.5 | 17.6x | 25.2x |
| rigify | hold | 180 | 2098 (2087..2170) | 5175 (5130..5533) | 103 (103..104) | 220 (220..220) | 146 (146..148) | 20.2x | 20.1..21.1 | 23.5x | 14.4x |
| rigify | holdfine | 360 | 2423 (2143..2619) | 5547 (5293..5884) | 104 (104..106) | 221 (221..222) | 148 (148..149) | 23.3x | 20.7..24.7 | 25.1x | 16.3x |
| rigify | extra | 950 | 3105 (3105..3105) | 5231 (5231..5231) | 196 (196..196) | 290 (290..290) | 153 (153..153) | 15.9x | 15.9..15.9 | 18.1x | 20.2x |
| tentacle | drag | 1578 | 1390 (1294..1411) | 2116 (2094..2172) | 24 (24..25) | 47 (46..47) | 24 (23..24) | 56.6x | 53.5..57.6 | 45.6x | 58.7x |
| tentacle | hold | 374 | 1739 (1710..1772) | 2120 (1998..2276) | 43 (41..43) | 46 (44..47) | 42 (41..43) | 41.4x | 40.7..41.5 | 46.2x | 41.1x |
| tentacle | extra | 356 | 1691 (1691..1691) | 3195 (3195..3195) | 29 (29..29) | 69 (69..69) | 25 (25..25) | 58.4x | 58.4..58.4 | 46.1x | 67.4x |

On the calls where C++ and Python did the same number of iterations and rejected steps ("same work only", `out/bench_summary.md`), the factors are 16.8x (plain drag, 1 567 of 1 743 calls), 18.8x (plain hold), 22.0x (Rigify drag), 20.2x (Rigify hold), 56.6x (tentacle drag), 41.4x (tentacle hold). The `extra` kinds have one repeat only (their spread is zero by construction).

Reviewer's two runs (medians in microseconds per call; other jobs on the machine, CPU load 8 to 80 %; C++ 9 passes, Python 3 passes):

| recording | Python r1 / r2 | builder Python | C++ r1 / r2 | builder C++ | x (medians) r1 / r2 | builder x | x (means) r1 / r2 | tuned variant: us / x (means) | AVX2 us |
|---|---|---|---|---|---|---|---|---|---|
| plain drag | 3063 / 3089 | 3026-3103 | 193 / 192 | 194-196 | 15.9 / 16.1 | 15.5-15.9 | 15.4 / 15.9 | 144 / 20.9 | 151 |
| plain hold | 2151 / 2055 | 2051-2189 | 112 / 110 | 111-115 | 19.3 / 18.7 | 18.5-19.1 | 18.3 / 17.9 | 86 / 23.1 | 99 |
| Rigify drag | 3338 / 3343 | 3314-3447 | 175 / 175 | 175-177 | 19.0 / 19.1 | 19.0-19.5 | 19.8 / 20.2 | 135 / 26.9 | 138 |
| Rigify hold | 2298 / 2192 | 2087-2170 | 102 / 102 | 103-104 | 22.5 / 21.5 | 20.1-21.1 | 23.5 / 24.1 | 79 / 30.5 | 84 |
| tentacle drag | 1480 / 1431 | 1294-1411 | 26 / 26 | 24-25 | 57.8 / 55.5 | 53.5-57.6 | 44.0 / 42.5 | 23 / 48.2 | 24 |
| tentacle hold | 1745 / 1768 | 1710-1772 | 43 / 43 | 41-43 | 41.0 / 41.1 | 40.7-41.5 | 42.2 / 44.1 | 38 / 50.8 | 40 |
| fresh plain drag (grab) | 3077 / 3090 | | 213 / 213 | | 14.4 / 14.5 | | 15.1 / 15.3 | | |
| fresh plain hold, 3 contacts | 3342 / 3449 | | 253 / 252 | | 13.2 / 13.7 | | 13.7 / 14.3 | 187 / 19.2 | 198 |
| fresh Rigify drag (grab) | 3367 / 3399 | | 177 / 176 | | 19.0 / 19.3 | | 20.4 / 20.7 | | |
| fresh Rigify hold, 3 contacts | 3104 / 3107 | | 154 / 150 | | 20.2 / 20.7 | | 19.1 / 19.6 | 118 / 25.3 | 129 |
| fresh tentacle drag (grab) | 1678 / 1638 | | 44 / 44 | | 38.0 / 37.3 | | 39.7 / 40.2 | | |

Is it fair? The review says yes: same inputs, same iteration counts except the 826 rounding ties (which make C++ slower), single thread on both sides, Python timed without the recorder, C++ timed without loading, solver construction excluded, warm, no process start. The factors for frame time are the ratios of means: tentacle 42 to 44, plain 15 to 18, Rigify 20 to 24; the fresh 3-contact plain holds are lower, 13 to 14.

Where Python spends its time (`review/out/pyprof_plain_drag.txt`): 1 390 microseconds per iteration, only about 22 % linear algebra, and that part is slow because **the numpy bundled with Bforartists has no optimised BLAS** (`blas: auto`, `lapack_lite`): `J^T J` at 120 x 66 takes 240 microseconds. The other 78 % is interpreter and small-array numpy overhead (45 000 `exp_b`, 29 000 `log_b`, 45 000 `np.stack` calls for 1 743 solves). A numpy clean-up could give perhaps 1.5 to 2 times. Numba could get close to C++ but cannot ship inside Bforartists (LLVM, tied to Python 3.13 and numpy 2.3, about 100 MB, JIT pauses); the reviewer did not try it.

### 3.5 Float rejected, AVX2, and the tuned linear solve

- **Float is rejected.** C++ with `float` against the recorded double result (`out/bench_summary.md`, repeat 1): max position difference 1.3 mm (plain drag), 3.28 mm (plain extra), 5.81 mm (Rigify drag), 6 mm (Rigify hold), 11.7 mm (Rigify extra), 0.756 / 0.177 / 0.891 mm on the tentacle; max rotation difference 0.934 degrees; iteration counts differ on 271 of 1 743 calls (plain drag) up to 422 of 1 745 (Rigify drag). Reviewer: confirmed inaccurate (up to 5.9 mm on Rigify drags in the review's run, 11.7 mm on the builder's extra battery); correction: float is about 20 to 25 % faster (plain 145 against 193 microseconds), which the builder's own table also shows. The conclusion stands: use double.
- **AVX2** (`scripts/build_cpp_avx2.bat`, `/arch:AVX2`): 7 to 21 % faster (reviewer; the builder found 5 to 23 %), see the last column of the table above.
- **Tuned linear solve** (review copy `review/cpp/puppet_solver_fast.hpp`: `LDLT` solve instead of partial-pivot LU on a symmetric positive-definite matrix, and a symmetric rank update for the product): 12 to 26 % less time (1.1 to 1.35 times faster) with the same accuracy (max 5.4e-9 mm in `compare_fast.json`, which is not in this record, see `NOT_INCLUDED.md`). The port also allocates per iteration (vectors in `apply`, `cost`, `spring_tgt`, temporary Jacobians, a copy `Jf = Jw_.topRows(r)`); removing the allocations would gain more. None of this changes a frame noticeably: the C++ call is already 0.02 to 0.25 ms. The factors above are therefore conservative.

### 3.6 What is ported and what is not

Ported (see 3.1) and verified: the whole inner solve for the calls the window makes. Added by the reviewer in a copy, not in the builder's port: the **grab point** (skin drag), the window's main gesture in v6.1: the dragged point is `P[dj] + W[dj] Q[dj] grab`, the last task's Jacobian rows include the dragged joint's own rotation, no orientation hold on the dragged joint, the share rule stays on; about 10 Python lines in `PuppetSolver.solve` plus `bend_k` in `PuppetStaged` (already ported); about 25 lines in `review/cpp/puppet_solver_grab.hpp`, marked `REVIEW (grab point)`, with `replay_grab.cpp` and `dump_grab.cpp`. The variants `puppet_solver_fast.hpp` and `puppet_solver_fastg.hpp` (tuned solve; the second also with the grab point) are likewise review copies.

Not ported (the loader refuses such a call): straight and soft reach, dir/ori/held priors, soft limit cost modes ("hinge", "soft", "v53", "stopsc", "stopsr"), `prior_to`, the wall-clock deadline (a deadline-cut call is replayed with its iteration count), `EXPAND`. Not ported at all, because they are outside the inner solve: `PuppetStaged.solve` (warm starts, continuation, rescue, sub-steps, fading pins), the `DragSession` step / settle / polish / release logic, rig reading and writing, the Live frame building.

Coverage of the 8 846 recorded calls (reviewer): joint drags only; both feet pinned on the bipeds, no pins on the tentacle drags; no settle, polish or release in the drag battery, so the tight final solves (`tol 1e-4`) appear only in the hold recordings. Never exercised in any set: along-bone pins (the window always passes `along=None`), limit modes other than "stops", the dormant options the loader refuses. The reviewer would not port the dormant ones at all.

### 3.7 Hardening list for the Python solver (before porting)

The builder's list of nine points is not in the spike folder, so the reviewer could not judge it item by item. The reviewer's list, in order:

1. Make the still-mouse / no-gain exit explicit (a deterministic test, not a cost tie at rounding level), so both sides agree on iterations and C++ does not waste four rejected steps.
2. Move the deadline out of the inner loop: an iteration budget per call, with the time budget at the session level.
3. Freeze the module globals and `PUPPET_TUNING` switches into one config object passed to the solver. Delete or fence the dormant options (`EXPAND`, soft limit modes, `stopsc` / `stopsr`, `prior_to`, straight / soft reach, `dir` / `ori` / `hpos` priors) before porting; they are untested surface.
4. Decide on along-bone pins: the window never creates them. Test them or drop them.
5. How the Live frame is built (reads, digests, evaluations per frame). Not solver hardening, but where hold frames spend their time (3.8).

### 3.8 Where a native solver could live, how to expose it, and the recommended build steps

The reviewer's recommendation is yes, start a native solver branch for the drag path, scoped to the solve path (inner solve, grab point, staged logic, session), and in parallel fix how the Live frame is built, in Python. Three build steps, in order:

1. *(Done as a research record: see `step1/README.md`.)* **Stand-alone Python extension module** (pybind11, nanobind or the C API, built against Bforartists' Python 3.13 and numpy 2.3) with the inner solve **including the grab point**. A drop-in for `PuppetSolver.solve` in the prototype window behind a switch, with a shadow mode that runs both and logs any difference. Proves: the same poses in real sessions, including skin drags and paths no recording covers; the real end-to-end gain (plain drag 7.7 to 2.5 ms) without rebuilding Bforartists; the call overhead.
2. **Port `PuppetStaged.solve` and the `DragSession` step / settle / polish / release logic** into the same module. Replace the wall-clock deadline inside the inner loop with an iteration budget decided between solves. Proves: a drag of about 1 to 2 ms; deterministic, replayable sessions (record a whole drag, replay it bit for bit); the session API the in-tree code will need.
3. **In-tree module** under `source/blender/animrig` (Eigen, no DNA change), gtests built on a curated subset of the recorded instances (a few MB through Git LFS, tolerance 1e-6 mm, iteration count not compared), plus a bpy binding for the prototype window. Proves: it builds on all three CI platforms; it is the foundation for native rig read and write and, later, an evaluation-time hook for Live display.

**Evaluation-time solve (later, not part of the first branch).** Live holds are display-only by design (they never key), so a solve that runs inside the pose evaluation, after the rig's constraints like Blender's IK tree, could pose the deform chain in one evaluation with no control write and no second pass: about 1.2 to 2 ms on Rigify. It must be a runtime hook with no saved constraint and **no file format change**: a new constraint type would be a DNA change and break the promise that files open in Blender. The costs: the controls would not show the pose (keying, IK/FK snapping and other tools see a different pose), and drags that get keyed still need a control write at release.

**In Python, in parallel (cheap, the biggest hold-frame win):** read the rig once per Live frame instead of about 20 `joint_world` equivalents; skip or cache `Rig.digest` in the Live path (8 ms per Rigify frame); cut the 7 to 9 `view_layer.update()` calls per frame; reuse one `Drag` / session per frame instead of building a full window drag.

The reviewer's low / likely / high table (median ms per step or frame; (1) native inner solve from the Python window, measured by emulation with a margin for the call overhead; (2) the whole solve path native with Python reads and writes, measured by emulation; (3) everything native except Blender's own evaluation, ESTIMATED; low assumes a redesigned Live path with one read, one write and 1 to 2 evaluations, high keeps today's number of evaluations):

| rig | gesture | today | (1) low / likely / high | (2) low / likely / high | (3) low / likely / high, estimate |
|---|---|---|---|---|---|
| tentacle | drag step | 4.0 (250 fps) | 1.3 / 1.5 / 1.8 | 0.9 / 1.0 / 1.3 | 0.2 / 0.35 / 0.6 |
| tentacle | hold frame | 14.5-15 (68 fps) | 9.0 / 9.5 / 10.5 | 7.5 / 8.0 / 9.0 | 0.3 / 0.7 / 1.5 |
| plain | drag step | 7.6-8.1 (128 fps) | 2.2 / 2.5 / 3.0 | 1.9 / 2.1 / 2.5 | 0.4 / 0.6 / 1.0 |
| plain | hold frame | 19.8-21.4 (49 fps) | 14.5 / 15.5 / 17 | 14 / 14.8 / 16 | 0.4 / 0.8 / 1.5 |
| Rigify | drag step | 14.2-17 (64 fps) | 7.5 / 8.5 / 10 | 6.5 / 7.7 / 9.5 | 1.4 / 3.5 / 4.5 |
| Rigify | hold frame | 40-44, p95 73-80 (24 fps) | 34 / 37 / 40 | 33 / 36 / 39 | 2.3 / 4.5 / 9 |

### 3.9 Limits and risks

- The prototype keeps moving (many `REVIEW PATCH` / `V61` switches). A port needs a frozen spec, with the recorded instances as the contract, re-recorded on every prototype change.
- Rounding-decided branches (the `STOP_KEEP` tie, `rho > 0`, the active-set hit test at 1e-9) can split iteration counts. Test with cost and tolerance, not bits.
- The wall-clock deadline makes Python results time-dependent (115 deadline-cut calls in the reviewer's fresh set); they can only be replayed by iteration count.
- On Rigify the ceiling is Blender's evaluation and the number of round trips, not the solver.
- Two implementations during the transition: keep Python as the reference until step 3 passes.
- The "everything native" numbers are estimates (3.8).

### 3.10 Not done

- No native code ran inside Bforartists; no binding was written; no in-tree build.
- No real-window test of a native solve; the in-window numbers are emulations.
- numba was not tried.
- The tuned solve and the grab point exist only as review copies, not merged into the builder's port.
- Along-bone pins, limit modes other than "stops" and the dormant options were not exercised.
- The builder's narrative report and the builder's list of nine hardening points are not part of this record.
- Only one machine, one compiler, one platform.

## 4. What is in this folder

| path | content |
|---|---|
| `cpp/` | the port: `puppet_solver.hpp`, `nsd.hpp`, `replay.cpp` |
| `scripts/` | recording, replay, profiling, projection and build scripts (the Python and shell scripts take their folders from environment variables, see below) |
| `out/` | the summary tables (`bench_summary.md` and `.json`, `profile_tables.md`, `profile_summary.md`, `projection.md` and `.json`), and in `out/bench/` a one-line summary per timing run (the per-call CSV tables are not included, see `NOT_INCLUDED.md`) |
| `review/REVIEW.md` | the independent review (the review overrides the builder's numbers where they differ) |
| `review/cpp/` | the review's raw-result driver `dump.cpp`, the grab-point variant (`puppet_solver_grab.hpp`, `replay_grab.cpp`, `dump_grab.cpp`), the tuned linear solve variants (`puppet_solver_fast.hpp`, `puppet_solver_fastg.hpp`, `replay_fast.cpp`, `dump_fast.cpp`) |
| `review/scripts/` | the reviewer's scripts |
| `review/out/` | the reviewer's result tables |
| `step1/` | **build step 1** (the reviewed state): the stand-alone C++ module `puppet_native` (`src/`), the shim `native_shim.py` that lets the prototype window use it (modes 0 / 1 / shadow), the launcher, the review of the module with its patches and result tables; start with `step1/README.md` |
| `NOT_INCLUDED.md` | what was left out and how to regenerate it |
| `EDITS.md` | the edits made to the copied files |

Environment variables used by the scripts: `NS_WORK` (a work folder that holds `cpp`, `scripts`, `out` and the rig files in `rigs`), `BFORARTISTS` (the Bforartists build folder), `PUPPET_CODE` and `PUPPET_TESTS` (the `code` and `tests/p61` folders of the puppet window v6.1 prototype, which supply `solve_puppet.py` and the scene helpers), `VCVARS64` and `BFA_SRC` for the `.bat` build scripts. The v6.1 prototype is not in this folder: it is being published in a separate pull request under `window/v6_1/` of the 7175 spike folder. The rig files (a plain biped, a Rigify biped, a tentacle in front of a wall) are Blender files and are not included. So the recorded instances cannot be regenerated from this record alone.
