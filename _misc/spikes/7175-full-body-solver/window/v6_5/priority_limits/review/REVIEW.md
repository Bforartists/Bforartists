# Review of K1 "graceful limits" (prioritised level solve) and the RK1 fixes

The spike was re-measured headless only (`bforartists.exe -b --factory-startup -t 1` on copies). **What:** K1 replaces the "whole body follows at once" answer past a limb's stop with a stack of levels (pins, drag, body-stays-put by distance along the skeleton, posture). **Why:** the animator wants the hips to give first, then the spine, the chest and the arms, gradually. **Verdict: the builder's numbers are real, but K1 is not safe as it was.** Pins slipped up to 5.8 mm. The body wandered on still frames, which caused the late sawtooth. It changed 100 of 168 ordinary drags. My fixes (RK1) meet the acceptance rules on the 32 pulls:

- no pull is worse on pin slip or limit excess;
- only 2 pulls have more pops (both small);
- the largest pop is 145 mm, against OFF's 319;
- the per-step maxima are better on most pulls.

The ordinary battery is bit-identical on 150 of 168 drags. The one rule I could not meet is the review's onset-order rule (0 better / 5 worse). That rule counts "everything starts together" as correct order (finding 8). **Recommendation:** hands-on as an **experiment** (`-Priority`), not yet the default. The remaining faults are listed below as things the animator will see.

## 🎬 For the animator

**What a pull past a limit does now (with `-Priority`)**
- **Thigh pulled out, nothing pinned (your example, Rigify).**
  - OFF: past the stop, every body part moves about 97 mm in the first 10 mouse steps. All 7 groups start in the same step.
  - Now: after the same 10 steps the hips have moved 38 mm, the spine 53 and the chest 37. The head has moved 12 mm, the shoulders 9 and the arms 7.
  - For the first 20 mouse steps the head moves at most 1.2 mm per 10 mm of mouse (OFF: 9.4). The knee stays on the mouse (6 mm at the end, OFF 38).
  - Later, the more you pull, the more the whole body leans after the leg. There is no jitter any more.
- **The same on the plain rig.** The hips and spine take the pull. The chest, head and shoulders start 11-13 steps later. The head never moves more than 1 mm per 10 mm.
- **Elbow pulled forward, feet pinned (Rigify).** The head's worst step is 10 mm per 10 mm of mouse (OFF 110). The shoulders go first, then the chest, the spine and the hips (onsets 2 / 7 / 9 / 12 steps).
- **Arm pulls on the plain rig.** The worst head or hand step is 3-21 mm per 10 mm (OFF 10-117).
- **Pinned feet stay pinned.** The worst slip is 0.27 mm (OFF itself slips 0.6 mm on Rigify). The builder's version slipped 3.4-5.8 mm.
- **A drag that never reaches a stop is exactly the old tool.** This covers ordinary reaching, over-reaching an arm, head and spine drags, and hands with pinned elbows that stay in range.

**What will still look wrong**
- **Rigify, after a long pull (25+ steps past the stop):** the body tips over as one piece. The head then travels up to 15 mm per 10 mm of mouse on the free thigh pull (OFF 12) and up to 30 on arm pulls (OFF 44). It is smooth, but it is fast.
- **Rigify chest:** the chest bends together with the spine rather than after it. The rig's own rule bends spine1-3 alike (finding 4). On the plain rig the chest waits.
- **When it takes over:** the limb's lower part (shin and foot of a dragged knee) swings into a hanging pose over 4-5 mouse steps. You may see the foot drift.
- **Fast flicks:** the body trails behind the mouse and catches up only while it is still behind. This is the intended "trailing body".
- **Slower in Python:** a call past the limit costs about 37 ms (plain) and 80 ms (Rigify). The p95 is 55 / 123 ms. Expect a heavier drag on Rigify (finding 5).
- **Pinned feet with the other leg pulled (Rigify):** OFF leaves the knee 500-900 mm behind the mouse. Now the knee follows, so the body moves a lot (head up to 8-17 mm per 10 mm). That is the price of following.
- **Rigify, shin pulled back with the other foot pinned:** nothing changes. The stop is reached when the old solver is already far behind, so the new solve does not take over (finding 1c).

**What to try**
1. Rigify: pull a thigh out with nothing pinned, slowly, past the stop, then keep pulling. Watch the hips go first.
2. Pin both feet and pull the elbow forward, then up. The head should stay calm.
3. Pull the arm past its stop, then come back inside the reach. The body should come home without a jump.
4. Compare with the same drags without `-Priority`.

**Plots** (in `review\pictures\`; columns OFF / builder K1 / review RK1; x axis = mouse travel; bottom row = mm per 10 mm of mouse):
- `rk_rigify_thigh_out_free.png`: your example. Staggered start, no sawtooth.
- `rk_rigify_elbow_fwd.png`: head 110 → 10 mm per step.
- `rk_rigify_thigh_out.png`: other foot pinned. OFF misses the mouse by 651 mm; K1 follows but slips 5.75 mm; RK1 follows with 0.20 mm slip.
- `rk_plain_uarm_back.png`: plain arm, head 117 → 16 mm.

## 🔧 Technical findings

Harness: the review's `rp63.py` with a simulated clock (deterministic), copied to `review\scripts\`. It now also records the read-back limit excess, the largest pop, merged mouse events and level-solve calls. Runners: `rr.sh`, `rk.sh`. Scorers: `acc.py` (acceptance), `permm.py` (per 10 mm of mouse), `rk_bat.py` (battery), `rawcmp.py`, `hl_cmp.py`. Results are in `review\out\` (`score_final.txt`, `battery_final.txt`, `headless_final.txt`, `table_final.md`).

### Task 1: re-measured

- **OFF identity holds.** These sets were identical:

  | Comparison | Result |
  |---|---|
  | Battery T01-T17, builder code with the setting unset, against the untouched v6.4 code | 4536 of 4536 arrays (2268 per rig) |
  | Battery, my RK1 code with the setting unset | 4536 of 4536 |
  | 32 pulls, both codes with the setting unset, against the v6.3 review's `pull_fin` | all 32 identical |
  | Builder's ON run, re-run by me | identical to his `out\fin`, bit for bit |

- **"24 vs 28 pulls": 24 is right.** `agg2.py` drops 3 spine pulls and `shin_out` per rig, which leaves 12 per rig. The v6.3 review's text said 14 per rig.
- **The builder's headline numbers reproduce:**
  - head 0.0-0.8 mm per step for 20 steps (OFF 9.4 in those steps, 12 overall);
  - elbow forward 110 → 9 mm;
  - plain worst step 117 → 9-12 mm;
  - pops worse in 10 of 24 pulls; pin slip 5.75 / 3.39 / 4.71 mm.
- **Staggered onset: real, mostly right order.**
  - Legs (plain): hips and spine at the stop, chest +11-14 steps, neck/head +13-16, shoulders +13-15.
  - Arms (both rigs): shoulders → chest → spine → hips, with growing gaps (Rigify elbow forward: 2 / 7 / 9 / 12).
  - Exceptions:
    - The neck moves with the shoulders on every arm pull, OFF included. It sits next to the clavicles.
    - On pinned-leg pulls the spine group starts one step before the "hips" group. "Hips" is measured at the hip joints, at the pelvis pivot.
- **The sawtooth is real, and its cause is not the one the builder gave** (finding 3).

### Score: OFF / builder / review (24 scored pulls; better / worse than OFF; tolerances 3 mm, 5 mm miss, 0 pops, slip > 0.5 mm and +0.05, limit +0.5 deg)

| metric | builder K1 | review RK1 |
|---|---|---|
| pin slip worse | **3** (5.75, 3.39, 4.71 mm) | **0** (worst +0.06 mm) |
| limit excess worse, solver pose | 0 | 0 |
| limit excess worse, pose read back after release (32 pulls) | **4** (up to 9.2 deg) | **0** |
| pops better / worse | 12 / **10** | 18 / **2** |
| largest pop (OFF worst 319 mm) | 306 mm | 145 mm (OFF's own pre-limit pop) |
| head per step, better / worse | 18 / 6 | 16 / 6 |
| hand per step, better / worse | 18 / 4 | 17 / 3 |
| head / hand per 10 mm of mouse | 17/5, 19/3 | 17/4, 19/3 |
| first 20 mouse steps after the limit, head / hand | 18/0, 19/0 | 19/0, 17/1 |
| largest head/hand per 10 mm, plain / Rigify (OFF 117 / 110) | 9 / **125** | 21 / 30 |
| groups starting in the same step, better / worse | 14 / 1 | 13 / 1 |
| order, review rule / strict rule | 0/4, 2/1 | 0/5, 1/1 |
| miss at end, better / worse | 12 / 1 | 12 / 0 |

Per pull (each cell OFF / builder / review): `review\out\table_final.md`.

### Finding 1: pops (`code\solver\solve_puppet.py:1156` (K1) → `handson\code\solver\solve_puppet.py:1159-1163`; `solve_priority.py:224`, `:149-160`)

There were three sources:
- **(a) Hand-over back to the limb-only pose.** When the limb alone could follow again, K1 switched straight to X. X has the trunk at the press, while K1's pose had it bent.
  - The trunk could not come home first. K1 cuts the whole posture vector to 0.4 in scaled variables (`code\solver\solve_priority.py:201`), and a nearly frozen trunk joint (a0 → 0, cost 1e6) moved 1/1000 deg per iteration.
  - Plain elbow_back: 306-320 mm forearm flip.
  - Fix: K1 keeps the drag until its pose is within 1 mm of X (`RK_EXIT_MM`). The largest pop is now 145 mm.
  - A per-joint posture cut (`RK_PRIOR_X`) was tried. It is not better (pops 16/4), so it stays off.
- **(b) Taking over swings the part below the dragged joint.** The shin and foot hang on the weakest level, so the knee bent 17 deg in one step (Rigify thigh_out / thigh_fwd: 146-151 mm).
  - Fix: a cap of 0.06 rad per call on the dragged joint's own turn and below (`RK_JCAP_SUB`).
- **(c) Late take-over.** A gate that opened when the old solver was already 132 mm behind pulled the spine 21 deg in one step (Rigify shin_back).
  - Fix: the level solve takes over only while the limb alone misses by under 25 mm (`RK_ENTRY_MM`). On Rigify shin_back the gate then never opens: that pull is the OFF pull, bit for bit (knee 912 mm behind the mouse at the end).

Remaining:
- Rigify thigh_out: 3 pops vs 2. The extra one is a 3 mm polish twitch.
- Rigify elbow_up: 3 pops vs 1. The arm turns 4.6-4.8 deg per 10 mm; the rule allows 4.

### Finding 2: pin slip (`code\solver\solve_priority.py:35-36, 213, 220, 230`)

- Pins were never level 0. `hier()` is exactly one weighted least squares; I checked it against one normal-equation solve on 50 random stacks: 7e-9.
  - The pin weight is (0.005 / 0.0005)² = 100 × the drag. Against an unreachable target the pins give about 1 % of the clipped drag error.
- Then three things bent the step without a correction:
  - the per-joint trust region (non-uniform);
  - the final clamp after 3 active-set passes;
  - the backtracking, which takes the last halving even when it is worse.
- Fix (`RK_PINFIX`, `solve_priority.py:229-259` and `:389`):
  - After a step that leaves a pin off by more than 0.3 mm, a Gauss-Newton projection on the hard pins runs. It uses only the pin rows, with the minimum change in the metric, and its own active set.
  - The pose handed out is projected to 0.02 mm. Fading pins stay weighted rows.
- Result: no pull worse. Rigify thigh_out 5.75 → 0.20 mm, uarm_back 4.71 → 0.02. Rigify shin_back (builder 3.39) now runs the old solver (finding 1c): 0.64, as OFF. The 0.2-0.6 mm left on Rigify is the rig's write-back; OFF has it too.

### Finding 3: sawtooth and wandering (`code\solver\solve_priority.py:140, 230`)

- The centre-out cost is a cost of *moving* a joint per iteration (the `|y|²` term). At the fixed point only the levels count, and the whole body follows.
- I tested this: a monotone merit over all levels with Levenberg-Marquardt damping (`RK_MERIT=1`). It converges, and it is worse:
  - head per step 5 better / 18 worse;
  - first 8 steps after the limit 4 / 17;
  - rejected calls made a new 0/20 sawtooth.
- **K1's graceful order lives in its 12 iterations per call.** Every extra call with the same mouse point (settle, polish, a clock-cut call repeated) walked the body further. Their number varies from step to step: 0 mm, then 20 mm.
- Fix (`RK_RATE`, `:255-262, 388`): 12 iterations per 10 mm of mouse, kept as a budget across calls.
  - Nothing is spent while the mouse is still, unless the dragged point is off the mouse.
  - Deterministic, no clock.
- Result: smooth curves (see the plots). Builder Rigify worst 125 → 30 mm per 10 mm.

### Finding 4: limit excess (`code\solver\solve_priority.py` has no share rule; `solve_priority.py:100-102, 192, 299-302`)

- The solver pose never left its stops. The 7-12 deg came from the pose **read back** at the next press.
  - The Rigify map says spine1-3 bend alike (`share_groups`, weight 300). K1 dropped that rule.
  - The torso controls could not take the uneven bend, and the fit spread it differently: read-back 9.2 deg past a stop on shin_back. Positions still matched within 0.3 mm.
- Fix: the share rule is a level right below the pins, 10 × the drag, as in the old solver (`RK_SHARE`).
  - Read-back excess: 4 pulls worse → 0.
  - The battery cases T02 / T06 / T07 now run the old solver because of the gate (finding 6).
- Cost: on Rigify the chest moves with the spine (the onset criterion of 2 mm then counts every group at step 0 on the animator's example). Without the rule: pops 19/1, but the read-back gets worse in 4 pulls (up to 6.2 deg) and the miss in 3.

### Finding 5: cost

Serial runs on a quiet machine, wall time per `PuppetStaged.solve` call (all calls of the 16 pulls):

| rig | OFF mean / p95 / max | builder mean / p95 / max | review mean / p95 / max | one level-solve call (≈) |
|---|---|---|---|---|
| plain | 6.9 / 12.9 / 37 ms | 14.4 / 45 / 57 | 13.8 / 55 / 63 | builder 30, review 37 ms |
| Rigify | 8.2 / 16.0 / 73 | 26.1 / 66 / 109 | 30.0 / 123 / 184 | builder 47, review 80 ms |

- At most 24 iterations per call (`RK_CALL_MAX=2`).
  - 12 per call made two-event calls short of iterations, and the catch-up popped (pops 18/3 → 11/7).
  - No cap made a feedback loop: a slower call merges more mouse events and gets more iterations.
- With the simulated clock the review merges more mouse events than K1 (Rigify thigh pulls 113-118 solved steps vs 136-141). That is why the per-step metrics above are also given per 10 mm.
- The orientation rows are precomputed per joint list, and the pin projection runs only above 0.3 mm.

### Finding 6: ordinary drags (`solve_priority.py:134-160`; `handson\code\solver\solve_puppet.py:1153-1176`)

- K1 ran on any limb drag the limb could not finish. That included the Rigify head (its neck is outside the trunk groups): T12 missed the mouse by 45 mm at release instead of 6.5.
- The gate now requires all four:
  - an arm or a leg;
  - a limb joint at least halfway into the comfort zone of a stop;
  - the mouse within the limb's length (not an over-reach);
  - the limb alone missing by under 25 mm.
- Once taken, the level solve keeps the drag. It starts from the pose the old solver showed.

| Battery, setting ON | builder K1 | review RK1 |
|---|---|---|
| drags changed | 100 of 168 | 18 of 168 |
| level solve ran (better / worse) | n/a | 13 drags: pops 4/4, slip 5/0, miss at release 1/0, limit 0/0 |
| inherited a different start pose | n/a | 5 drags; one has new pops (plain T09 B drag 2: six 4-5 deg hand turns of 1-2 mm) |
| bit-identical drags | 68 | 150 |
| pops better / worse | 24 / 38 | (as above) |
| pin slip better / worse | 15 / 7 | (as above) |
| limit excess better / worse | 1 / 5 | (as above) |

The worst of the 13 level-solve drags:
- Rigify T05 A drag 1: a 47 mm thigh jump on a 2 mm mouse step;
- Rigify T09 B drag 3: 46 mm while lagging (OFF 31).

### Finding 7: launcher (`v6_5_window\launch_user_window.ps1:79-80`)

- With `PUPPET_TUNING=1` the solver reads **every** `PUPPET_*` variable. The launcher sets `PUPPET_CHEST_HOLD_W=0.01`.
  - The normal window ignores it, because it has no `PUPPET_TUNING`.
  - `-Graceful` and the builder's `launch_priority_window.ps1` pass it on, so they also change the chest hold.
- `-Priority` hides every `PUPPET_*` tuning variable from the window except `PUPPET_TUNING=1` and `PUPPET_PRIORITY=1`, and restores the console afterwards.
- Checked with a stubbed `Start-Process`, without starting anything (`review\scripts\launcher_envtest.ps1`):
  - the window got only `TUNING`, `PRIORITY` and `BFA_EXE`;
  - the console's `CHEST_HOLD_W=0.5`, `PRI_ITERS=99` and `GRACEFUL=1` came back unchanged;
  - without `-Priority` the window gets `CHEST_HOLD_W=0.01` as before.
- A headless run with `PUPPET_TUNING=1` alone gives 0 boolean differences.

### Finding 8: the review's order rule

- `sum2.metrics` counts equal onsets as ordered. OFF starts all groups in the same step, so it passes on every leg pull.
- Any real stagger with the spine one step before the hip joints fails. That is a measuring artefact (finding 1 of task 1).
- The strict rule (each group later) is 1/1 for RK1 (builder 2/1).
- I would replace the rule with displacement at fixed mouse travel. That is the measure the animator's example uses above.

### Task 4: port to C++ / Eigen (the native-solver step 1 source `puppet_solver.hpp` has fk, Jacobian, apply, clamp, prior and share rows already)

| piece | what C++ needs | estimate |
|---|---|---|
| `hier()` | **one Cholesky of the normal equations** `(Σ J_kᵀJ_k/λ_k² + I) y = Σ J_kᵀe_k/λ_k²` on the free columns. Same numbers (7e-9). nd 60-160, so about 0.1-0.3 ms; up to 3 per iteration (active set) | |
| pin projection | one LDLT of the pin rows (6-18) | < 20 µs |
| rate budget, gate, exit, caps | scalars and per-joint clamps; the budget lives in the drag's warm state | |
| share level | the existing share rows | |
| level-solve call | | Python 37 / 80 ms; with the measured 16-19× inner-solve speed-up **about 2-2.3 ms plain, 4-5 ms Rigify per call, p95 Rigify about 6.5-7.7 ms**. **Estimate, not measured.** It fits a 16 ms frame. |

**Would a true hierarchical QP / lexicographic solve remove what is left?**
- Pins and stops: yes, by construction. RK1 already gets that with the projection and the clamp.
- The graceful order: no, by itself. A strict hierarchy makes the hips do everything until their comfort limit and then hands over with a kink. The order the animator liked is the rate (finding 3).
- To make it independent of the iteration count, model it explicitly: a per-level rate limit per mm of mouse, or a damping that is a function of mouse travel.
- The late "tips over as one piece" and the foot swing at take-over are modelling questions (support model, how the lower leg hangs), not solver questions.

## 📦 Hands-on package (`handson\`; published here as `code\solver\*.py`, `launch_user_window.ps1` and `SHA256.txt`)

Copy into a **copy** of `v6_5_window`:
- `handson\code\solver\solve_puppet.py` → `code\solver\solve_puppet.py`
- `handson\code\solver\solve_priority.py` → `code\solver\` (new)
- `handson\launch_user_window.ps1` → replaces the launcher

v6.5's solver is the same file as v6.4's (sha256 `92848a77…` for both). Hashes are in `handson\SHA256.txt`.

**Launch:** `.\launch_user_window.ps1 -Rig rigify -Priority`, or `-Rig plain -Priority`.
- `-DryRun` prints a "priority: ON" line.
- `-Priority -Graceful` and `-Priority -Native 1` stop with a message, and so does a missing `solve_priority.py`.

**Proof of "unset = v6.5":**
- **Static:** with `PUPPET_PRIORITY` unset, every RK1 / K1 hunk sits behind `PRIORITY` or `chain_ok_k1 = bool(PRIORITY and ...)`.
- **Deterministic:** battery 4536 / 4536 arrays, and 32 / 32 pulls.
- **`tests_headless.py`** (copy of `run_hl.sh`, scratch copies in `review\scratch\`; `review\out\headless_final.txt`):

  | Run | Boolean / string differences |
  |---|---|
  | plain, files dropped, setting unset, against `rv65p_final_*` | 0 |
  | Rigify, same | 0, plus 2 wall-clock pending flags |
  | pristine v6.5 copy, against `rv65p_final_*` (control) | 0 (Rigify: plus 3 pending flags) |

  The numeric differences (flick series, erratic jumps) are equally large in the pristine control: this test runs on the wall clock.

**With the setting ON** (`PUPPET_TUNING=1 PUPPET_PRIORITY=1`, same files):
- 0 boolean differences (Rigify: 2 pending flags flip back).
- Numbers that changed beyond the control's noise:
  - `14_erratic_300` worst jump: Rigify 526 → 70 mm and 465 → 84 mm (hips pinned); plain 200 → 80 mm and 269 → 88 mm.
  - `2_pins_across_three_drags` hand miss: Rigify 4.7 → 0.45 mm.
  - `settle_ticks_at_end` 0 → 3-4. The body finishes catching up after the mouse stops.
  - `17` fade: 2-6 more calls until faded.

## 🧪 Not tested

- A real window: real clock, real event timing, how it feels. Python cost on Rigify (p95 123 ms) will be felt.
- Rigs other than plain and Rigify (Mixamo, CloudRig, ARP, tentacle, quadruped).
- The grab-point (Ctrl / Alt skin) path through the level solve, and `-Native shadow` together with `-Priority`.
- Parameter robustness beyond the sweeps in `review\out\rk_*`. Single settings moved pull counts by ±5.
- The C++ cost is an estimate from the Python numbers, not a build.
