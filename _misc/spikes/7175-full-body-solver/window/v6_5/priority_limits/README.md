# Priority solver experiment for limits that give way gradually (K1 and its review RK1), window v6.5 (tracker task #7175)

Research prototype in Python, not a Bforartists feature. This is part B of the folder [`../README.md`](../README.md) (window v6.5); the window itself is part A. It is **an experiment behind a switch, not a default**: `-Priority` in the launcher, and with the switch unset the tool is bit-identical to window v6.5. The builder's report is [`REPORT.md`](REPORT.md) (with a marked note on top); the independent review is [`review/REVIEW.md`](review/REVIEW.md).

Three levels: [1. Overview](#1-overview), [2. For artists](#2-for-artists), [3. Technical details](#3-technical-details).

**State.** Headless measurements (Bforartists 5.3.0 (Blender 5.4.0 Alpha core), background mode, copies of the rigs, a simulated clock) **and a hands-on in a real window on 2026-12-11** ([2.2](#22-hands-on-in-a-real-window-2026-12-11)). The hands-on found one open fault (on Rigify, a thigh pulled directly past its limit stops there, and the whole body with it), a noticeable delay on Rigify, and overall a more stable and predictable feel.

## 1. Overview

**The problem.** The animator wants a limb that is pulled past the stop of a joint to give way gradually: first the hips, then the spine, the chest, the shoulders and the arms, each a little later, instead of the whole body following the mouse as one piece from the first millimetre past the limit. Seven earlier weighted designs (the builder's and the review's, in the window v6.3 review) all failed: in one weighted sum the cheapest answer past a limit is sliding the whole body, and re-weighting does not change that.

**The experiment.** `solver/solve_priority.py` replaces the one weighted sum by a stack of levels, in this order: **pins**, **the drag** (the dragged point stays on the mouse), **"the body stays put"**, hop by hop along the skeleton from the part the limb hangs from (far hops first: head and hands hold best, the hips give first), and last **the posture** (every joint back toward the pose at the press). Each joint has a cost of being used: it grows from the centre out, it grows when a trunk joint leaves its comfortable range, the dragged limb's own joints get a **comfort zone in the last 30 % of the range in front of a stop**, and sliding the whole body (root translation) costs much more than tilting it. It is switched on only for a drag that really is a limb drag that has met a stop; every other drag runs the old code unchanged.

**What it honestly is.** The levels are **geometrically spaced weights in one least-squares solve**, not a lexicographic (strictly hierarchical) solve. The pins are projected back exactly after every step (a review fix; before it pins slipped up to 5.8 mm). The graceful order lives mostly in the 12 iterations per call, which the review turned into a rate budget per 10 mm of mouse travel.

**Verdict.** The builder's version (K1) was better than the old behaviour on onset, per-step maxima and reach, but worse on pops and pin slip, and it changed 100 of 168 ordinary drags: not safe. The review's fixes (RK1) meet the acceptance rules on pin slip, limit excess and (nearly) pops, and change 18 of 168 ordinary drags. **The one rule not met is the review's onset-order rule** (0 pulls better, 5 worse), a rule the review says is partly a measuring artefact (it counts "everything starts together" as correct). Recommendation of the review: hands-on as an experiment, not the default. The hands-on followed.

**Cost.** In Python a call past the limit takes about **37 ms on the plain rig and 80 ms on Rigify** (the review's estimate; the p95 of all solve calls of the pulls is 55 / 123 ms). The C++ estimate (not measured) is about 2 to 2.3 ms plain and 4 to 5 ms Rigify per call.

This is research only: a Python prototype and its record, nothing outside `_misc/spikes/7175-full-body-solver/` is touched.

## 2. For artists

### 2.1 What a pull does now (with `-Priority`; the review's text and tables, headless)

- **Thigh pulled out, nothing pinned (Rigify), the example the task named.** Old behaviour: past the stop every body part moves about 97 mm in the first 10 mouse steps and all 7 groups start in the same step. Now: after the same 10 steps the hips have moved 38 mm, the spine 53 and the chest 37; the head 12 mm, the shoulders 9 and the arms 7. For the first 20 mouse steps the head moves at most 1.2 mm per 10 mm of mouse (old: 9.4) and the knee stays on the mouse (6 mm at the end, old: 38). Later, the more you pull, the more the whole body leans after the leg, smoothly. (These figures are in the review's text; the per-step raw files are not in this folder. The table below has the per-pull maxima from the review's final tables.)
- **Elbow pulled forward, both feet pinned (Rigify).** The head's worst step is 10 mm per 10 mm of mouse (old 110 mm). The shoulders go first, then the chest, the spine and the hips (onsets after 2 / 7 / 9 / 12 steps).
- **Arm pulls on the plain rig.** The worst head or hand step is 3 to 21 mm per 10 mm (old 10 to 117).
- **Pinned feet stay pinned:** on the leg and arm pulls the worst slip is 0.29 mm (Rigify elbow up; the review's text gives 0.27, the elbow-forward value), against up to 0.66 mm for the old behaviour itself on Rigify (`review/out/table_final.md`). The spine pulls, where the new solve never takes over, keep the old behaviour's 3.42 and 5.45 mm.
- **A drag that never reaches a stop is exactly the old tool** (ordinary reaching, over-reaching an arm, head and spine drags, hands with pinned elbows that stay in range). The new solve takes over only for an arm or a leg, with a limb joint at least halfway into the comfort zone of a stop, with the mouse within the limb's length, and while the limb alone misses by under 25 mm.

![Rigify, thigh pulled out, nothing pinned: how far each body group has moved, old behaviour, builder's version and review's version; below, movement per 10 mm of mouse](review/pictures/rk_rigify_thigh_out_free.png)

![Rigify, elbow pulled forward, feet pinned: head 110 mm per step in the old behaviour, 10 after the review](review/pictures/rk_rigify_elbow_fwd.png)

*Plots made from the measured steps (`review/scripts/rk_plot3.py`). Columns: old behaviour / builder's K1 / review's RK1.*

### 2.2 Hands-on in a real window, 2026-12-11

The experiment was tried by hand in a copy of the v6.5 window files.

1. On the Rigify rig, **the thigh pulled directly past its limit: the thigh stopped at the limit and the whole body stopped there.** Shin and ankle pulls were fine. An **open fault**.
2. The elbow pull with the feet pinned behaved as intended. **The delay was noticeable, about 80 ms or worse at times on Rigify, and annoying.**
3. Ordinary posing felt all right.

Overall it felt more stable and predictable.

**Requests from the hands-on.** Keep the earlier whole-body following available as well, as **one strength setting between the two behaviours** in the puppet settings, default half way, adjustable with the scroll wheel during a drag. **Performance is the main worry.** Neither request is built.

### 2.3 What will still look wrong (the review's list)

- **Rigify, after a long pull (25 or more steps past the stop):** the body tips over as one piece; the head then travels up to 15 mm per 10 mm of mouse on the free thigh pull (old 12) and up to 30 on arm pulls (old 44). It is smooth, but fast.
- **Rigify chest:** the chest bends together with the spine rather than after it (the rig's own rule bends spine1 to 3 alike). On the plain rig the chest waits.
- **When it takes over:** the lower part of the limb (shin and foot of a dragged knee) swings into a hanging pose over 4 to 5 mouse steps; you may see the foot drift.
- **Fast flicks:** the body trails behind the mouse and catches up only while it is still behind (the intended "trailing body").
- **Slower in Python:** see the cost table; a heavier drag on Rigify.
- **Pinned feet with the other leg pulled (Rigify):** the old solver leaves the knee 500 to 900 mm behind the mouse. Now the knee follows, so the body moves a lot (head up to 8 to 17 mm per 10 mm). That is the price of following.
- **Rigify, shin pulled back with the other foot pinned:** nothing changes. The stop is reached when the old solver is already far behind, so the new solve does not take over (review finding 1c).
- **A thigh pulled directly past its limit on Rigify stopped there, with the whole body, in the hands-on** (2.2). The cause was not investigated. An unverified guess, not a finding: the take-over gate (review finding 6) may not let the level solve take over for this drag.

### 2.4 What to try

Launch with `-Priority` (3.1), then: 1. Rigify: pull a thigh out with nothing pinned, slowly, past the stop, then keep pulling; watch whether the hips go first. 2. Pin both feet and pull the elbow forward, then up; the head should stay calm. 3. Pull an arm past its stop, then come back inside the reach; the body should come home without a jump. 4. Compare with the same drags without `-Priority`.

## 3. Technical details

### 3.1 Files and how to run it

| Path | Content |
|---|---|
| `REPORT.md` | the builder's report (K1), with a marked note on top |
| `review/REVIEW.md` | the independent review (RK1: fixes, acceptance, cost, C++ estimate, hands-on package) |
| `code/solver/solve_priority.py`, `code/solver/solve_puppet.py` | the **final** files of the review's hands-on package (RK1). `solve_puppet.py` is the v6.4/v6.5 solver (`window/v6_3/code/solver/solve_puppet.py`, the same file window v6.4 runs on) plus the switch and the call, marked `K1` / `RK1`; `solve_priority.py` is new |
| `launch_user_window.ps1` | the window launcher with `-Priority` (hands-on copy). The native paths are required parameters, as in v6.4's published launcher |
| `SHA256.txt` | sha256 of the three hands-on files as they ran and of the v6.5 originals they replace. The published copies differ from those files only by the edits in [`../EDITS.md`](../EDITS.md) (folder names in comments, the native paths of the launcher), so their hashes do not match |
| `builder_k1/solver/` | the builder's K1 versions of the two solver files (the "builder" column of the tables) |
| `out/table_pulls.md`, `out/table_battery.md` | the builder's per-pull table and ordinary-battery table |
| `review/out/table_final.md` | **per pull, old behaviour / builder / review**, 32 pulls (the 24 scored pulls plus 3 spine pulls and `shin_out` per rig) |
| `review/out/score_final.txt` | the review's scores (the table in 3.2 is made from it) |
| `review/out/battery_final.txt` | the ordinary battery T01 to T17 with the setting ON, per changed drag |
| `review/out/headless_final.txt` | `tests_headless.py` comparisons with the setting unset and ON |
| `scripts/`, `review/scripts/` | the builder's and the review's harness (`rp63.py` pull harness with a simulated clock, `scen5.py`, `k_score.py`, `acc.py` acceptance, `permm.py` per 10 mm, `rk_bat.py`, plot scripts, `launcher_envtest.ps1`) |
| `review/pictures/` | four plots (LFS): `rk_rigify_thigh_out_free`, `rk_rigify_elbow_fwd`, `rk_rigify_thigh_out`, `rk_plain_uarm_back` |

**To run it:** make a copy of window v6.5 (`../`), then copy `code/solver/solve_puppet.py` and `code/solver/solve_priority.py` over/into its `code/solver/`, and `launch_user_window.ps1` over its launcher. `.\launch_user_window.ps1 -Rig rigify -Priority` or `-Rig plain -Priority` (set `BFORARTISTS`, `PUPPET_WORK` and `PUPPET_RIGS` first, see `../README.md` 3.7). `-DryRun` prints a "priority (graceful limits, level solve): ON" line. `-Priority -Graceful` and `-Priority -Native 1` stop with a message, and so does a missing `solve_priority.py` (checked when publishing by dry runs of a copy with a stand-in executable; nothing was written). The window gets only `PUPPET_TUNING=1` and `PUPPET_PRIORITY=1` (all other `PUPPET_*` tuning variables of the console are hidden from it and restored afterwards, so the solver differs from the normal window only by the level solve). Without `-Priority` the launcher behaves as in v6.5.

### 3.2 Score against the old behaviour (24 pulls: 12 per rig)

The 24 pulls are the 16 per rig of the pull set without the 3 spine pulls and `shin_out` (as the v6.3 review's `agg2.py` filter does; the v6.3 review's text said 14 per rig). Every cell is better / worse than the old behaviour (`review/out/score_final.txt`; tolerances 3 mm for per-step maxima, 5 mm for the miss, 0 pops, pin slip worse if above 0.5 mm and by more than 0.05 mm, limit excess +0.5 degrees).

| metric | builder K1 | after the review RK1 |
|---|---|---|
| pin slip | 4 / **3** (up to 5.14 mm worse) | 5 / **0** (worst +0.06 mm) |
| pin slip, the second scorer (`k_score.py`, tolerance 0.1 mm) | 6 / 3 | 10 / 0 |
| limit excess, solver pose | 0 / 0 | 0 / 0 |
| limit excess, pose read back after the release (32 pulls; `table_final.md`, same +0.5 deg tolerance) | 1 / **4** (up to 9.2 deg) | 1 / **0** |
| pops | 12 / **10** | 18 / **2** |
| largest pop (old behaviour's worst: 319 mm) | 306 mm | 145 mm (the old behaviour's own pre-limit pop) |
| head, largest step per pull | 18 / 6 | 16 / 6 |
| hand, largest step per pull | 18 / 4 | 17 / 3 |
| foot, largest step per pull | 0 / 1 | 0 / 1 |
| head / hand per 10 mm of mouse | 17 / 5 and 19 / 3 | 17 / 4 and 19 / 3 |
| first 20 mouse steps after the limit, head / hand | 18 / 0 and 19 / 0 | 19 / 0 and 17 / 1 |
| first steps after the limit (`early`) | 16 / 0 | 11 / 1 |
| groups starting in the same step | 14 / 1 | 13 / 1 |
| order of onset, review rule | 0 / 4 | **0 / 5** |
| order of onset, strict rule (each group later) | 2 / 1 | 1 / 1 |
| miss at the end | 12 / 1 | 12 / 0 |
| largest head or hand step per 10 mm of mouse (old: 117 mm) | 125 mm | 30 mm |

Selected pulls (old behaviour / builder / review; `review/out/table_final.md` has all 32; "per 10 mm" is head, maximum):

| pull | head per 10 mm | hand per 10 mm | pops | miss at end (mm) | pin slip (mm) |
|---|---|---|---|---|---|
| Rigify thigh out, nothing pinned | 12 / 16 / 15 | 68 / 11 / 8 | 5 / 9 / 2 | 38 / 6 / 6 | 0.00 / 0.00 / 0.00 |
| Rigify elbow forward, feet pinned | 110 / 5 / 10 | 76 / 5 / 4 | 4 / 2 / 0 | 1 / 0 / 0 | 0.29 / 0.26 / 0.27 |
| Rigify thigh out, other foot pinned | 4 / 11 / 9 | 5 / 12 / 11 | 2 / 4 / 3 | 651 / 11 / 6 | 0.62 / 5.75 / 0.20 |
| Rigify upper arm back | 45 / 20 / 16 | 48 / 13 / 21 | 9 / 5 / 0 | 13 / 14 / 9 | 0.26 / 4.71 / 0.02 |
| Rigify shin back, other foot pinned | 12 / 34 / 12 | 14 / 125 / 14 | 2 / 1 / 2 | 912 / 278 / 912 | 0.64 / 3.39 / 0.64 |
| plain upper arm back | 117 / 3 / 16 | 66 / 4 / 4 | 3 / 4 / 2 | 2 / 0 / 0 | 0.01 / 0.01 / 0.01 |

The Rigify shin-back pull after the review is the old pull bit for bit: the take-over gate never opens there (finding 1c). The review's order rule counts "everything starts together" as correct order, so the old behaviour passes it on every leg pull; the review proposes measuring displacement at a fixed mouse travel instead (review finding 8).

**Ordinary battery T01 to T17** (84 drags per rig, plain and Rigify, `review/out/battery_final.txt`, `out/table_battery.md`): with the setting unset **4536 of 4536 arrays are identical** to the untouched v6.4 solver (2268 per rig), for the builder's code and for the review's code, and all 32 pulls equal the v6.3 review's numbers. With the setting ON the builder's K1 changed 100 of 168 drags (pops 24 better / 38 worse, pin slip 15 / 7, miss at release 24 / 6, limit excess 1 / 5); the review's RK1 changes **18 of 168** (150 bit-identical); the level solve ran in 13 of them (pops 4 better / 4 worse, slip 5 / 0, miss 1 / 0, limit 0 / 0) and 5 inherited a different start pose (one has new pops: plain T09 B drag 2). The worst of the 13: Rigify T05 A drag 1 (a 47 mm thigh jump on a 2 mm mouse step) and Rigify T09 B drag 3 (46 mm while lagging, old behaviour 31).

### 3.3 What the review fixed (RK1)

| Finding | Fault in K1 | Fix |
|---|---|---|
| 1 | **Pops.** (a) hand-over back to the limb-only pose with the trunk still bent: forearm flips of 306 to 320 mm; (b) taking over swung the part below the dragged joint (knee bent 17 deg in one step, 146 to 151 mm); (c) a late take-over when the old solver was already 132 mm behind pulled the spine 21 deg | (a) keep the drag until within 1 mm of the limb-only pose (`RK_EXIT_MM`); (b) cap of 0.06 rad per call on the dragged joint and below (`RK_JCAP_SUB`); (c) take over only while the limb alone misses by under 25 mm (`RK_ENTRY_MM`) |
| 2 | **Pin slip.** The pins were not level 0 in effect: the level stack is exactly one weighted least squares, the pin weight is 100 times the drag's, and the trust region, the final clamp and the backtracking bent the step without a correction | after a step that leaves a pin off by more than 0.3 mm, a Gauss-Newton projection on the hard pins (`RK_PINFIX`); the handed-out pose is projected to 0.02 mm |
| 3 | **Sawtooth.** The centre-out cost is a cost of moving per iteration; at the fixed point only the levels count. The graceful order lives in the 12 iterations per call, and every extra call at the same mouse point walked the body further | a budget of 12 iterations per 10 mm of mouse kept across calls (`RK_RATE`), nothing spent while the mouse is still, at most 24 per call; deterministic, no clock. A monotone merit with Levenberg-Marquardt damping converged but was worse (head 5 better / 18 worse) and was dropped |
| 4 | **Limit excess after read-back.** K1 dropped the rig's "spine1 to 3 bend alike" rule | the share rule is a level right below the pins (`RK_SHARE`). Cost: on Rigify the chest then moves with the spine |
| 6 | K1 ran on any limb drag the limb could not finish, including the Rigify head (T12 missed the mouse by 45 mm at release instead of 6.5) | the gate: an arm or a leg, a limb joint at least halfway into a comfort zone, the mouse within the limb's length, the limb alone missing by under 25 mm |
| 7 | With `PUPPET_TUNING=1` the solver reads every `PUPPET_*` variable, including the launcher's `PUPPET_CHEST_HOLD_W` | `-Priority` hides all other tuning variables from the window |

Not fixed: the late "tips over as one piece" and the foot swing at take-over (modelling questions: a support model, how the lower leg hangs), the missing swivel term of the old inner solver (the likely cause of the Rigify late-phase noise in K1), convergence of the weakest levels in 12 iterations.

### 3.4 Formulation (from the builder's report; details in `REPORT.md`)

Unknowns are the root translation and the joint rotations. Per Gauss-Newton iteration the tasks are stacked in levels and solved from the strongest to the weakest in scaled variables, by the recursion `G = J N J^T + lam^2 I; y += N J^T G^-1 (e - J y); N -= N J^T G^-1 J N`, which is the minimiser of `sum_k |J_k y - e_k|^2 / lam_k^2 + |y|^2` with `lam_k` growing level by level (a weight of one level against the next of 1.7). The review checked that this is exactly one weighted least squares (against one normal-equation solve on 50 random stacks: 7e-9). The builder first tried an exact null-space projection; the weak levels leaked 10 to 30 % into the strong ones and the first runs diverged. **This is the honest limit of the design: a weighted sum with a different shape, not a lexicographic solve.** The exact variant would need a rank decision, which is discontinuous at singularities. Every hunk in `solve_puppet.py` and every line of `solve_priority.py` is tagged `K1` (builder) or `RK1` (review).

### 3.5 Cost

Wall time per `PuppetStaged.solve` call, serial runs on a quiet machine, all calls of the 16 pulls (review finding 5):

| rig | old behaviour mean / p95 / max | builder mean / p95 / max | review mean / p95 / max | one call past the limit, builder / review (approximate, the review's figure) |
|---|---|---|---|---|
| plain | 6.9 / 12.9 / 37 ms | 14.4 / 45 / 57 ms | 13.8 / 55 / 63 ms | 30 / 37 ms |
| Rigify | 8.2 / 16.0 / 73 ms | 26.1 / 66 / 109 ms | 30.0 / 123 / 184 ms | 47 / 80 ms |

(The builder's report, run earlier, gives 14.1 and 25.6 ms means for the builder's version; the review's table is the later and more careful serial run.) At most 24 iterations per call (`RK_CALL_MAX=2`). **C++ estimate, not measured:** the level solve reduces to one Cholesky of the normal equations on the free columns (60 to 160 columns, about 0.1 to 0.3 ms, up to 3 per iteration for the active set); with the measured 16 to 19 times speed-up of the C++ inner solve the review estimates **about 2 to 2.3 ms plain and 4 to 5 ms Rigify per call, p95 on Rigify about 6.5 to 7.7 ms**, which would fit a 16 ms frame. A true hierarchical QP would remove pins and stops by construction (the projection and clamp already get that) but not the graceful order, which lives in the rate; a strict hierarchy would make the hips do everything until their comfort limit and then hand over with a kink. Python is not fast enough for a 16 ms event budget on Rigify; the hands-on found the delay annoying.

### 3.6 Regression with the setting unset

`tests_headless.py` (`review/out/headless_final.txt`), against the final run of v6.5 (`rv65p_final_*`, part A):

| Run | boolean / string differences |
|---|---|
| plain, the review's files copied in, setting unset | 0 |
| Rigify, same | 0, plus 2 wall-clock "pending" flags |
| pristine v6.5 copy (control) | plain 0; Rigify 0 plus 3 pending flags |
| setting ON against unset | 0 (Rigify: the 2 pending flags flip back) |

Numeric differences (flick series, erratic jumps) are equally large in the pristine control: this test runs on the wall clock. Numbers that changed beyond the control's noise with the setting ON: the worst jump of `14_erratic_300` (Rigify 526 to 70 mm and 465 to 84 mm with the hips pinned; plain 200 to 80 mm and 269 to 88 mm), the hand miss of `2_pins_across_three_drags` (Rigify 4.7 to 0.45 mm), `settle_ticks_at_end` 0 to 3 or 4 (the body finishes catching up after the mouse stops), and 2 to 6 more calls until a fade has finished in test 17.

### 3.7 Not tested

- Anything beyond the one hands-on session: the real clock, event timing, the feel with other rigs. The hands-on found the delay on Rigify noticeable (2.2).
- Rigs other than plain and Rigify (Mixamo, CloudRig, Auto-Rig, tentacle, quadruped): not run. Non-limb drags and rigs without limbs fall back to the old solver by the eligibility test.
- The grab-point path (Ctrl and Alt skin drag) through the level solve: written, never run. `-Native shadow` together with `-Priority`.
- Parameter robustness: single settings moved pull counts by plus or minus 5 to 10; the final defaults were chosen on principles from the first sweeps, not by maximising the score.
- The C++ cost is an estimate from the Python numbers, not a build.
