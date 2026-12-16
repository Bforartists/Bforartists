# Review: Quick Rig from Mesh prototype (#7301), stage 2

Independent review of the add-on `bfa_quick_rig` and its records (`FINDINGS.md`, `TRY_ME.md`, `NATIVE_NEEDS.md`). Everything was re-run headless in
Bforartists 5.3 (release build of 14 December) from copies of the code (`code_orig/` = the builder's add-on unchanged, `code_patched/` = this review's
patched copy), plain Blender 5.4 alpha for the file check, and 18 short self-quitting windows (logged in `logs/window_runs.log`,
`logs/puppet_selftests.log`). Numbers are measured unless marked "inferred". Folders below are relative to this review folder.

## 1. Verdict

**Builder's version (`../bfa_quick_rig`): not ready for the hands-on. Patched copy (`code_patched/`): ready with warnings.**
With the builder's defaults the animator gets about twice the bones an artist places (1310 bones on the 28 shapes, median 1.97 times the truth chains'
count per shape; the truth chains have 609 bones in total), a tentacle of 19 bones, a snake and a hose split in
two chains rooted in the middle, a launcher that loads an older Quick Bendy Bone than the reviewed one, and after a Quick Bendy Bone conversion the
Remove entry greys out. All of these are patched in the copy: tentacle 7 bones (truth 6), octopus 35 (33), tree 99 (80), snake and hose one chain each,
20 of 28 shapes within 0.67 to 1.5 times the truth bone count (builder: 8 of 28), the bone chains still inside the limbs (largest distance from the
centre line: median 0.89 local radii against 0.85), the centre-line verdicts unchanged (19 good / 7 clean-up / 2 unusable both). Warnings for the
hands-on: the teddy's legs and arms start in the middle of the body (no hip or shoulder joint) and its spine runs into one ear; the glove palm is a
ladder of short links; Smooth weights tear fat bodies (keep Automatic, the default); Puppet Pose accepts every rig but finds no limb on any, so joints
bend without limits; Detail 0.2 strips real limbs (teddy, duck wings); the Object menu entry sits below the window edge in a 1300 x 800 window.
**Hand over `review/code_patched/`** (add-on, both launchers, `code/launch_user.py`, prepared rigs in `blend/rigged/`, corrected `TRY_ME.md`).

## 2. Answers to the seven points

### 2.1 Too many bones (point 1)

Cause, measured on the 28 shapes with the builder's code (truth = the bone count of the test meshes' truth chains, 609 in total; the per-shape ratio is
the measure, because one tree weighs more than ten blobs in a sum):

| setting (builder's code) | total bones | sum of abs(bones - truth) | shapes within 0.67 to 1.5 x truth | largest bone-to-centre-line distance, median over shapes (local radii) |
|---|---|---|---|---|
| defaults (Bone Length Auto = 3.5 local radii, Straighten 0.5) | 1310 | 705 | 8 | 0.85 |
| Straighten 3.0 only | 1240 | 641 | 8 | 2.08 (20 shapes above 1.5) |
| Bone Length 20 radii only | 873 | 292 | 16 | 0.85 |
| both | 653 | 180 | 20 | 2.08 |

So the **bone length rule is the main cause**: it cuts every straightened segment into pieces of 3.5 LOCAL radii, so a thin limb gets a bone every few
centimetres; the floor of 0.03 x size only stops the thinnest twigs. Straighten 0.5 adds about 5 % (joints for every small wiggle). Junction anchors
(every child chain must hang on a joint) set a floor on trunks and spines in all settings.

**Patch (chains.py, pipeline.py, ops.py):** Auto now sets a bone COUNT per chain, `round(5 x sqrt(chain length / shape size))`, at most one bone per
2 mean radii of the chain and at most 16; the count is reached by splitting the longest straightened segments, and new joints are placed on the centre
line, not on the straight chord. Straighten default 1.0 (was 0.5). The manual factor is now "one bone per N mean radii of the limb" (default 12,
range 1 to 40). The gain 5 was fitted on these 28 shapes (gains 5 / 6 / 7 gave 20 / 16 / 15 shapes within range): not a held-out result.

| mesh | truth bones | builder | patched | largest distance bone chain to centre line, local radii (builder -> patched) |
|---|---|---|---|---|
| tentacle | 6 | 19 | 7 | 0.43 -> 0.67 |
| octopus | 33 | 69 | 35 | 0.99 -> 0.99 |
| tree_bare | 80 | 142 | 99 | 3.97 -> 4.59 (thin twigs, see below) |
| snake_coiled | 14 | 61 | 26 | 1.03 -> 0.92 |
| flower_stalk | 12 | 62 | 27 | 2.32 -> 2.32 |
| squid | 37 | 92 | 32 | 0.89 -> 0.97 |
| giraffe | 23 | 50 | 20 | 1.11 -> 1.11 |
| palm_tree | 34 | 55 | 27 | 0.48 -> 0.92 |
| duck_rubber | 8 | 7 | 10 | 0.22 -> 0.15 |
| teddy_biped | 17 | 21 | 22 | 1.18 -> 1.18 |
| **28 shapes** | | 1310 | **792** | median 0.85 -> 0.89; shapes above 1.5 radii: 5 -> 5 |

Bend measure: every centre-line node a chain was made from, distance to that chain's bone polyline, divided by the node's inside radius (floored at half
the chain's median, tip nodes have a radius near 0); `tests/rv_chains.py`. The tree's 4 to 5 radii are on twigs 1 cm thick (5 cm), present in both
versions: the joint merge closer than 0.7 x the 0.03 x size floor removes bends of thin twigs. Pictures: `pics/final/<mesh>.png` (truth / builder /
patched, three views). Bone Length now answers clearly (28 shapes, Auto off): factor 4 -> 1882 bones, 8 -> 1274, 12 -> 975, 16 -> 842, Auto 792
(builder: 4 -> 1240, 8 -> 1002, 16 -> 883). On fat short shapes the answer is weak by nature (teddy at Detail 0.9: 27 / 26 / 26 for 4 / 12 / 16).
Six new shapes (section 2.4), not used for the fit: mushroom 3 (truth 3, builder 2), T-rex 20 (22, builder 29), bananas 20 (16, builder 22), jellyfish
69 (45, builder 203); chair and trousers stay far off through their chain counts (20 / 30 against 6 / 5).

### 2.2 Glove, snake, hose, robot arm, scarf, teddy (point 2)

| shape | what is wrong | cause | patched? |
|---|---|---|---|
| snake_coiled, hose_loop (also scarf, boot) | 2 chains rooted in the middle | **root choice**: a piece lying on the ground has many ground nodes; "nearest to all of them" is its middle | yes: a piece without junctions is rooted at its lower end (the snake's tail tip, as the truth), a ring at its lowest node where it is cut. Snake, hose, scarf, boot: 1 chain each; verdicts unchanged |
| snake side view "dense cluster" | | **picture** (the coil's layers overlap in a side view) plus 61 bones | bones 61 -> 26 |
| robot_arm_blocks | "stray bone below the mesh" | **root choice**: with two pieces the armature root bone was put at the MEAN of the piece roots, in empty space beside the base; the second piece is the hand block, which the gap rule does not join | root bone now under the biggest piece. The hand block is still its own piece (chain builder / join rule; not patched) |
| scarf_ribbon | looped line in the side view | **picture**: the ribbon waves in Y and Z; the truth line makes the same loop | 2 chains -> 1 (root) |
| glove_hand | crossing lines in the palm, fingers on two hubs, thumb from a palm node | **centre line**: voxel thinning of the flat palm leaves a ladder of short links; the chain builder then follows them | no. Fix for a next round: merge junctions closer than one local radius into one hub before the tree is made |
| teddy_biped | legs and arms leave the body centre line and run diagonally to knee and elbow (no hip or shoulder joint); the spine continues into the left ear, the right ear and snout are side chains; arms not mirrored | **chain builder** (no joint where a child leaves its parent's surface; through-child prefers the ear) and **symmetry** (the arms hang on two spine joints 2 cm apart) | arms paired (.L/.R) by comparing chains without their attach joint (pairs over 28 shapes 12 -> 13, no pair lost). Hip/shoulder joints and the ear: not patched |

### 2.3 Weights (point 3)

Pose: every bone except root bones rotated 20 degrees about its local X (cumulative along each chain), `tests/rv_pose.py`. Stretch = edge length posed /
rest over edges at least 0.1 x the median edge (the plain maximum is shown too); follow = distance between a vertex and where its nearest bone would carry
it rigidly, in that bone's radius, vertices within 1.5 radii of a joint skipped. Pictures: `pics/posed/posed_<mesh>_AUTO.png` (Automatic above, Smooth below,
edges over 1.5 x orange, over 2 x red).

| mesh (patched rig) | Automatic: stretch max / 99.9 %, edges > 2 x | Smooth: stretch max / 99.9 %, edges > 2 x | follow median (radii) Auto / Smooth |
|---|---|---|---|
| tentacle | 1.30 / 1.26, 0 | 1.18 / 1.16, 0 | 0.00 / 0.08 |
| duck_rubber | 1.87 / 1.75, 0 | 8.63 / 6.36, 3.0 % | 0.00 / 0.38 |
| octopus | 4.40 / 2.70, 0.5 % | 44.7 / 17.5, 2.4 % | 0.00 / 0.17 |
| teddy_biped | 1.78 / 1.61, 0 | 10.6 / 5.22, 3.4 % | 0.05 / 0.28 |
| tree_bare | 2.41 / 1.37, 0.02 % (plain max 587) | 2.44 / 1.29, 0.01 % | 0.00 / 0.09 |

The builder's rigs give the same picture (Automatic octopus 4.18, teddy 1.89; Smooth octopus 43.9, teddy 7.27). **Automatic stays the default**; Smooth
tears every fat body (the pictures show red bands round the octopus body and over the whole teddy). The tree's "909" and "146 to 2359" are not torn
skin: the extreme edges have rest lengths of 1 to 41 micrometres (near-duplicate vertices of the tree mesh) and open to 0.3 to 3.6 mm; without edges
under 0.1 x the median edge the tree's worst stretch is 2.3 (builder rig) / 2.4 (patched). The Puppet numbers on the tree are very likely the same
artefact (inferred: same mesh, same weights; not re-measured). Tested fix "a vertex keeps only weights of its own chain, the parent chain and child
chains": worse (octopus 4.4 -> 35.2, duck 1.9 -> 11.9, teddy 1.8 -> 4.7), rejected. Smoothing the Automatic result was not needed and not measured.
**Duck wings**: the wing chain's head sits 8 % of the wing length inside the body; the outer wing carries 0.88 of its weight on the wing chain
(Automatic), the inner wing 0.53 to 0.58 (shared with the body bone that lies close under it). Rotating the wing chain by 30 degrees, 0.89 to 0.90 of
the wing vertices move at least half of a rigid rotation (builder's rig; patched 0.91 to 0.93, two bones per wing); Smooth 0.74 (builder) / 0.87
(patched): with Smooth the inner wing goes to the body capsule, which is nearer than the thin wing capsule. The builder's 0.80 / 0.29 used a different
measure (rigid rotation about the truth wing base); the reason is the same.

### 2.4 Auto shape pick on six new shapes (point 4)

Built with the stage 1 held-out builder's helpers unchanged (`newshapes/build_new.py`): mushroom (wide cap on a short stem), T-rex-like biped (fat
tail, tiny arms), bunch of five bananas, jellyfish (bell, 8 thin tentacles and 4 oral arms hanging to the ground), chair (6 separate touching objects),
trousers (open at waist and ankles). Auto unchanged, scored with the stage 1 rule (`tests/rv_score.py`):

| shape | Auto picks | Auto verdict | Limbs and Sheets | Blob | right pick? |
|---|---|---|---|---|---|
| mushroom | Blob | good | good | good | yes (both good; the cap line leans to one side) |
| trex | Blob | good | unusable (arms lost) | good | yes |
| bananas | Blob | good | good | good | yes |
| jellyfish | Limbs | good | good | unusable (38 ends for 13) | yes |
| chair | Limbs | unusable (5 pieces, seat line partial) | unusable | unusable (51 ends) | both fail |
| trousers | Limbs | clean-up (11 ends for 3) | clean-up | good (2/3 ends, 9 bones) | **no** |

Auto: 4 good / 1 clean-up / 1 unusable; it picked the better method on 5 of 6. The miss is the new "voxel thinning only when it finds at least as
many ends" clause: on open cloth contraction makes fans of ends at the open rims (11), voxel thinning finds the 2 legs. The stage 1 rule ("d") would
have picked Blob here. A next round should treat open meshes (boundary edges) separately or drop the clause for them; one shape is not enough to set it.
Also found: **Detail changed the pick itself**: the octopus loses all eight arms at Detail 0.2 (contraction prunes them, voxel thinning has "too many"
ends), the duck loses its wings at Detail 0.9 (voxel thinning keeps stubs, so contraction is taken). Patched (graph.py): Auto decides at Detail 0.6,
then the picked method runs at the Detail asked for: octopus at 0.2 keeps 8 chains (builder 2), duck at 0.9 keeps the wings (10 chains, builder 2);
cost one more centre-line run (octopus 1.5 -> 1.9 s, tree 2.8 -> 4.2 s). Still open: Detail 0.2 itself prunes real limbs (teddy 1 chain, duck 1 chain).

### 2.5 Puppet pairing in a window (point 5)

`launch_puppet.ps1` had no self-test pass-through: patched (`-SelfTestSeconds N` goes to the Puppet launcher's own flag). Run on a copy of the Puppet
launcher and code (`puppet_copy/`, so nothing is written in the Puppet folder), 4 windows, each quit itself in 18 to 19 s: the builder's teddy and
tentacle rigs and the patched ones. All four: ready, Pose Mode, Puppet Pose tool active, Puppet sidebar tab, no errors; joints 28 / 14 (builder
teddy / tentacle), 29 / 8 (patched). Screenshots: `puppet_copy/screens/launcher_custom_Quick_Rig_*.png`. What an animator will see: the rig's joints as
dots over the mesh, the skin section highlight under the mouse, drag hints at the bottom. Dragging the tentacle tip will work (headless: 0.1 to 1.6 % of
size miss, builder R5). On the teddy the map finds a chest but no limb (arms and legs are "free" chains): no knee or elbow limits, so a leg can fold
backwards; the legs hinge at the belly centre (section 2.2). Window drags themselves were not done (not checked).

### 2.6 TRY_ME as written, real events (point 6)

`live/run_win_rv.ps1` + `live/win_driver_rv.py`: one self-quitting window per run, real mouse clicks at screen positions found by screenshots
(`live/entries.json`), real keys; patched copy, duck, tentacle, teddy. Final runs `results/win_final_*.json`, screenshots `screens/final_*`, `screens/tryme_*`.

| TRY_ME step | result |
|---|---|
| 1. click the mesh; Object menu > Quick Rig from Mesh by clicks | works. **The entry is the last of a long menu: with a mesh selected it is below the bottom of a 1300 x 800 window**; reached with mouse-wheel scrolling of the menu (`screens/tryme_duck_t_hover_QR_ENTRY.png` without scrolling) |
| Ctrl+Z / Ctrl+Shift+Z | work (rig gone, rig back) in every run that made a rig (duck, tentacle, teddy) |
| 2. redo panel (Last button) Shape / Detail by clicks and typed values | changes the rig every time. Duck: Blob 10, Limbs 5, Auto 10, Detail 0.2 -> 3 (wings pruned), 0.9 -> 20 |
| 3. untick Auto Bone Length, Bone Length typed | works; tentacle (at Detail 0.9) 4 -> 16 bones, 16 -> 8. TRY_ME's "try 2 and 8" fitted the old meaning: corrected |
| 4. Weights > Smooth by click | works |
| 4. "rotate the first bone of a limb (**R** twice on a bone)" | **wrong for the Bforartists keymap**: R picks the Scale tool (`screens/tryme_tentacle_t09_R_twice.png`); Ctrl+E rotates. Shift+2 Pose Mode, click a bone, Ctrl+E 30 Enter: mesh follows (teddy leg 84 mm, tentacle 0.5 m) |
| 8. Edit Mode (2), click / Shift+click the chain, Armature menu > Quick Bendy Bone | works with the CURRENT add-on (builder's launcher loaded the older copy in `code_ref/`, which differs in `ops.py`, `recipe.py`, `rig.py`: patched). Then the whole armature switches to B-Bone display, and the Quick Rig bones were 0.2 m wide boxes (B-Bone size left at the default 0.1 m; tentacle radius 0.002 to 0.05 m): patched to half the mean thickness |
| 7. Object menu > Remove Quick Rig after step 8 | **builder's version: greyed out** (bone names changed by Quick Bendy Bone, the rig is recognised by full names); a second Quick Rig run was refused only by a vertex group clash with a misleading message. Patched: Remove works (armature, modifier, groups gone; the bendy shape object `BendyShape.Circle` stays) |
| 5. Symmetry / X-Mirror | not checked in a window (teddy arms were not paired in the builder's version) |
| 6. lamp, shells, two objects; 9. Puppet | 6: not checked in a window (headless two-object test holds); 9: section 2.5 |

### 2.7 Re-runs, claims, code, records (point 7)

**Holds** (builder's number -> review): R1 verdicts Auto 19 / 7 / 2 -> 19 / 7 / 2, per mesh identical (`results/base/scores.json`); bone counts of R2
identical on all 28; operator times tentacle 0.47 -> 0.50 s, duck 0.65 -> 0.64, octopus 1.43 -> 1.44, shell tree 2.29 -> 2.46; R4 checks (second run
refused, undo, redo, Remove, undo of Remove all restore the scene hash exactly) 7 of 7 -> 9 of 9 (tentacle, duck, octopus, shell tree with Smooth and
Automatic, lamp with Rigid), same on the patched copy; register / unregister twice passes; plain Blender evaluates the posed file within 0.0 m on
5 of 5 (tentacle, duck, teddy, shell tree, lamp), add-on not loaded, no custom properties (also patched); duck and tentacle 0.3 m and 1.0 m apart:
2 pieces, one armature, one `root`; 0.1 m: 1 piece.

**Changes** (claims that do not hold or are overstated):
- "Both work in a real window with real simulated events (R7)": the builder's window ran the operator from the Add menu search, but the redo run after
  Ctrl+Z, the pose and Remove were script calls, the Object menu was not clicked. In this review all of TRY_ME's main steps ran with real events (2.6).
- R3 / R5 "extreme stretched edges on the tree (909; 146 to 2359)": degenerate micrometre edges, not visible tearing (2.3).
- "Default is Automatic": holds, and the review's posed numbers make the case stronger (2.3).
- "a second run replaces nothing by surprise": holds on a fresh rig; after Quick Bendy Bone it held only by accident (2.6).
- TRY_ME "R twice", "Bone Length 2 and 8", "duck wings one bone, 80 % / 29 %": corrected in `code_patched/TRY_ME.md`.
- FINDINGS "Puppet ... all 5 rigs were accepted": holds; "no limb found" also holds in the window (2.5).

**Defects the builder's tests did not show**: Detail changes the Auto pick (2.4); Remove and the second-run guard break after Quick Bendy Bone (2.6);
B-Bone display size; launcher loads an old Quick Bendy Bone; Object menu entry off-screen in a small window; nothing visible changes after the click on
the duck (all bones inside the mesh; patched: the armature is drawn In Front; on thin meshes the bones now cover the mesh, a choice for the maintainer);
manual Bone Length on a stub with near-zero inside radius asked for 64 bones (found in the patched rule during this review, fixed with a radius floor).

**Code reading**: every file has a purpose / connection / limits header; 7 of 10 lack the `SPDX-License-Identifier` line the other three have
(`build`, `chains`, `graph`, `pipeline`, `skeleton_contract`, `skeleton_voxel`, `weights`). Menu entries and sidebar buttons have icons, the panel title
has none, the checkbox shows before its label in the redo panel (screenshot), options in the redo panel, one undo step (`REGISTER`, `UNDO`). The rig is
recognised by bone names only (`build.NAME_RE`): a rig with renamed bones is not found by Remove; a next round should store the mesh-to-rig link in
plain data (for example the Armature modifier's name) or accept any armature the mesh's own Armature modifier points to when the bones carry the
`Deform` collection. `ops.LAST_REPORT` is a test hook in shipped code. NATIVE_NEEDS reads plausibly; its C++ times are estimates, as marked.

**Records scan** (`FINDINGS.md`, `TRY_ME.md`, `NATIVE_NEEDS.md`, all `.py`, `.ps1`, `.sh` of the add-on, launchers and tests): no personal names,
e-mail addresses or words about how the work was produced; the only drive paths in the `.md` files are two placeholders in `TRY_ME.md` for "a file of
your own". The launchers contain absolute program and folder paths (code, allowed). Nothing found that must not be published.

## 3. Patch (`code_patch/*.diff`, applied in `code_patched/`)

1. `chains.py`, `pipeline.py`, `ops.py`: bone count per chain (Auto), manual factor per mean radius (default 12, range 1 to 40), Straighten 1.0, a radius
   floor and ceiling for the manual count; mirror pairing compared without the attach joint.
2. `graph.py`: a ground-lying piece without junctions is rooted at its lower end, a ring at its lowest node and cut there; Auto picks the method at
   Detail 0.6, Detail then only prunes.
3. `pipeline.py`: the armature root bone of several pieces sits under the biggest piece.
4. `build.py`: armature In Front; B-Bone display size half the mean thickness; rig recognised by chain prefix (survives Quick Bendy Bone).
5. `launch_user_window.ps1`: loads the current Quick Bendy Bone (`7292_bendy/bfa_quick_bendy`), finds the meshes and that add-on by walking up from its
   own folder. `launch_puppet.ps1`: `-SelfTestSeconds`. `TRY_ME.md`: wording (2.6). Prepared rigs in `code_patched/blend/rigged/` remade with the patch.

Re-run on the copy: chains and verdicts (`results/p5`), weights (`results/pose_patched`), R4 checks, two objects and plain Blender
(`logs/rerun_patched_final.txt`), Quick Bendy Bone then Remove (`tests/rv_bendy_after.py`), windows (2.5, 2.6). Before -> after as in sections 2.1 to 2.6.
Note on the totals in 2.1: "truth" is the bone count of each test mesh's truth chains (`sum of chain nodes - 1`), 609 over the 28 shapes; patched 792
(median ratio per shape 1.25), builder 1310 (1.97).

## 4. What a next round should do (ordered)

1. Teddy-type joints: put a joint where a child chain leaves its parent's surface (hip, shoulder), and let the through-child rule prefer the straight
   continuation over a thick side lobe (head over ear). Measure with the joint error against the truth starts and with a posed leg.
2. Junction clustering: merge junctions closer than one local radius into one hub before the tree is made (glove palm, octopus hub, bananas crown).
3. Puppet pairing: give the automatic map what it needs to see limbs (a mirror pair at one chest joint within its 1 % length tolerance; the patched
   symmetry now produces such pairs on the teddy) and re-check limits in a window with a real drag.
4. Detail scale: 0.2 must not remove legs and wings; calibrate the pruning thresholds of both methods to "limb length in radii".
5. Auto on open meshes (trousers) and rigid assemblies (chair: Rigid Pieces as the default when the selection is several separate objects).
6. Rig recognition by plain data instead of bone names (section 2.7); place the menu entry higher in the Object menu (next to Parent) so it is visible
   without scrolling.
7. Check the bone-count gain on shapes it was not fitted on: the 8 stage 1 held-out shapes are part of the 28 used for the fit; only the 6 new shapes
   of this review are outside it (3 of 4 non-failing ones land within 0.67 to 1.5 x truth).

## 5. Not checked

Symmetry with X-Mirror in a window; Rigid Pieces, the lamp, the shell tree and two unrelated objects in a window; Puppet drags in a window; HiDPI;
plain Blender in a window; Smooth-after-Automatic weights; the builder's joint-placement table beyond the per-mesh values that `rv_score.py` repeats;
NATIVE_NEEDS port estimates; production meshes; whether a rigger agrees with the truth bone counts used as the target.

## 6. Files (relative to this folder)

`REVIEW.md`; `code_orig/bfa_quick_rig/` (unchanged copy), `code_patched/` (hand-over: `bfa_quick_rig/`, `launch_user_window.ps1`, `launch_puppet.ps1`,
`code/launch_user.py`, `blend/rigged/`, `blend/all_meshes.blend`, `TRY_ME.md`), `code_patch/*.diff`; `tests/` (`rv.py`, `rv_chains.py`, `rv_score.py`,
`compare_runs.py`, `rv_pose.py`, `pose_table.py`, `rv_duckwing.py`, `rv_bendy_after.py`, `rv_make_rigged.py`, `dump_mesh.py`, `draw_rigs.py`,
`draw_posed.py`, `truth_stats.py`, `truth_as_result.py`, `patch_*.py`, copies `score_copy.py`, `chains_verdict_copy.py`); `run_bfa.sh`, `run_groups.sh`;
`rerun/` (the builder's R4 / two-object / plain tests on copies); `newshapes/` (builder and 6 shapes with truth); `live/` (window driver, launcher,
`entries.json`, `run_puppet_selftests.ps1`); `puppet_copy/` (copy of the Puppet launcher and code, its screens and logs); `results/`, `pics/`
(`final/`, `chains/`, `posed/`, `newshapes/`), `screens/`, `logs/`.
