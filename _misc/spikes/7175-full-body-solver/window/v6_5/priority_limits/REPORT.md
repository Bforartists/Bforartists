# K1: graceful limits with a prioritised (level based) solve: research spike report

> **Note added when publishing.** The text below is the builder's report on the first version (K1), written before the independent review ([`review/REVIEW.md`](review/REVIEW.md)). The review found K1 not safe (pin slip up to 5.8 mm, pops, a wandering body on still frames, 100 of 168 ordinary drags changed) and fixed it (RK1); the files in `code/solver/` are the review's final files, the builder's K1 files are in `builder_k1/solver/`. The numbers below are K1's; the "builder" column of the tables in [`README.md`](README.md) equals them, and the "review" column is RK1. The sentence "the setting should stay OFF" stands; it is an experiment. The builder's text names files that are not published here: `pictures\k_<rig>_<pull>.png` (32 plots; the review's plots are in `review/pictures/`), the sweeps `out\a*` to `out\i*`, `orig_code\`, `launch_priority_window.ps1` (the hands-on launcher `launch_user_window.ps1` replaces it). Hands-on in a real window happened on 2026-12-11 with the review's package: see `README.md` 2.2.

Folder: `window/v6_5/priority_limits/` (code, scripts, out, pictures). Headless only (`bforartists.exe -b --factory-startup -t 1` on copies of the rigs).

## Overview

**What.** A new solve path, `solver\solve_priority.py`, switched on by `PUPPET_PRIORITY=1` (with `PUPPET_TUNING=1`, like `-Graceful`). When the dragged joint belongs to a limb and the limb alone can no longer follow the mouse, the trunk is no longer one weighted sum. It is a stack of levels: pins, then the drag, then "the body stays put" with the far parts (head, hands) holding best and the hips giving first, then the posture prior. The cost of using a joint grows centre-out, grows when a trunk joint leaves its comfortable range, and grows in the last part of a limb joint's range in front of its stop. Root translation costs much more than a tilt.

**Why.** The review showed that in the old sum the cheapest answer past a limit is sliding the whole body, and that seven re-weightings could not change that.

**Verdict: NOT MET on the strict criteria, a real step forward on the animator's example.** With the setting OFF the result is bit-identical to today (T01-T17 battery 2268 of 2268 arrays identical on plain and Rigify, and all 32 pulls identical to the review's numbers). With it ON:
- The animator's example (Rigify, thigh out, nothing pinned) now starts hips, spine and chest at the limit, the legs 2 steps later, neck / head and shoulders 6 steps later and the far arm 19 steps later, and the head moves 0.0-0.8 mm per 10 mm of mouse for the first 20 steps, where OFF moves it 12 mm in the first step. The dragged point stays on the mouse (miss 0-6 mm instead of 0.7 growing to 38 mm).
- On the pull set it is better on onset (same-step starts 14 better / 1 worse), on the per-step maxima (head 18/6, hand 18/4), on the first steps after the limit (16/0) and on reach (miss 12/1).
- It is **not** clean: pops are worse in 10 of 24 pulls (better in 12), pin slip is worse in 3 (better in 6), the miss is worse in 1, and on the Rigify rig the late phase of a long pull is jittery (head 20-125 mm per step in the worst cases). The reviewer's rule "no worse pull on pops, pin slip and reach" is therefore **not satisfied**. The setting should stay OFF.

## For the animator (what a pull does now)

Pictures: `pictures\k_<rig>_<pull>.png`, 32 files. Top row: how far each body group has moved from the press (left OFF, right ON); bottom row: per mouse step (10 mm each) movement of the head and the free hand / foot.

- **Thigh pulled out, nothing pinned, Rigify** (`pictures\k_rigify_thigh_out_free.png`). OFF: past the limit all seven groups start in the same step and follow the mouse 1:1 (9-10 mm per 10 mm). ON: hips, spine and chest start at the limit (3-5 mm per step for the hips and spine, under 1 mm for the chest), neck / head and shoulders follow 6 steps later, the far arm 19 steps later, and the hand and head stay within 1 mm per step for about 20 steps. Later the body is carried along and, on Rigify, the per-step movement of the head becomes uneven (0-20 mm, a sawtooth), which is the main thing that still looks wrong.
- **Elbow pulled forward, both feet pinned, Rigify** (`pictures\k_rigify_elbow_fwd.png`). OFF: the head jumps up to 110 mm in one step. ON: the largest head step is 9 mm. The shoulders and arm side move first, the chest next, the spine later, the hips last (a few mm).
- **Plain rig**: every arm pull has its largest head / hand step at 1-9 mm instead of 10-117 mm, with the miss at the end 0 mm instead of 1-2 mm. Leg pulls: head 1-12 mm instead of 10-24 mm; with the other foot pinned the miss at the end is 1-2 mm instead of 75-78 mm (the OFF solver leaves the knee 75 mm behind the mouse).
- **Spine pulls** are not touched (identical to OFF, a trunk joint is not a limb).
- **Pins** hold within 0.5 mm on 20 of 24 pulls (OFF: 19 of 24; OFF itself slips 0.6-0.7 mm on the Rigify pinned-foot pulls), see the table; three Rigify pulls slip 3-6 mm in ON.
- **Rigify, feet pinned, leg pulled** (thigh out / forward / back, shin back / out): OFF leaves the knee 250-910 mm behind the mouse because the pinned body cannot give. ON follows (miss 11-278 mm), so the head moves 14-42 mm per step instead of 3-7 mm: the review's tolerance counts that as worse per-step maxima, although OFF only looks calm because it does not follow.

## Technical details

### Formulation (plain text; every hunk is tagged `K1`)

Unknowns x = (root translation, joint rotations as in `PuppetSolver._jac / _apply`). Per Gauss-Newton iteration, tasks (J_k, e_k) are stacked in levels and solved from the strongest to the weakest in scaled variables y with x = M^(-1/2) y (M diagonal, the cost of using each column):

    level 0  pins:   J_p x = e_p (position pins also along a bone, orientation pins, fading pins scaled by sqrt(scale)); damping lam = 0.0005
    level 1  drag:   J_d x = e_d (e_d cut to the solver's drag_clamp, grab point supported); lam = 0.005
    level 2  orientation of the dragged joint (foot keeps its turn); lam = 0.03
    level 3.. one level per hop along the skeleton from the part the limb hangs from, far hops first
             rows: position springs of the free parts (mass weights, carried springs of the shin / foot as the weakest level) + orientation hold of the pelvis
             lam_r = 0.03 * 1.3^(rank+1)  (the weight of a level against the next is 1.7x)
    last     J = I: every joint back toward the press pose, y-target sqrt(m) * (press - now), cut to 0.4; lam = 1.5

    recursion for a level (J, e, lam):  G = J N J^T + lam^2 I;  y += N J^T G^-1 (e - J y);  N -= N J^T G^-1 J N     (N starts as the free columns)
    which is the minimiser of  sum_k |J_k y - e_k|^2 / lam_k^2 + |y|^2  with lam_k growing level by level.

Metric (the cost of using a column):
- body joints: m = G_HOP^hops(j) * (1 + (phi_j / 0.45)^4), phi_j = deviation from the press pose (centre-out stiffness plus a comfort range);
- joints of the dragged limb: m = 1 + 10..30 * depth^2, depth = 0 outside, 1 at the stop, in the last 30 % of the range in front of the stop, never starting behind the press pose (otherwise the load jumps from limb to trunk at the first step);
- root translation: M_T = 40 times a tilt (scaled so 0.35 body heights count as 1 rad);
- trunk columns and root are faded in with the staged solver's activation a0 (compliance linear in a0), so inside the reach of the limb the trunk is frozen as today.

Per iteration: hard stops by the existing `_clampw` with an active set (clamped joints are frozen and the stack is solved again, 3 passes); a trust region per joint (at most 0.3 rad per call) and per root (0.25 body heights); a merit = 1000 * worst pin miss + drag miss, the step is halved up to 3 times while the merit gets worse; 12 iterations, no early stop.

Where it is called: `PuppetStaged.solve`, in the branch where `a0 > 0.003` (the limb alone misses by more than 0.5 tolerances), when the dragged joint is a limb joint below the limb root and not a trunk joint. The limb-only solve X, its shortfall s0 and the ramp a0 are the same as today. Everything before the limit, and every trunk drag, runs the old code unchanged.

Parameters (env `PUPPET_PRI_*`, defaults in `solve_priority.py`): ITERS 12, G_HOP 2.5, M_T 40, PHI_C 0.45, ZONE 0.30, ZONE_K 30, LAM_PIN 0.0005, LAM_DRAG 0.005, LAM_HOLD 0.03, LAM_STEP 1.3, LAM_PRIOR 1.5, E_LVL 0.15, E_PRIOR 0.4, MERIT_W 1000, BACKTRACK 3, JCAP 0.3, RCAP 0.25.

C++ / Eigen port notes (per piece):
- level recursion: one small LDLT (rows <= 30) and a rank-m downdate of the symmetric N per level, fixed 12 iterations, about 11 levels, nd about 60-160 columns, all dense with fixed sizes per rig;
- Jacobians: reuse `_jac` and the orientation rows (identity for ball joints, hinge axis);
- metric and zone depth: element-wise clamps per joint, no branching on the rig;
- merit / backtracking and the per-joint trust region: scalar loops;
- active set for the stops: the existing clamp, then column freezing.

### What was tried first and failed (so the next person does not repeat it)

1. Exact null-space projection (damping applied to J N N J^T, N kept as an idempotent projector): the weak levels leaked 10-30 % into the strong ones and a damped inverse of a projector amplifies by up to 1 / (2 lam); the first runs diverged (hundreds of mm). Replaced by the recursive-least-squares form above, which is exactly a weighted sum with geometrically separated weights. **This is the honest limit of the design: it is a weighted sum with a different shape (levels by hops, drag above the holds, pins far above the drag, state dependent cost per joint), not a lexicographic solve.** The exact variant would need a rank decision, which is discontinuous at singularities.
2. Comfort growth on every joint: the limb joints, which swing 100+ degrees by design, became expensive and the body slid along with the mouse from the first mm (plain rig: all groups started in the same step before the limit). Fixed by giving the dragged limb only its stop zone.
3. A stop when the merit gain falls below 0.2-3 mm: no better, scores fell. Left in the file, default off.
4. A fixed damping on the levels, then a damping floor: both amplified weak directions.

### Score against OFF, per metric (24 pulls: 12 per rig; the spine pulls and the `shin_out` pulls are excluded as in the review's `agg2.py` filter, which the review's text counted as 28; tolerances 3 mm per-step maxima, 5 mm miss, 0 pops, 0.1 mm slip)

Each cell is better / worse than OFF.

| set | same-step start | order (review's rule) | order (strict, each onset later) | head step | hand step | foot step | pops | final miss | pin slip | first 8 steps after limit | smoothness (largest rise of the head step) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| both rigs (24) | 14 / 1 | 0 / 4 | 2 / 1 | 18 / 6 | 18 / 4 | 0 / 1 | 12 / 10 | 12 / 1 | 6 / 3 | 16 / 0 | 17 / 6 |
| plain (12) | 6 / 0 | 0 / 3 | 1 / 1 | 12 / 0 | 12 / 0 | 0 / 0 | 7 / 4 | 5 / 0 | 4 / 0 | 8 / 0 | 12 / 0 |
| Rigify (12) | 8 / 1 | 0 / 1 | 1 / 0 | 6 / 6 | 6 / 4 | 0 / 1 | 5 / 6 | 7 / 1 | 2 / 3 | 8 / 0 | 5 / 6 |

Worst single per-step movement (head, hand or foot): plain 117 mm (OFF) -> 12 mm; Rigify 110 mm (OFF) -> 125 mm (shin back, feet pinned, hand of the other arm in the last steps of an unreachable pull; OFF there 18 mm).

Onset order: the review's ordered flag got worse in 4 pulls. For legs the group "hips" is measured by the hip joints' positions, which sit at the pivot of the pelvis, so a tilt moves the spine joints (above the pivot) before the hips by one step. For arms the rule's extra clause "neck/head not before the chest" fails because the neck starts with the shoulder. The strict rule (each onset a later step) is met in 2 more pulls and broken in 1. Onset on the Rigify animator's example (steps after the first): hips 0, spine 0, chest 0, legs 2, neck / head 6, shoulders 6, far arm 19; in OFF all 7 groups start in the same step.

Worse than OFF (as measured):
- pops: plain uarm_back 4 vs 3, uarm_fwd 3 vs 2, elbow_up 8 vs 7, elbow_back 7 vs 2; Rigify thigh_out_free 9 vs 5, thigh_out 4 vs 2, thigh_fwd 1 vs 0, thigh_back 1 vs 0, elbow_up 6 vs 1, elbow_back 4 vs 3. (A "pop" in the harness is a per-frame joint jump of more than 5 times the mouse movement, or more than 4 degrees for a mouse movement up to 10 mm; the ON solver turns joints more per mm of mouse while the body takes over.)
- pin slip: Rigify thigh_out 5.8 vs 0.6 mm, shin_back 3.4 vs 0.6, uarm_back 4.7 vs 0.3.
- miss at the end: Rigify uarm_fwd 34 vs 9 mm.
- head / hand per-step maxima: Rigify thigh_out 15 / 17 vs 4 / 5, thigh_fwd 14 vs 4, thigh_back 25 / 27 vs 3 / 5, shin_back 34 / 125 vs 21 / 18, uarm_up 23 / 41 vs 15 / 18.

Per pull (OFF -> ON):


**plain rig** (each cell: OFF -> ON)

| pull | groups starting in the same step | order ok (review / strict) | head max step | hand max step | foot max step | first 8 steps after limit (max) | pops | miss at end | pin slip |
|---|---|---|---|---|---|---|---|---|---|
| thigh_out_free | 7 -> 2 | y/n -> y/n | 10 -> 1 | 32 -> 0 | 9 -> 6 | 4 -> 1 | 0 -> 0 | 8 -> 0 | 0.00 -> 0.00 |
| thigh_out | 6 -> 1 | y/n -> n/n | 24 -> 12 | 10 -> 4 | 0 -> 0 | 2 -> 1 | 3 -> 1 | 75 -> 1 | 0.40 -> 0.01 |
| thigh_fwd | 6 -> 1 | y/n -> n/n | 13 -> 5 | 10 -> 2 | 0 -> 0 | 2 -> 2 | 3 -> 0 | 74 -> 1 | 0.42 -> 0.04 |
| thigh_back | 6 -> 1 | y/n -> n/n | 20 -> 7 | 9 -> 4 | 0 -> 0 | 2 -> 2 | 3 -> 1 | 78 -> 2 | 0.47 -> 0.06 |
| shin_back | 6 -> 1 | y/n -> y/y | 11 -> 2 | 18 -> 1 | 0 -> 0 | 12 -> 2 | 11 -> 7 | 3 -> 0 | 0.10 -> 0.02 |
| shin_fwd | 6 -> 3 | y/n -> y/n | 10 -> 2 | 10 -> 0 | 0 -> 0 | 10 -> 2 | 4 -> 2 | 25 -> 0 | 0.13 -> 0.01 |
| shin_out | 0 -> 0 | y/y -> y/y | 0 -> 0 | 0 -> 0 | 0 -> 0 | 0 -> 0 | 0 -> 0 | 1 -> 1 | 0.00 -> 0.00 |
| uarm_up | 1 -> 1 | n/y -> n/y | 83 -> 3 | 80 -> 5 | 0 -> 0 | 41 -> 5 | 2 -> 0 | 2 -> 0 | 0.01 -> 0.02 |
| uarm_back | 1 -> 1 | n/y -> n/y | 117 -> 5 | 66 -> 4 | 0 -> 0 | 12 -> 2 | 3 -> 4 | 2 -> 0 | 0.01 -> 0.01 |
| uarm_fwd | 1 -> 1 | n/y -> n/y | 91 -> 9 | 64 -> 6 | 0 -> 0 | 11 -> 5 | 2 -> 3 | 2 -> 0 | 0.01 -> 0.01 |
| elbow_fwd | 1 -> 1 | n/y -> n/y | 24 -> 2 | 22 -> 1 | 0 -> 0 | 5 -> 1 | 10 -> 4 | 1 -> 0 | 0.02 -> 0.03 |
| elbow_up | 1 -> 1 | n/y -> n/n | 10 -> 1 | 10 -> 0 | 0 -> 0 | 10 -> 1 | 7 -> 8 | 1 -> 0 | 0.00 -> 0.02 |
| elbow_back | 1 -> 1 | n/y -> n/y | 69 -> 3 | 68 -> 1 | 0 -> 0 | 1 -> 1 | 2 -> 7 | 0 -> 0 | 0.02 -> 0.02 |
| spine_fwd | 5 -> 5 | y/n -> y/n | 10 -> 10 | 10 -> 10 | 0 -> 0 | 10 -> 10 | 0 -> 0 | 17 -> 17 | 0.01 -> 0.01 |
| spine_back | 5 -> 5 | y/n -> y/n | 10 -> 10 | 10 -> 10 | 0 -> 0 | 10 -> 10 | 0 -> 0 | 18 -> 18 | 0.01 -> 0.01 |
| spine_side | 5 -> 5 | y/n -> y/n | 10 -> 10 | 10 -> 10 | 0 -> 0 | 10 -> 10 | 1 -> 1 | 17 -> 17 | 0.01 -> 0.01 |

**rigify rig** (each cell: OFF -> ON)

| pull | groups starting in the same step | order ok (review / strict) | head max step | hand max step | foot max step | first 8 steps after limit (max) | pops | miss at end | pin slip |
|---|---|---|---|---|---|---|---|---|---|
| thigh_out_free | 7 -> 3 | y/n -> y/n | 12 -> 20 | 68 -> 16 | 12 -> 20 | 9 -> 1 | 5 -> 9 | 38 -> 6 | 0.00 -> 0.00 |
| thigh_out | 4 -> 5 | y/n -> y/n | 4 -> 15 | 5 -> 17 | 0 -> 0 | 2 -> 1 | 2 -> 4 | 651 -> 11 | 0.62 -> 5.75 |
| thigh_fwd | 6 -> 2 | y/n -> y/n | 4 -> 14 | 6 -> 9 | 0 -> 0 | 2 -> 1 | 0 -> 1 | 481 -> 115 | 0.66 -> 0.48 |
| thigh_back | 6 -> 5 | y/n -> y/n | 3 -> 25 | 5 -> 27 | 0 -> 0 | 1 -> 0 | 0 -> 1 | 822 -> 126 | 0.64 -> 0.54 |
| shin_back | 6 -> 6 | y/n -> y/n | 21 -> 34 | 18 -> 125 | 0 -> 0 | 21 -> 3 | 2 -> 1 | 912 -> 278 | 0.64 -> 3.39 |
| shin_fwd | 6 -> 2 | y/n -> y/n | 29 -> 17 | 12 -> 11 | 0 -> 0 | 29 -> 0 | 2 -> 2 | 280 -> 19 | 0.64 -> 0.26 |
| shin_out | 6 -> 2 | y/n -> y/n | 7 -> 42 | 10 -> 63 | 0 -> 0 | 5 -> 1 | 0 -> 2 | 249 -> 23 | 0.54 -> 0.29 |
| uarm_up | 6 -> 5 | y/n -> y/n | 15 -> 23 | 18 -> 41 | 0 -> 0 | 9 -> 11 | 10 -> 5 | 15 -> 18 | 0.25 -> 0.30 |
| uarm_back | 6 -> 5 | y/n -> y/n | 45 -> 20 | 48 -> 15 | 0 -> 0 | 8 -> 4 | 9 -> 5 | 13 -> 14 | 0.26 -> 4.71 |
| uarm_fwd | 6 -> 5 | y/n -> y/n | 44 -> 29 | 37 -> 20 | 0 -> 0 | 8 -> 5 | 9 -> 0 | 9 -> 34 | 0.29 -> 0.25 |
| elbow_fwd | 6 -> 1 | y/n -> n/y | 110 -> 9 | 76 -> 6 | 0 -> 0 | 8 -> 3 | 4 -> 2 | 1 -> 0 | 0.29 -> 0.26 |
| elbow_up | 1 -> 1 | n/y -> n/y | 33 -> 2 | 33 -> 2 | 0 -> 0 | 5 -> 1 | 1 -> 6 | 13 -> 0 | 0.23 -> 0.28 |
| elbow_back | 1 -> 1 | n/y -> n/y | 39 -> 12 | 31 -> 10 | 0 -> 0 | 10 -> 5 | 3 -> 4 | 6 -> 3 | 0.26 -> 0.23 |
| spine_fwd | 5 -> 5 | y/n -> y/n | 10 -> 10 | 10 -> 10 | 0 -> 0 | 10 -> 10 | 0 -> 0 | 478 -> 478 | 0.91 -> 0.91 |
| spine_back | 5 -> 5 | y/n -> y/n | 35 -> 35 | 36 -> 36 | 0 -> 0 | 10 -> 10 | 0 -> 0 | 47 -> 47 | 3.42 -> 3.42 |
| spine_side | 5 -> 5 | y/n -> y/n | 87 -> 87 | 87 -> 87 | 0 -> 0 | 10 -> 10 | 0 -> 0 | 41 -> 41 | 5.45 -> 5.45 |


### Cost

Serial, quiet machine, real time of one `PuppetStaged.solve` call (all sub-steps of the 16 pulls, Python/numpy):

| | OFF mean / median / p95 / max | ON mean / median / p95 / max | whole pull set (all solve calls) |
|---|---|---|---|
| plain | 6.6 / 6.2 / 12.7 / 35 ms | 14.1 / 6.0 / 44 / 51 ms | 13.0 s -> 25.7 s |
| Rigify | 8.1 / 5.9 / 15.8 / 67 ms | 25.6 / 7.3 / 65 / 77 ms | 16.0 s -> 45.6 s |

The median is unchanged (calls before the limit); a call past the limit costs 2-4 times as much (12 iterations of 11 small levels in numpy). That is too slow for a 16 ms event budget in Python; in C++ with fixed sizes it is a few hundred microseconds. Timing was not measured in a real window.

### Ordinary battery T01-T17 (`tests` = `tasks`, plain and Rigify, 84 drags each)

- **OFF is bit-identical**: the setting OFF against the untouched v6.4 solver, 2268 of 2268 arrays on both rigs (`out\bat_orig`, `out\bat_off`).
- **ON changes 50 of 84 drags on plain and 51 of 84 on Rigify** (6 of 17 tasks are untouched: T03, T04, T08, T10, T11 and the trunk-only drags; the differences of 1e-13 in the time fields of unchanged drags are clock rounding, not the solver). Flags per drag (168 drags), better / worse: pops 24 / 38, pin slip 15 / 7, miss at release 24 / 6, joint limit excess over 0.5 deg 1 / 5, stretch 0 / 0.

| task | drags (plain+Rigify, routes A+B) | pops worse / better | slip worse / better | miss at release worse / better | joint limit excess worse / better |
|---|---|---|---|---|---|
| T01 | 12 | 0 / 2 | 0 / 0 | 0 / 0 | 0 / 0 |
| T02 | 12 | 6 / 4 | 2 / 5 | 2 / 1 | 2 / 0 |
| T03 | 12 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| T04 | 8 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| T05 | 12 | 3 / 0 | 1 / 0 | 0 / 4 | 0 / 0 |
| T06 | 8 | 4 / 2 | 0 / 0 | 0 / 4 | 2 / 0 |
| T07 | 12 | 4 / 2 | 0 / 4 | 0 / 6 | 1 / 1 |
| T08 | 4 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| T09 | 16 | 8 / 4 | 0 / 2 | 0 / 0 | 0 / 0 |
| T10 | 8 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| T11 | 12 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| T12 | 8 | 4 / 2 | 2 / 0 | 2 / 1 | 0 / 0 |
| T13 | 12 | 4 / 3 | 2 / 2 | 2 / 2 | 0 / 0 |
| T14 | 8 | 1 / 2 | 0 / 2 | 0 / 4 | 0 / 0 |
| T15 | 12 | 4 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| T16 | 8 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| T17 | 4 | 0 / 3 | 0 / 0 | 0 / 2 | 0 / 0 |
| **all** | 168 | 38 / 24 | 7 / 15 | 6 / 24 | 5 / 1 |


Worst cases: plain T02 drag 1 (hips and head pinned, hand 300 mm beyond reach) 23 pops, a 135 mm forearm jump (OFF 2 pops); plain T13 drag 1 and T07 drag 1 (18-21 pops, up to 176 mm); Rigify T13 B drag 1 (32 pops, a pin slips 38.6 mm, one jump of 202 mm); Rigify T06 (34-35 pops, joint limit excess 8-12 degrees). Common cause: with a target out of reach the level stack keeps asking for the same impossible move and the pose wanders between near-equal answers from call to call (OFF's Levenberg damping stops at the best pose). Two stop rules on the merit gain did not cure it. Limit excess: Rigify T02 / T06 / T07 up to 12 degrees past a stop (the stops are enforced per iteration, the merit backtracking can accept a step whose clamp was only partly applied).

### Deviations from the test instructions

- **Continuation variable.** The test instructions asked for the full residual tracked over time with a rate limit and hysteresis. I did not build that. The only schedule left is the old narrow ramp of the limb-only miss (0.5 to 3 tolerances) that fades the trunk in; it saturates in the first mouse step past the limit, so the 866 -> 217 mm basin jump of that miss cannot move any threshold (nothing is scheduled on its size). The ordering over the pull now comes from the levels and the metric, not from a schedule. If the ramp's two ends are crossed again after a basin switch the old behaviour (X returns, trunk back to the press) applies.
- **Support model** (centre of mass over the feet): not built; the translation cost M_T plays that part crudely.
- **Swivel, share, twist rules** of the old inner solver are not ported (the swivel prior keeps a nearly straight arm from flipping). Plain elbow_back showed a 306 mm / 162 degree forearm flip in 1 step in an early version; the per joint trust region (0.3 rad per call) removed it in the final one (largest plain step 12 mm), but the missing swivel term is the likely cause of the Rigify late-phase noise.
- **Convergence is not complete in 12 iterations** for the weakest levels. The per-step sawtooth on Rigify (head 0-20 mm) comes from calls that stop at different distances from the fixed point of those levels; the harness adds a "polish" solve after some steps, and the number of those differs from step to step. More iterations did not help in the scored runs (changes the clock budget too); not resolved.

### Files

- `code\solver\solve_priority.py` (new), `code\solver\solve_puppet.py` (v6.4 file + 3 hunks tagged `K1`: the switch, the eligibility test, the call), everything else in `code\` is the v6.4 code unchanged. `orig_code\` = untouched copy for the bit-identity test.
- `scripts\`: the review's harness (`rp63.py` + timing line, `sum2.py`, `agg2.py`, `scen5.py`, `plain5.py`) and new `rp.sh`, `runk.sh`, `sweep.sh`, `k_score.py`, `k_show.py`, `k_plot.py`, `k_table.py`, `k_bat.py`.
- `out\off`, `out\off2` (OFF, equal to the review's `out\pull_fin`, max difference 0.0), `out\fin` (ON, final), `out\bat_orig`, `bat_off`, `bat_on` (battery), `out\table_pulls.md`, `out\table_battery.md`, the intermediate sweeps (`a*` to `i*`).
- `pictures\k_<rig>_<pull>.png` (32).
- `launch_priority_window.ps1`: how to switch it on in a copy of the v6.4 window (env `PUPPET_TUNING=1`, `PUPPET_PRIORITY=1`; copy the two solver files into the copy's `code\solver\`).

## Not tested

- A real window: wall-clock budget cuts (the harness uses the simulated clock), event timing, real feel.
- The grab-point path (Ctrl / Alt skin drag) through `level_solve`: written, never run. Pin switched on or off in the middle of a drag with soft (fading) pins: only through T13 (see its numbers above).
- Other rigs (Mixamo, CloudRig, Auto-Rig, tentacle, quadruped): not run. Hand-made, non-limb drags and rigs without limbs fall back to the old solver by the eligibility test.
- Windows-side `-Native 1` (C++ inner solver): the level solve is Python and bypasses it.
- Parameter robustness: the sweeps changed pull scores by up to +-10 counts between neighbouring settings (chaotic path dependence); the final defaults were chosen on principles from the first sweeps, not by maximising the score.
