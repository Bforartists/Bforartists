# Review of window v6.3

The review was done headless only (`bforartists.exe -b --factory-startup -t 1`), on copies of every rig and scene. Item 1 (`review\item1`), items 3 and 4 (`review\item34`) and the regression (`review\reg`) were re-measured separately; item 2 was measured in `review\scripts`, `review\out` and `review\item2`; everything was merged into one patch.

**Verdict: ready with warnings once the review patch is in.**
- **Item 1 (Ctrl / Alt).** Ctrl and Alt are right now. There are 0 sign flips from any camera, perspective or orthographic. Three real faults are fixed. The worst was pin slip: a pinned hips slid 66-82 mm when you Ctrl-turned a shin or forearm. With the patch it is under 0.5 mm.
- **Item 2 ("graceful limits").** Not met. Neither the builder's design nor any of my five designs is better on every pull, so the setting stays **OFF**.
- **Item 3 (contact pie).** Works. I made End and P/O tell the truth about frames.
- **Item 4 (look).** The colours are now the ones you asked for. A draw bug that hid all dots until the first hover is fixed.
- **Standard.** With the setting OFF, the tool gives bit-identical results to v6.2.

## 🎬 For the animator

**What changed (with the review patch)**
- **Ctrl-drag turns the bone the way your mouse turns around the joint**, from every view, top and bottom included. Alt twists so that the near side of the bone follows your mouse. Pressing without moving does nothing. Esc puts everything back.
- **Pins win over Ctrl and Alt.** If a pinned body cannot make the turn (a knee is a hinge, or a parent is locked), the bone now turns less instead of dragging your pinned hips. Example: a shin turns 10 of 30 degrees, and the hips stay within 0.5 mm.
- **The "dead zone" near the joint is always about 17 pixels.** Before, it grew with zoom: on a close-up of a hand a Ctrl drag near the joint did nothing.
- **End contact here: the frame you are on is the last held one.** The label then reads `1-5` if you pressed End on frame 5. The foot is free from frame 6.
- **P / O inside a contact now always do something, with Auto key on or off.**
  - After the contact's first frame, P / O end the contact there.
  - On its first frame, they remove it, and the line says "it started on this frame".
- **Colours:**

  | Mark | Live (session only) | Recorded (keyed) |
  |---|---|---|
  | Location pin | orange | red |
  | Rotation pin | blue | purple |
  | Locks | green | dark green |

  The drag line and the hover highlight are now white, so they never look like a pin. The hover fades in softly.

**What to try**
1. Ctrl-drag a forearm or shin with the hips pinned, from the front, the top and a close-up.
2. Pin a foot with P, scrub, press P again on a later frame, and look at the label.
3. Pull a thigh past its limit. Warning: the body still follows as one piece (see below).

**Warnings**
- **Item 2 is not solved.** Pull a thigh or arm past its limit and the whole body still starts moving in the same step and then follows almost 1:1.
  - On Rigify, an arm pulled past its limit with both feet pinned can make the head jump 45-110 mm in one 10 mm mouse step. On the plain rig it is up to 117 mm.
  - This is v6.2 behaviour, unchanged.
  - `-Graceful` starts the builder's experiment, which is worse (head jumps up to 316 mm). Use it only to compare.
- **Rigify chest pulled sideways or back with both feet pinned:** a foot pin slips 3-5 mm. This is v6.2 behaviour, unchanged.
- **Alt is very fast.** 80 px across a bone gives 90-150 degrees of twist.
- **The orange location pin is close to Blender's orange of a selected object.** Only the white outline separates them. Check it on your screen.

## 🔧 Technical details

### Item 2: limits that give way gradually (findings 1-3)

**Reproduction.** I wrote my own pull harness `scripts\rp63.py`: the builder's deterministic dh63 harness with a simulated clock, plus my pull set and metrics in `scripts\sum2.py`, `agg2.py`, runner `rp.sh`.
- **Pulls (16 per rig, plain and Rigify):**
  - thigh (knee dragged): out with nothing pinned; out, forward and back with the other foot pinned
  - shin (ankle): back, forward, out
  - upper arm (elbow): up, back, forward, with both feet pinned
  - elbow (wrist): forward, up, back, with both feet pinned
  - spine (chest): forward, back, side, with both feet pinned
- **How a pull runs:** the dragged joint swings on its arc until the limit, then the mouse goes on 400 mm in 10 mm steps.
- **Metrics:**
  - the step at which each body group starts to move (moved more than 2 mm)
  - how many groups start in the same step
  - whether the order is right: legs hips → spine → chest → head; arms shoulders → chest → spine → hips
  - the largest movement in one step of the head, the free hand and the free foot
  - pops, pin slip, and the final miss

**Finding 1: why everything moves at once** (`solver\solve_puppet.py`, `PuppetStaged.solve`, continuation at about line 1150).
1. The trunk joins on a ramp of 0.5 → 3 tolerances (about 1 → 6 mm) of the limb-only miss. The first 10 mm mouse step past the limit takes the trunk from frozen to fully free in **one step**.
2. The pelvis orientation is held with `hold_w` = 300, ten times the drag weight. The limb's root joint carries the largest room spring (`att_w` 0.1). So the hips cannot tilt "out".
   - The cheapest move left is sliding the whole body: about 1·d² against at least 3·d² for a tilt.
   - So the body follows almost 1:1 as one rigid piece. On Rigify "thigh out, free", all 7 groups start in step 68 and then move 9-10 mm per 10 mm of mouse (picture `pictures\rv63_item2_thigh_out_free_rigify.png`).
3. The limb-only solve that drives the ramp can switch basin. Its miss jumps from 866 to 217 mm in one step. Any schedule keyed on it pops.

**Finding 2: designs tried.** All designs are behind `PUPPET_GRACEFUL` (code `item2\solve_puppet_experiment.py`). The counts are pulls better / worse than OFF, out of 28 (14 per rig without the spine and "shin out" pulls). Tolerances: 3 mm for the per-step maxima, 5 mm for the miss.

| design | same-step start | order | head step | hand step | pops | final miss | worst one-step head/hand (mm) |
|---|---|---|---|---|---|---|---|
| OFF (= v6.2) | - | - | - | - | - | - | 117 |
| builder (zone + share + hold 20) | 13/8 | 6/8 | 15/9 | 16/7 | 8/12 | 9/7 | 316 |
| e1: body slides late (40→250 mm) | 12/1 | 0/6 | 5/8 | 8/5 | 12/5 | 0/1 | 139 |
| e2: e1 + wide trunk ramp (15 tol) | 12/6 | 3/6 | 12/6 | 10/6 | 8/8 | 0/1 | 142 |
| e3: e2 + far parts held 1+2·hops, released | 15/6 | 3/7 | 17/4 | 16/3 | 6/15 | 2/3 | 84 |
| f1: far hold 2 released, body as v6.2 | 10/2 | 1/0 | 16/3 | 14/5 | 7/13 | 2/0 | 84 |
| g6: far hold 1, static | 8/0 | 0/1 | 15/3 | 20/3 | 12/7 | 1/8 | 63 |
| h3: e1 + pelvis hold ×0.05 + root spring ×0.1 | 14/1 | 0/11 | 7/10 | 8/7 | 8/10 | 6/0 | 289 |

None improves "same-step start" on the example the task named (Rigify thigh out, free: 7 of 7 groups start together in every design).
- g6 is the gentlest: worst head/hand step 63 mm instead of 117. But it misses the mouse more on 8 pulls (Rigify thigh free: 66 instead of 38 mm) and pops more on 7.
- Easing the pelvis hold (h-series) brings pops of 290 mm.

**Decision: OFF, no design shipped.** The patch keeps the builder's code as it was (still behind `PUPPET_GRACEFUL`, `-Graceful` in the launcher) and adds only a why-comment (`solve_puppet.py:80`, `RV63 (finding 1)`).

**Finding 3: what a native solver would need.**
- **Prioritised (null-space / lexicographic) IK** with levels: pins > drag > limb > hips > spine > chest > head, with smooth hand-over between levels instead of one weighted sum.
- **Comfort zones** before every joint limit, as smooth barrier costs.
- **A support model** (centre of mass over the pinned feet, friction for free feet), so that sliding the body has a physical cost.
- **A continuation variable that cannot jump.** Not the miss of a warm-started side solve, but the full residual followed in time with hysteresis.
- **Analytic Jacobians in C++.** That makes multi-start affordable, so basin switches can be avoided.

**Proof that OFF is v6.2.**
- T01-T17 deterministic battery (`tests\scripts\v6\dh.py` through my runner): my own run of the v6.2 code against the final patch, plain and Rigify: 2268 of 2268 arrays identical. My v6.2 run also equals the builder's `base62`.
- All 32 pulls are bit-identical between v6.2, v6.3 delivered and v6.3 patched (`out\pull_v62`, `out\base`, `out\pull_fin`).

### Item 1: Ctrl / Alt (findings 10-13, separate run `review\item1`, tables `item1\out\TABLES.txt`)

**Mapping.** Results go through the real `PUPPET_OT_drag.invoke / modal`, with 12 cameras in perspective and in orthographic. A = v6.2 mapping, B = v6.3 delivered, C = patched.

| rig | A: Ctrl flips / within 6° | B and C: flips / within 6° | median error B / C | Alt wrong A / B / C (persp) |
|---|---|---|---|---|
| plain | 64 / 5 of 172 | 0 / 196 of 196 | 0.9° | 177 / 0 / 0 |
| Rigify | 66 / 3 of 174 | 0 / 192 of 198 | 0.8° | 111 / 0 / 0 |
| tentacle | 56 / 6 of 114 | 0 / 113-112 of 114 | 2.0 / 2.2° | 120 / 1 / 0 |

- **Orthographic:** 0 flips. Alt wrong is 0 on plain and Rigify; on the tentacle it is 7 of 154 (see finding 10).
- **Press without move:** A 871-1119 mm; B and C 0.0 mm.
- **Esc:** 0.000 mm.
- **Undo:** the tool itself pushes 0 extra undo steps; a real undo needs a window.
- **Leaving the dead zone:** 0.00 mm / 0.00° jump in all 219 exits, including crossing the pivot.
- **`PUPPET_ROT_MAP=0`:** equals the real v6.2 code in 644 of 648 rows. The other 4 are within 0.3 mm (wall-clock budget).

**Finding 10: the builder's "Alt wrong 11 / 44 / 20" is mostly harness bias.**
- Skin presses within 18 px of another joint's dot are a drag of that joint.
- On Rigify, spine1 does not twist itself; the section above twists the right way.
- With clean presses, one real case remains: tentacle seen from the side in ortho, bones 25-30° off the view axis, a 6° twist the wrong way in 7 cases. The sin weight of the linear term lets the chord of the arc leak in. Using sin² trades 7 → 3 there for 0 → 4 in perspective, so it is not changed.

**Finding 11: pin slip (fixed).**
- **Cause:** the two auxiliary targets of a Ctrl/Alt skin drag (the lever child's position pin and the moving rotation target) had the full pin weight 3000. That beat the animator's pins. Pin alone also slips (Rigify shin 72.6 mm).
- **Fix:** with a pin on another joint, both auxiliary targets get ×0.0005 (`puppet_window.py` `HELPER_W`, `_helper_weights`; `solve_puppet.py:63, 451, 475` `PIN_SCALE` / `ROT_SCALE`; cleared in `end_drag`).
- **Slip (mm), A / B / C:**

  | joint | case | A (v6.2) | B (delivered) | C (patched) |
  |---|---|---|---|---|
  | plain forearm | pin + lock | 0.04 | 78 | 0.39 |
  | plain shin | pin + lock | 10.8 | 78 | 0.38 |
  | Rigify forearm | pin + lock | 19 | 82 | 0.35 |
  | Rigify shin | pin + lock | 11.7 | 66 | 0.07 |
  | Rigify shin | pin only | 10.6 | 73 | 0.45 |
  | Rigify shin | Alt, pin | - | 47 | 0.07 |

- **Cost:** a turn the pinned body cannot make now turns less (shin 10 of 30°). LOCK rotation itself holds: the locked parent's local turn is 0.00° in every row. The builder's "25-30°" was a world turn.

**Finding 12 (text).** The `_screen_basis` docstring was wrong (e1 is screen up, e2 screen left); the maths was right.

**Finding 13: dead zone (fixed).**
- **Cause:** 0.025 character heights is 68 px at 4.5× zoom.
- **Fix:** now 17 px × UI scale, measured on the drag plane at the press (`puppet_v57.py:24`, `ROT_DEAD_PX` and `_sweep`; `puppet_window.py`, `invoke`).
- **Result:** "nothing turned" went from 3-6 of 12 cases to 0.

### Item 3: pie (findings 20-23, separate run `review\item34`)

**Checks that passed:**
- **Undo:** every pie entry and P/O is exactly one undo step (real operators, undo on, Auto key on and off, biped and tentacle, undone action by action).
- **What gets keyed:** only contact-property keys, plus the pose seen on the pressed frame for Key and End. 0 animator values change.
- **Greyed entries:** correct at before / start / inside / end / off / after.

**Finding 20: End contact here (fixed, builder's proposal adopted).**
- After End on frame 5, the foot is on its plant on frame 5 (0.0 mm) and 6.2 mm off on frame 6, yet the label said 1-4. End on the last frame shortened 1-11 to 1-10.
- The off key now goes on f+1, so the label is a-f and frame f is truly held. Line: "LeftFoot: location contact ends at frame 5 (now 1-5)". If the contact already ends there, it says "the contact already ends on frame 11".
- Cost: a one-frame contact cannot be made through the UI any more.

**Finding 21: P/O inside a contact (fixed).** With Auto key on or off:
- after the contact's first frame, P/O do End contact here;
- on the first frame, they remove the contact: "removed the contact (location 1-11) - it started on this frame".

Before, with Auto key off nothing happened; with Auto key on, the first frame said only "PIN location off".

**Finding 22: Remove contact.** It now names what it removed. Before, it said "contact removed" while also deleting a rotation contact.

**Finding 23:** the pie greys End with "(it already ends on this frame)".

**Kept as is:** P outside a contact silently merges with a later contact.

**Round trips with the new entries** (biped and tentacle, 6 scenarios each): repeat 0.0 mm; free frames vs raw keys 0.0 mm; animator value change 0.0 (2e-9 once, the same as the old code). In 4 random 40-step sessions: 0 rows changed by the tool.

### Item 4: look (findings 30-34)

**Finding 30: colours, one `MARK_COLORS` table.**

| mark | live | recorded |
|---|---|---|
| location pin | orange (1.0, 0.55, 0.0) | red (0.90, 0.10, 0.12) |
| rotation pin | blue (0.16, 0.45, 1.0) | purple (0.55, 0.10, 0.75) |
| locks | green (0.30, 0.85, 0.35) | dark green (0.05, 0.50, 0.15) |

- Teal/cyan was avoided because it sits on the theme's pose-bone colours.
- **CIEDE2000, live vs recorded:** 29.2 / 26.6 / 26.8. The closest unrelated marker pair is red / purple at 41.2.
- **Against the theme:**
  - orange vs active-object orange ffaa40: 8.0
  - orange vs selected-object orange f15800: 15.1
  - red vs selected f15800: 14.3

  Only the white outline separates these (see the warning above).
- Full table: `item34\out\colour\colour_final.json`. The ΔE code was checked against the Sharma test pairs.

**Finding 31:** the drag line, drag section and hover are white, and the bone tints follow the markers (lock green, rotation pin blue). The `V57` section tints are overridden from `puppet_window.py`, so the line 19 comment in `puppet_v57.py` is stale.

**Finding 32 (high, fixed): hover fade.**
- `hover_fade["a"]` only existed after the first hover, so every draw before it raised KeyError: no dots and no text until the mouse touched a joint.
- After an idle moment, a new hover started 74 % faded in.
- Fixed. Redraws: 0 in 300 idle draws, 0 in 300 draws while hovering; fade-in takes 9 redraws, fade-out 8.

**Finding 33:** the fade state is cleared on unregister. After unregister: 0 timers, 0 handles.

**Finding 34 (fixed): "recorded" state.** It took every contact of the rig on any frame, so a timeless pin showed the recorded colour. Locks were never recorded. Now a mark is recorded only when a contact key holds this frame, locks included, with one read of the keys.

**Pictures.** The real offscreen GPU render works headless; the builder's crash was a missing `gpu.init()`. These are real renders, not drawings: `item34\pictures\p34_BEFORE_left_AFTER_right_*.png`, `fin_*.png`.

### Regression and launcher (findings 40-42, separate run `review\reg`; delivered code; the re-run on the final patch was still running at hand-over)

**`tests_headless.py` against v6.2.** For the leaves that were stable across repeat runs of both versions, 0 differ between v6.3 and v6.2 (plain 1161 leaves, Rigify 1213). The leaves that do differ move between runs of the same version: they are wall-clock sections (flick and pending flags, tick series).

**p61/p62 batteries** (re-run for real). Baseline = the v6.2 code re-run through the same runner, because the v6.2 builder logs predate the v6.2 review patch.

| | failed checks | of |
|---|---|---|
| v6.3 delivered | 20 | 1057 |
| v6.2 | 6 | 1057 |

- 14 failures are intended v6.3 changes: `p61_ca` "Ctrl on a dot without moving poses" (v6.3 moves 0.0 mm on purpose), and `p61_pie` "7 entries".
- 6 are stale checks that fail the same way on v6.2: `p61_ed` "contact wins" and `p62_b` save-copy.
- The item-3 patch is expected to add 2-3 old-semantics failures in `t2_pie` / `p62 t3_pie` (End off-key frame, the "turn Auto key on" text). The new `item34\scripts\tp62\t3_pie34.py` passes 5/5 on both scenes. `t3b_state` passes 18/18 and `t3f_panel` 11/11.

**Variety rigs and scenes.** All 8 start with 0 errors: ARP, Mixamo, CloudRig, Rig Creator, quadruped, tube, wall, steps.
- joint drag 47-49 mm of 50; skin drag hit; pie pin set and cleared
- holds 0.004-0.113 mm; the wall shows 57 mm at frame 8, as in v6.2

**Round trip (`rt62.py`, 20 runs):** repeat 0.0 mm, keyed control 0.0 (2e-9). Jump after key 0.0, except 0.001 mm once.

**Finding 40, launcher.** All 8 `-DryRun` runs print the command, write nothing and leave the console environment unchanged. Dry run returns before the set/restore code. The real path restores the environment in `finally`.
- `-Graceful` does turn the solver switch on (both variables are needed).
- It also enables any other `PUPPET_*` tuning variable already in the user's environment, for that child.
- The launch JSON labels still say "(v6.2)".

**Finding 41, pre-existing, not changed.**
- Arm pulled past its limit with feet pinned: head jumps 69-117 mm per 10 mm step (plain), 110 mm (Rigify elbow forward).
- Rigify chest pulled sideways/back with feet pinned: foot pin slip 3.4-5.4 mm.

**Finding 42, performance.**
- **Drag step:** in the pull battery, v6.2 and the patch ran at the same time on the same load: 13.48 s vs 13.47 s (plain), 16.22 s vs 16.24 s (Rigify), solver time for identical iteration counts: +0.1 %.
- **Held frame:** no solver path changed when Ctrl/Alt is not used. A quiet serial timing of held frames was **not** done.

## 🧪 Not tested
- A real window: event timing, real undo, the pie's look and size, fade feel, HiDPI, drawing of the drag line.
- Camera shift or roll in perspective.
- The Rigify contact flow through the pie.
- The quiet serial held-frame timing.
- The launcher still runs the delivered `code\launch_user.py` until the patch is copied in.

## ✅ Re-runs on the final patch (`code_patch_full`)
All three re-runs on the merged folder are done.

- **Items 3 and 4:** every number is identical to the first run.
  - One undo step per action.
  - `t3_pie34` 5/5, `t3b_state` 18/18, `t3f_panel` 11/11.
  - Round trips 0.0 mm. Random sessions change 0 animator rows.
  - The hover asks for 0 redraws when idle.
  - The GPU pixels are red inside a contact and orange outside.
- **Item 1** (`item1\out\fin_*`): it matches the separate run's own patched copy, with 0 of 2760 rows differing by more than 0.5.
  - Ctrl: 0 sign flips.
  - Alt: wrong only in the known 7 of 154 tentacle side views in ortho.
  - Press without move 0.0 mm, Esc 0.0 mm.
  - Pin slip 0.07-0.45 mm.
  - `PUPPET_ROT_MAP=0` against the real v6.2 code: plain is bit-equal in 641 of 648 rows; the other 7 are within 0.5 (wall-clock noise). Tentacle is bit-equal in 360 of 360.
- **Regression** (`reg\logs\summary_fin.txt`): 32 of 1057 checks fail, against 20 for delivered v6.3 and 6 for v6.2. The 12 new failures are all pie checks of the old End and P/O behaviour:

  | test | new failures | why |
  |---|---|---|
  | p61 pie | 2 per scene | End now puts the off key on the next frame |
  | p62 pie | 3 per scene | the old "turn Auto key on" text; P/O inside a contact now act |

  - Variety rigs and scenes: 0 errors. Contact labels move by one frame, as expected from End. Holds are unchanged (0.004-0.113 mm; the wall stays at 57.2 mm).
  - `tests_headless.py`: no boolean or string leaf differs. A few numbers differ, all in timing-bound entries. The delivered code itself gives both of those values from run to run.
  - Launcher dry runs: unchanged.

## 📦 Patch to apply
Copy into `v6_3_window\code\`:
- `review\code_patch\puppet_window.py`
- `review\code_patch\puppet_v57.py`
- `review\code_patch\solver\solve_puppet.py`

Diffs (`*.diff`) sit next to each file: 64 added and 38 removed lines, every hunk marked `RV63 (finding N)`. `review\code_patch_full` is the whole code folder as tested. Copy `review\code_patch\TRY_ME.md` (diff next to it) into `v6_3_window\`: it is the corrected TRY_ME (colours, End, P/O).
