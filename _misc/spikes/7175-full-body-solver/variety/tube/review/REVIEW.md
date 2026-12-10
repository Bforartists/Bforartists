# Review: Puppet Pose on tubes, tails and plain chains (variety round)

Reviewer's own scripts are in `review\scripts\`:
- `tlr.py`: the tester's copy of the window harness `rvw.py`, unchanged except the output folder. I compared its event loop with `v5_3\review\scripts\rvw.py`: same clock, coalescing, settle, polish and release.
- `rv.py`: blind tasks, long session, hand-made start, do-no-harm, keys, fade, snap, S01, buckle, Y.
- `q1_flat.py`, `q1_dog.py`: flat chain.
- `q2_bell.py`: bend and reach.
- `q_share.py`: the share rule.
- `sum_blind.py`: summaries.
- `drawv.py` + `sheets_rv.py`: pictures (the tester's drawing code).
- `launch_dry.ps1`: launch-file check.
- `rb.sh`: runner.

How everything ran:
- Headless only (`-b --factory-startup`, fresh user resources per run, copies of the rigs in `review\rig\`).
- Kit v5.3 untouched. The one kit patch is a copy in `review\code_patch\kit\puppet.py` (2 lines marked `VAR`).
- Raw output is in `review\out\` and the logs in `review\logs\`.
- Up to 7 of my runs ran in parallel, and other jobs may have been running. **No millisecond number here is a timing claim.**

## Verdict

**Ready with warnings for a hands-on try on the tentacle (T12), but only with my launch file `review\launch_T12_review.json`.** Not ready on the snake, on the Y without a map fix, or with the tester's "tentacle" share map.

What has to change before the try:
1. **The tester's `launch.json` works, but the window opens with the world rolled 87°.** The map's `frame.up` is +X (along the chain), and the window frames the view with `up` as screen-up (`window_setup.py frame_view`). The tentacle stands up on screen, the floor is vertical, and the camera looks from below.
   - My map `review\maps\T12__tilt30.json` tilts `up` 30° from +Z. The kit then gets a 1.0 m height and the poses are the same (0.00 to 0.18 mm). The view is rolled only 28°.
2. **The tester's notes send the animator to `maps\T12__tentacle.json` ("needs the share group map").** That map has `share_w` 300. On my blind tasks the share map misses badly (finding 4). Do not offer it.
3. **`launch_all.json` cannot be launched.** It is a JSON array, and the launcher reads one object. Dry check: `FAIL blend file not found:` (finding 10).
4. **Three warnings must be in the notes:**
   - a pin switched off makes the chain creep for about 1 s, and releasing early jumps up to 287 mm;
   - pulling the tip inward from the straight start jumps the middle;
   - a base pinned with orientation lets the tube twist.

What the animator will notice first: the stiff base and stick-straight last bones (bell bend), and the bend flipping sides during sweeps.

## Findings (most severe first)

### 1. Flat chain: the crash is real; the tester's workaround hides two problems. The kit fix is 2 lines (question 1)
Script `q1_flat.py`, output `out\q1_*.json`.
- **Crash reproduced.** T12 with the automatic map exactly as the window builds it (`plain5.auto_map`, up = +Z):
  - height 0.0, `tol` 0, `pin_tol` 0;
  - the first step dies with `ZeroDivisionError` at `solve_puppet.py:866` (`rp = pe / self.pin_tol`, called from `:916`);
  - the cause is `puppet.py:318`, height = extent of the joints along `up`.
- **New: a nearly flat chain does not crash, it breaks.** The snake with the window's automatic map has height 0.068 m:
  - tolerances 0.04 / 0.07 mm, and sub-steps of 2 % of the height (`puppet.py:60`);
  - step median 38.6 ms instead of 5.3 ms;
  - a base-pinned tip drag misses **406 mm** instead of 24 mm, with 18 pops.
  - So `-Map auto` in the window is broken for every chain that lies down, not only for exactly flat ones.
- **The tester's workaround (`frame.up` = root → farthest joint) is not just a size.** The kit gets a height from it, but `up` also means "up":
  1. **The window turns the view by it.** T12: screen-up is world +X, world Z is 87° off screen-up, and the camera sits below the chain. Snake: 92°.
  2. **On a body that is longer than tall, the rule turns `up` sideways.** The plain dog (`q1_dog.py`) still gets +Z, but only by 6 %: ext_z 0.85 m against the threshold 0.80 m. A dog about 18 % longer, a dachshund, a lizard or a crocodile would get a horizontal `up`. Then the height is the body length, the neck is chosen by "reach along up" (`solve_puppet.py:692-693`), and the view is rolled. So the rule must not be used for a flat chain that is part of a body.
- **Smallest kit fix (proven):** `puppet.py:272` and `:318`, height = max(extent along up, half the largest extent of the joints). Copy in `code_patch\kit\puppet.py`.
  - T12 and the snake keep up = +Z (normal view). Poses are the same as with the tester's frame: 0.00 / 0.04 / 2.8 mm (T12), 0.10 / 0.01 / 1.7 mm (snake).
  - Snake auto map: miss 406 → 24 mm, step median 38.6 → 5.4 ms.
  - A standing body is unchanged (the extent along up is already larger).
  - With this fix, `auto_map2`'s frame rule should be dropped.

### 2. Pin switched off: the creep is the designed fade, but it lasts over a second and the release throws the rest away (question 7)
Script `rv.py fade`, output `out\rv_T12_fade_b.json`, `out\rv_C2_fade_b.json`. Tentacle: root and middle pinned, tip at a target, then the middle pin is switched off with the mouse still, and the drag is released after a wait.

| wait after switching off (ms) | 0 | 50 | 150 | 300 | 600 | 1000 |
|---|---|---|---|---|---|---|
| creep shown so far (mm) | 4 | 14 | 72 | 175 | 240 | 275 |
| largest single frame (mm) | 4 | 6 | 35 | 68 | 68 | 68 |
| **jump at release (mm)** | **287** | 279 | 218 | 115 | 56 | 18 |

- The total creep (about 288 mm) equals the gap between the pinned and the unpinned solution for the same mouse point (`FADEREF` 287.9 mm). So the creep itself is designed: the chain relaxes to where it would be without the pin.
- **The fade is counted in solver calls, not in time** (`puppet.py:66-69`: ×0.5 per call down to 1e-2, then ×0.85 down to 1e-4, about 36 calls).
  - With the mouse still, a settle call runs about every 30 ms, so the fade takes over 1 s. It was still running at 1000 ms.
  - With the mouse moving it is about 0.6 s. The tester's 280-320 ms lag was measured while the mouse moved.
- **`release()` drops whatever is left of the fade** (`puppet.py:1468`), so an early release jumps up to 287 mm in one frame. That is a fault, not a design.
- Single frames during the creep reach 68 mm.
- Tail C2: the same pattern but small (creep 16 mm, release jump 15.7 → 0.6 mm).
- In my 30-drag sessions the worst in-reach pops (92 mm T12, 137 mm C2) were both drags where the only pin was switched off mid-drag.
- Fix: a time-based fade (about 250 ms), and a release that finishes the fade within its cap instead of dropping it.

### 3. The two biggest pops: neither is what the report says (question 6)
**Snake S01, 365 mm / 58°** (`rv.py s01`, `out\rv_SN_s01_base.json`, the tester's seed and path):
- Reproduced exactly: 364.8 mm / 58.1°, frames 241-243 (172, 265, 365 mm), mouse steps 14-28 mm, in reach (miss 7 mm).
- **It is the body, not the jaw.** Spine joints s11-s15 move 140-365 mm per frame for three frames: the compressed body snaps through from one side to the other while the head crosses. The 58° of `jaw_low` is a side effect.
- With the dragged-joint orientation hold off (`hold_dragged=False`, `out\rv_SN_s01_nohold.json`) it is still 264 mm.
- Dragging `jaw_up.tip` instead of `jaw_up`: 95 mm.
- "Shown vs exact replay" is 191-397 mm on those frames. The windowed drag and an untimed replay flip at different moments: two solutions, and the warm start keeps the old one until it disappears.
- Inherent to a compressed chain plus warm starts. It could be softened by spreading large jumps over about 100-150 ms (not tested).
- The same kind of flip is the worst in-reach pop on my blind tentacle tasks: 78 mm, U01 route B, `t08` moving 25-78 mm per frame for 10 mm mouse steps.

**Tentacle, 137 mm "snap near full extension"** (`rv.py snap`, `out\rv_T12_snap_fade_harm_handstart_long_base.json`):
- Reproduced: 137.0 mm at `t08`, ray 0.05°.
- **It happens at the start of the drag, not when the mouse crosses full length.** It is frame 3: the tip moves inward from the straight rest pose (radius 1.000 → 0.983 L for a 16 mm mouse step) and the middle bows out 127 mm. A straight chain shortened by a little must bow by a lot (square-root geometry).
- Crossing full length on the way out gives 37-40 mm per frame (the bow 70 → 34 → 0 mm over two 8 mm steps).
- Tail: 104 mm at the start, 21-32 mm when crossing.
- It is the same effect as the tester's "7 to 13 mm at drag start", only with a faster first mouse step. It is geometry, not a solver fault. Warn in the notes.

### 4. The "tentacle" share map fails blind; the bell comes from the mass springs; the root stiffness limits reach (question 2)
**Bell confirmed** (`q2_bell.py`, `out\q2_T12_a.json`, picture `rv_1_bell_cause.png`): T12, tip to 0.5 L at 90°, root pinned gives `1 7 24 35 35 26 15 8 4 2 1 0`° and miss 12.3 mm, the same as the tester. One switch at a time:

| T12, tip to 0.5 L @ 90° | bend per joint (deg) | miss | largest share |
|---|---|---|---|
| default | 1 7 24 35 35 26 15 8 4 2 1 0 | 12.3 mm | 0.22 |
| mass springs off (`spring` 0) | 1 17 23 26 26 24 20 16 12 8 5 2 | 1.5 mm | 0.14 |
| root in the 30 group | 5 11 26 35 34 25 15 8 4 2 1 0 | 12.4 mm | 0.21 |
| both | 7 14 20 24 26 24 21 17 13 9 5 2 | 1.6 mm | 0.14 |

- **The bell and the 12 mm miss come from the mass springs** (`spring × mass`, `solve_puppet.py:808`), not from the root group. The tester names "root stiffness plus mass springs"; the root plays no part at this target.
- The tip bends little even without springs (5 2 deg). Each joint's bend follows its lever arm to the tip; that is how a uniform posture prior shares out the bend.

**Wide-angle reach: the root group is the cause** (picture `rv_2_wide_angle_reach.png`):

| mouse 1.5 L at 90°, root pinned | default | root in the 30 group | + springs off |
|---|---|---|---|
| 3-bone arm C1 | 0.81 L, 23° off | 0.98 L, 6° | 0.99 L, 2° |
| tail C2 | 0.88 L, 8.5° | 0.98 L, 4° | 0.99 L, 1° |
| tentacle T12 | 0.95 L, 4.3° | 0.99 L, 2.5° | 1.00 L, 0.2° |

- Cause: `derive_stages` puts the root alone in `g4` (`solve_puppet.py:695`), stiffness 300 against 30 (`m_lo`, `:733`, used at `:922`).
- The tester's 0.76 L / 16° on C1 is 0.81 L / 23° on my mouse path: same picture.
- The price of a softer root on C1 at this far pull is more frame pops: 0 → 31, max 22 mm.

**Blind tasks** (`rv.py blind`, 8 tasks of my own × 2 routes, 34 drags per run, window pattern, hand noise, a pin switched mid-drag in 2 tasks; summary `out\sum_blind.txt`):

| run | in-reach pops (worst) | out-of-reach pops (worst any) | miss median / p75 | worst task miss |
|---|---|---|---|---|
| T12 default | 41 (78 mm) | 82 (78 mm) | 13 / 66 mm | U03 13 mm |
| T12 share group, `share_w` 1 | 0 | 130 (277 mm) | 54 / 247 mm | U03 **383 mm** |
| T12 share group, `share_w` 3 | 0 | 198 (429 mm / 156°) | 61 / 269 mm | U03 **445 mm** |
| T12 root in the 30 group | 41 (78 mm) | 82 | 13 / 60 mm | U07 64 → 39 mm |
| C2 tail default | 0 | 27 (125 mm) | 11 / 42 mm | |
| C2 share group, `share_w` 3 | 2 (8 mm) | 80 (314 mm) | 88 / 131 mm | U05 264 mm |
| C2 root in the 30 group | 2 (11 mm) | 19 | 11 / 38 mm | U04 103 → 56, U05 38 → 18 mm |

- The tester's tentacle variant removes in-reach pops (confirmed), but it misses blind targets by 0.4 m and makes big out-of-reach frame jumps. Picture `rv_3_share_map_blind.png`.
- **Not a default, not for the try.** The tester's own launch notes point to it at `share_w` 300, which is worse still.
- Root in the 30 group: no new in-reach pops on T12, 2 small ones on C2, misses equal or lower. On the C1 arm the far pull above pops more, and the tester saw a 282 mm pop there (not rerun blind by me).
- **A good chain default:** the automatic map without a share group; root joint in the same group as the rest when no limb is found; mass springs weaker for chains (spring 0 gives an even bend and 1.5 mm miss, but my U02 in-reach pops grew 17 → 36 mm, so 0 is too far; 0.3 not tested).

**Share rule, and whether one fix serves the bipeds too** (`q_share.py`, `out\q_share.json`):
1. **The rule's Jacobian is exact only at the press pose.** Checked by finite differences through the solver's own update `_apply`: error 0 at the press pose, 16 % at about 20° per joint, 63 % at about 50°. The rows (`solve_puppet.py:240-258`) use the parent frame `Wp^T` and leave out the rotation-vector (log map) Jacobian.
   - The ARP reviewer's suspicion is right that the Jacobian and the residual disagree, but the disagreement grows with the bend; it is not a frame mix-up.
   - It cannot explain a chest that does not move from the rest pose, where the error is 0.
2. **The weight is absolute.** `share_w` 300 is 3300 times the trunk's posture prior (mu × 30 = 0.09). An S-shaped bend of 11 joints costs 99.7 under the rule against 0.03 for the prior, so the rule forbids S-curves outright. That is the biped chest's problem: with the hips pinned and the dragged chest holding its orientation, only an S is left (the Mixamo reviewer's finding; the ARP reviewer's "both joints 22.7°" without the rule is ±22.7, an S).
- **One fix does not serve both.** Exact Jacobian plus a weight in units of the group's prior is a cleanup both need. The biped chest also needs the dragged-trunk-joint orientation hold changed. On the tentacle even `share_w` 1 (11 times the prior) still costs the reach shown above. An even bend and reaching a point do not go together with a group-mean rule.

### 5. Two shapes 1015 mm apart: a solver local minimum, not a mirror ambiguity (question 5)
Script `rv.py buckle2`, output `out\rv_SN_buckle2_base.json`, picture `rv_4_snake_two_shapes.png`.
- Reproduced: 1015.6 mm. Snake straight, head (`jaw_up`) pinned, tail pushed 0.3 L toward it with 0.1 L up. Directly to B, versus via a 0.12 L side detour (either side) and back.
- **Solver cost of the two end shapes (same press reference, pin and target):**
  - direct: 0.328, an S shape that dips below the start line near the head;
  - detour: 0.171, a bow that stays above.
- Re-solving from each shape stays there (moves 0-3 mm). A cold solve from the press pose gives the worse S again.
- The detour shape is not the mirror of the direct one (293 mm off its mirror image). **So the direct drag ends in the worse of two minima**, and the detour finds the better one.
- Predictability options (none tested):
  - (a) define the pose as the continuation from the press pose along the straight mouse line (path-free, but keeps the S);
  - (b) multi-start at rest and release (warm, cold, and the previous release pose), keeping the lowest cost.
  - The kit's guard option (`PUPPET_GUARD`) compares only warm against cold, and cold lands in the S, so it would not help here.
- For a rope some memory of the path is natural. Tell the animator.

### 6. Twist of the tube: new, larger than reported
Measured with the tester's own roll metric (`tl.twist_report`, parallel transport) at the end of my blind drags (`out\rv_T12_blind_roll.json`):
- U01 drag 2 (base pinned with orientation, a pin switched on at the middle): **18.9° roll per bone, 95° at the tip**.
- U03 drag 2: 10.4° per bone, 29° at the tip.
- U07 (base moved with the tip pinned, then the middle): 21-32° at the tip.

The tester's ≤1.3° per bone (cones, figure eight, spiral) holds for single base-pinned sweeps only. Invisible on a round tube, but visible on a tentacle with suckers or a striped tail. Cause, not proven: the posture prior treats twist like any other rotation. A twist stiffness or a swing-only joint kind for chains would hold it.

### 7. The Y: asymmetry confirmed; a 4-line map fact fixes it (question 4)
Script `rv.py yasym`, output `out\rv_C4_yasym_base.json`, `out\rv_C4_yasym_spec.json`.
- The automatic map makes limb A the trunk: `g3` = A1-A3, `g4` = root1, and the only limb chain is B1-B3.
  - The cause is `derive_stages` (`solve_puppet.py:688`): at the root the walk takes the child with the biggest subtree, and a tie goes to the first child.
- Same in-reach move, mirrored:
  - root pinned: A misses 15.7 mm, B 0.6 mm;
  - nothing pinned: A moves the root 129 mm, B moves it 0.5 mm.
- **Map fix:** `"solver": {"stages": {"trunk": ["root1"], "g2": [], "g3": [], "g4": ["root1"]}}`. Both limbs then behave alike: misses 0.62 / 0.68 mm, root moves 0.4 / 0.6 mm, two limb chains.
- What the map must carry: which branches are limbs, and that the trunk is the root alone.
- Kit fix: when the walk meets a tie of equal subtrees at the root, stop there instead of picking one.

### 8. The map's stiffness table is ignored; with the flag it breaks short chains (question 3)
- Code:
  - `puppet.py:378-381` passes the table;
  - the inner preset is `press_e` with `stiff=False` (`solve_puppet.py:82`, `:107`);
  - `_prior_cost` (`:229`) and the step (`:374`) then use ones.
- Measurement (`q2_bell.py` v5): the same end poses as without the table on T12, C2 and C1 in all 5 targets (miss and bend identical). Frame pop counts differ a little between the two runs because the anytime solver depends on timing, not on the table.
- With `stiff=True` (not reachable from the map) the table multiplies the stage multiplier (30 × table). C1 then misses 732 mm at 0.5 L / 90°, 82° off; C2 428 mm.
- So the table must replace, not multiply, the group stiffness if it is ever honoured.

### 9. Do no harm, keys, long session, hand-made start: confirmed, one small caveat (question 8)
Script `rv.py harm,long,handstart`, outputs `out\rv_T12_harm_fade_b.json`, `out\rv_T12_harm_keyloc.json`, `out\rv_C2_harm_fade_long_handstart_snap_base.json`, `out\rv_T12_snap_fade_harm_handstart_long_base.json`.
- **Touch and cancel:**
  - a press without movement: 0.000 mm and 0 keys (tip, middle, root);
  - cancel after a long drag, a pending jump and during a fade: 0.000 mm.
- **Keyed frames:** 0.000 mm when every channel is keyed.
  - With only rotations keyed, every frame moved 1.07 mm (T12) and 0.48 mm (C2).
  - Cause: a root-pinned tip drag wrote 1.07 mm into the unkeyed root location. The pin holds within `pin_tol` (0.54 mm per metre of height), and an unkeyed channel keeps the change on every frame.
- **Auto key** through `R.key_controls`, frames 1 and 20:
  - playback matches the posed meshes (0.000 mm);
  - the in-betweens follow a smooth arc (largest gap to a straight blend 651 mm at mid-frame, rising and falling steadily);
  - no stretch, no negative quaternions.
- **Long session** (30 drags, pins changing, a pin switched off in some drags):
  - press-read loss 0.000 mm, rig-solver gap at most 0.066 mm, quaternions unit, nothing wound up;
  - in-reach pops 22 (T12, worst 92 mm) and 23 (C2, worst 137 mm), the worst ones being the pin-off drags (finding 2).
- **Hand-made start** (every bone turned 5-25° by hand, root moved):
  - the press reads it to 0.0002 mm;
  - a touch writes 0.000 mm;
  - the hand values are kept.

### 10. Launch files (question 10)
Dry check with `scripts\launch_dry.ps1`, which runs the launcher's own parsing lines and starts no window.
- `launch.json`: parses (T12, map `maps\T12.json`), and the notes fit in 5 lines. Problems: the rolled view (verdict 1) and the share-map advice (verdict 2).
- `launch_all.json`: `FAIL blend file not found:`. The file is an array (`Object[]`) and the launcher reads `blend` etc. from one object.
- **Recommended:** `review\launch_T12_review.json`: rig `tube\rig\T12.blend`, map `review\maps\T12__tilt30.json`, label "tentacle T12 (tube review)". Dry check OK. Its 6 note lines:
  1. 12-bone tentacle (2 m), automatic map, no share group. Start: pin base joint t01 (loc), drag the tip t12.tip.
  2. The view opens tilted 30 deg: a map trick so the frozen kit does not crash on a chain lying flat.
  3. Expected: stiff base, straight last bones (bell bend); a far sideways pull stops short of full length.
  4. Pulling the tip inward from the straight start jumps the middle (up to 130 mm); sweeps can flip the bend.
  5. Pin switched OFF: the chain creeps for about 1 s; release before it settles jumps (up to 290 mm). Wait first.
  6. Base pinned with orientation (both) lets the tube twist along its length (up to 95 deg at the tip).
- Second subject if wanted: the tail C2. It is calmer (0 in-reach pops blind, miss median 11 mm), but its map also has a sideways `up` (+Y), so the view is rolled too. Not given a tilted map.

### 11. Tester's numbers: what holds
- **Holds:**
  - bell profile and miss (exact);
  - T12 reach 0.95 L;
  - crash line;
  - S01 365 mm / 58°;
  - 137 mm, 1015 mm;
  - do-no-harm 0.000;
  - Y asymmetry;
  - stiffness table ignored;
  - share map: no in-reach pops, less reach.
- **Corrected:**
  - C1 reach 0.81 L / 23° on my path (0.76 / 16° reported);
  - the 137 mm is at drag start, not at full extension;
  - S01 is a body snap-through, not a jaw flip;
  - the bell is the springs, not the root;
  - the 1015 mm case is a worse local minimum, not a symmetric buckle;
  - the fade lasts over 1 s with the mouse still and the release jumps up to 287 mm (reported 280-320 ms lag, 75-370 mm jump);
  - twist up to 95° at the tip (reported ≤8.6° roll);
  - keyed frames move 1 mm if the root location is not keyed.
- **Blind:** none of the tester's map choices were tuned on their task set, so the default-map task results are close to blind. The share and stage variants were chosen on the bend targets (not blind). My U01-U08 are blind.

## What the rig description must carry for this kind of rig
Confirmed from the tester's list: root end, joint kinds and limits (all unknown on plain bones), which chains are limbs, the intended feel, and which of two equal branches is the trunk.

Corrected:
- **The frame stays world up.** A chain lying flat needs the kit's size fix (finding 1), not a sideways `up`. Until then a tilted `up` (30°) is the least bad map-side choice.
- The share group is not a usable "tentacle style" today (finding 4).

Added:
- **Stage groups for a chain**: the root in the same group as the rest when there is no body (`solver.stages`). The tool could do this by itself: no limb found means a plain chain.
- **"The trunk is the root alone, every branch is a limb"** for forks (Y): 4 lines of `solver.stages`. The tool could detect the tie.
- **Twist behaviour** of a tube (how much a bone may roll). Not in the bones.
- **Which channels the animation keys** (keying rotations only leaves the root location free; finding 9).
- Facts the tool can find alone: bone hierarchy and root, the leaf ends, that no limb exists, the tie between equal branches, the size (largest extent). Facts that must be authored: the feel (tail or tentacle), twist allowance, hinge or ball, limits.

## Kit changes recommended for the consolidated solver round
1. **Must:** `puppet.py:272` and `:318`, size guard (height = max(extent along up, half the largest extent)). Proven in `code_patch\kit\puppet.py`. Then the automatic map keeps up = +Z.
2. **Must:** release must not drop a fading pin (`puppet.py:1468`), and the fade should be time-based, not counted in calls (`:66-69`, `:1286-1288`).
3. **Should:** `derive_stages` (`solve_puppet.py:673-695`):
   - no limb found → the root joins `g3`;
   - a tie between equal subtrees at the root → trunk = root alone, all branches limbs.
4. **Should:** the share rule (`solve_puppet.py:240-264`) needs the exact rotation-vector Jacobian and a weight in units of the group's posture prior. For the bipeds, also revisit the orientation hold of a dragged trunk joint.
5. **Should:** the map stiffness table: either honoured by the `puppet` preset as a replacement of the group stiffness, or removed from the map format.
6. **Investigate:** chain mass springs (the bell, a 12 mm miss); twist stiffness for chains; spreading snap-through jumps over a few frames; a path-free rule for the compressed-chain case (finding 5).
7. **Tools:**
   - `launch_all.json` as separate files, or a launcher option to pick one entry;
   - `check_map.py` without biped scenarios (the tester's one-line patch, not re-checked by me).

## Not tested
- Snake blind tasks (only S01, the buckle case and the flat-chain drags); C1, C3 and C4 blind tasks; the lamp hinge.
- Spring values between 0 and 1 for chains; root-in-g3 blind on the 3-bone arm.
- A kit patch for the fade, the share Jacobian, twist stiffness or the jump spreading (proposed only).
- The tester's revisit spreads, carry modes, cone and spiral twist, the old axis stall, the "same drag repeated" check, and `check_map.py`.
- A real window (the view roll is computed from `frame_view`'s own formula, not seen).
- Timing on an idle machine.

## Files
- `review\REVIEW.md`, `review\launch_T12_review.json`
- `review\maps\T12__tilt30.json`, copies of the tester's maps
- `review\code_patch\kit\` (kit copy; `puppet.py` lines 272 and 318 marked `VAR`)
- `review\scripts\`, `review\out\` (json, npz, `sum_blind.txt`), `review\logs\`
- Pictures (all under 50 KB) in `review\pictures\`:
  - `rv_1_bell_cause.png`: four settings, same target. The default bell and the springs-off even bend. Nothing stretched or folded.
  - `rv_2_wide_angle_reach.png`: the arm stays folded with the stiff root and straightens with the root in the 30 group.
  - `rv_3_share_map_blind.png`: the share maps curl evenly but end 0.4 m from the target. The tail panel's front view is end-on.
  - `rv_4_snake_two_shapes.png`: the S that dips near the head against the bow.
- Tester's 10 pictures: all looked at. They match their captions. No twisted or stretched mesh is visible, though the roll cannot be seen on a round tube. The snake S01 end pose looks fine; its flip is mid-drag.
