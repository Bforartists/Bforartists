# Quick Rig from Mesh (#7301), round 2. Findings

Python add-on `bfa_quick_rig` (hand-over copy in `handover/bfa_quick_rig`), run headless in Bforartists 5.3 (Windows, release build of 14 December) and in plain Blender 5.4 alpha for the file check.
Round 1 (the reviewed hand-over version) is kept in `code_r1/` and is the "before" of every number. The shapes: the 20 test meshes, the 8 held-out shapes and the 6 shapes of the round 1 review (34 shapes, the set of the brief)
and 4 shapes built for this round (`newshapes2/`: a hand with long fingers, a centipede, a coral, a spider; 38 shapes in all). All numbers come from the scripts in `tests/`
(`run_final.sh` re-runs them from the final code; results in `results/`, pictures in `pics/`, window screenshots in `screens/`). Measured is measured; inferred or not checked is marked.
**Every threshold below was fitted to these same shapes: none of the totals is a held-out test.** "Truth" means the truth chains of the test meshes. Distances "in radii" are divided by a local inside radius.

## 0. Short answer

| # | point | result |
|---|---|---|
| 1 | Joints where a limb leaves the body | **fixed** on the six shapes. The first joint of a limb now sits at 1.10 parent radii from the parent's centre line (round 1: 0.00); 86 % of 259 limb starts lie within 0.6 to 1.4 radii of the parent's surface (round 1: none of 274). Unconnected parent link chosen over a connector bone. Distance to the truth surface exit point, teddy 2.45 -> 0.74 and T-rex 4.88 -> 0.74 radii (median). The teddy's spine no longer runs into an ear. Cost: limb root follow in the pose test 0.942 -> 0.888 (section 1). |
| 2 | Merge junctions closer than one radius | **partly**. The rule merges 10 hubs on 4 of 38 shapes (octopus 2, balloon dog 1, spider 3, shell tree 4). On the glove the two palm junctions are 1.9 radii apart (a flat palm has a small inside radius) and are **not** merged; at 2.0 radii the glove merges but the balloon dog loses a leg pair. |
| 3 | Puppet Pose recognises limbs | **fixed for shapes that have limbs**. Teddy 0 -> 4 limbs and 0 -> 2 pinned feet; T-rex, giraffe and balloon dog keep 4 limbs, 1 tail and 2 to 4 pins; duck 2 wings, 1 tail; octopus and tree stay without limbs on purpose. The chest is the head on the teddy and the giraffe (wrong). One Puppet window self-test each on teddy and octopus ran without errors; no drag was done in a window (not checked). |
| 4 | Detail scale | **fixed**. Detail 0.2 keeps the duck's wings (1 chain -> 4) and the teddy's arms and legs (1 chain -> 6 of 8), drops ears, snout and tree twigs (29 -> 6 chains). Default and above unchanged. |
| 5 | Auto on open cloth and on assemblies | **fixed**. Trousers: Blob (30 -> 6 bones, truth 5). Lamp, chair, robot arm: one bone per part (21 / 20 / 6 bones -> 8 / 6 / 3, truth 4 / 6 / 5); rigid weights follow 0.09 -> 0.91 (lamp), 0.00 -> 0.79 (chair), 0.00 -> 0.89 (robot arm). |
| 6 | Recognise the rig by data | **fixed**. Three `bfa_rig_*` properties on the armature data. 8 of 8 meshes: after renaming every bone the second run is still refused and Remove still works (round 1: 0 of 8). Quick Bendy Bone then Remove leaves no shape object. Menu entry moved to Object > Parent, visible without scrolling in a real window. |
| 7 | Bone count on unseen shapes | **checked, one adjustment**. Round 1's rule on the 10 unseen shapes: 5 within 0.67 to 1.5 x truth bones; final code 8 of 10. A floor on the straightening tolerance was added: 29 of 38 shapes within range (round 1: 25 of 38); centipede (1.83) and spider (1.92) stay outside. |
| 8 | Small | **fixed**. SPDX line in every file of the add-on and in the launcher script; `LAST_REPORT` removed; In Front is a redo panel option (default on). |

**What got worse** (numbers in the sections, full list in section 9): limb root follow in the pose test 0.942 -> 0.888 (14 of 38 shapes lower by more than 0.03); the stage 1 verdict scorer calls the lamp worse (usable -> unusable) and the chair's coverage 0.68 -> 0.58;
Puppet chest at the head on teddy and giraffe; the octopus lost its "free" branches in the map; teddy foot drag miss 0.40 -> 0.86 % of size; worst stretched edge on the dragon 8.6 -> 13.6, shell tree 1.5 -> 2.0, snake 1.3 -> 1.4; bend measure on the teddy 1.18 -> 2.35 radii and on 8 other shapes by more than 0.3;
T-rex bones 20 -> 17 (0.91 -> 0.77 of truth); operator time of the shell tree 2.58 -> 3.06 s and the glove 0.86 -> 1.02 s.

## 1. Joints where a limb leaves the body (point 1)

**What was built.** `graph.place_junctions` already found the point where a child limb leaves the volume of its parent (the exit node); round 1 then started the limb on the parent's centre line and the straightening dropped the exit.
Now (`chains.simplify_chain`, `chains.make_bones`) the limb chain starts at the exit node. Three ways to hang it on the body are implemented and chosen by `Options.limb_start`:

- **OFFSET** (chosen): first joint at the exit node; parent = the nearer of the two parent bones next to the attach joint (the bone ending there wins unless the other is nearer by half a radius); `use_connect` off, offset kept. A mirror pair gets the same parent bone.
- **CONNECTOR**: the limb keeps the attach point on the parent's line and the exit node is forced to be a joint: one short bone (a girdle) from the line to the surface, then the limb.
- **CENTRE**: round 1.

**Main chain.** `graph.through_child` continues into the child that carries the most volume beyond the junction (sum of radius squared times length below it, times 1 + 0.25 cos of the turn at inner junctions), instead of the thickest and straightest first stretch.
Two children that are mirror twins (volumes within 70 %, opposite sides of the mirror plane, far points mirror images within one radius) end the chain: both start new chains. The volume rule alone still ran the teddy's spine into one ear (the head is a fork, the two ears carry 149 and 107 in arbitrary units).
The links are decided again after the limbs were re-hung (the volumes change when limbs move).

**Measured, 38 shapes, Automatic weights (`tests/r2_pose.py`: 30 degrees on the first bone of every limb; follow = share of the limb's truth vertices that move at least half a rigid rotation; stay = share of the rest of the mesh that moves less than 1 % of the limb length; about 240 matched limbs):**

| limb start | follow, median of the shape medians | follow, mean of the shape minima | stay median | worst edge stretch, median over shapes | 99.9 % stretch, median | shapes with worst stretch above 3 |
|---|---|---|---|---|---|---|
| round 1 code | 0.942 | 0.718 | 1.000 | 2.09 | 1.71 | 11 |
| CENTRE (round 2 code) | 0.935 | 0.693 | 1.000 | 1.91 | 1.48 | 10 |
| **OFFSET (shipped)** | 0.888 | 0.652 | 1.000 | **1.51** | **1.33** | **4** |
| CONNECTOR (the bone after the connector is turned) | 0.853 | 0.609 | 1.000 | 1.52 | 1.34 | 4 |

The six shapes, before -> after. Limb start distance from the parent's line, in parent radii (median over the shape's limbs): 0.00 -> 1.15 (teddy), 1.08 (T-rex), 1.20 (gingerbread), 1.12 (balloon dog), 1.16 (giraffe), 1.21 (cactus).
Follow 0.91 -> 0.81, 0.90 -> 0.87, 0.94 -> 0.86, 0.86 -> 0.80, 0.87 -> 0.85, 0.94 -> 0.91. Worst stretch 1.8 -> 1.4, 1.9 -> 1.5, 2.0 -> 1.6, 2.6 -> 1.5, 2.0 -> 1.9, 2.5 -> 1.5. Bones 22 -> 20, 20 -> 17, 11 -> 12, 30 -> 25, 20 -> 21, 11 -> 10 (truth 17, 22, 11, 17, 23, 10).
**Why OFFSET:** it smooths the skin (worst stretch median 2.09 -> 1.51, 23 of 38 shapes better by more than 10 %, shapes above 3: 11 -> 4), has one bone less per limb than CONNECTOR and a higher follow (0.888 against 0.853); CONNECTOR bends the same and adds a bone the animator must pose.
**What it costs:** the vertices of a thick limb root inside the body share their weight with the body, so fewer of them move rigidly with the limb bone (follow 0.942 -> 0.888). That is what a hip joint at the surface does; it is a lower number, not a fault.
**Distance to the truth.** The truth chains start on the parent's centre line, so the old joint-error measure (distance to the truth chain start) cannot reward a surface joint. A truth exit point was taken from the truth chains with the same rule (first truth node of the child whose distance to the parent's polyline reaches the parent's radius);
the distance of the nearest found limb start to it, in truth radii of the child: teddy 2.45 -> 0.74 (within one radius: 1 of 7 -> 6 of 7), T-rex 4.88 -> 0.74 (0 of 7 -> 4 of 7), gingerbread 3.84 -> 3.00 (0 of 5 both), balloon dog 3.63 -> 1.87 (1 of 9 -> 0 of 9), giraffe 7.35 -> 4.75, cactus 3.69 -> 1.85.
Over all 38 shapes the median is 6.28 -> 5.41 and the share within one radius 0.09 -> 0.13: **the match to the truth is good on the teddy and the T-rex only**; the giraffe and gingerbread limbs are thin against their parents, so one truth radius is small. The round 1 measure is not shown: it would read worse by construction.
**Bend measure** (largest distance of a bone chain from its centre-line nodes, in local radii): teddy 1.18 -> 2.35 (the ear chain crossing the head), cactus 0.52 -> 0.98, giraffe 1.11 -> 1.47, dragon 1.66 -> 2.16, tree variants up; shapes above 1.5 radii: 7 -> 6. This comes from the surface start and the straightening floor of section 7, not from the hubs.
**Pictures looked at:** `pics/p1_a.png` (teddy, T-rex, giraffe) and `pics/p1_b.png` (balloon dog, gingerbread, cactus): before and after front view and after side view, dotted orange = parent link. Window: the teddy with real events (section 8), `screens/final_teddy_t10_posed.png`.
In them the teddy's spine ends in the head, arms and legs start at the body surface and hang on one spine bone per pair; the cactus arms start at the trunk surface; the gingerbread's head is still not found (round 1 too).

## 2. Junction hubs (point 2)

`graph.merge_hubs`: two junctions (three or more neighbours) joined by a path of two-neighbour nodes shorter than `hub_factor` (1.0) x the larger inside radius become one node at the middle (put on the mirror plane when the shape is symmetric and the hub lies within 0.6 radii of it); repeated until nothing changes.
Merges at factor 1.0: octopus 2, balloon dog 1, spider 3, shell tree 4 (lamp 3, but the lamp is a pieces rig now), all other shapes 0. Effect: shell tree 33 -> 29 ends against the truth's 29 (usable -> good).
The glove: junctions with inside radii 0.0118, 0.0153 and 0.0186 m, 0.029 and 0.036 m apart (ratios 1.90 and 1.91). Factors 1.0 and 1.5: no merge on the glove; 2.0: one merge on the glove, but the balloon dog then merges its two hips into the spine hub and loses a mirror pair (Puppet limbs 4 -> 2).
So the glove palm stays a short ladder: **partly fixed**. Picture `pics/p2_hubs.png` (glove, octopus, bananas): the octopus arms hang on the root stub with one short link each. A local radius for flat parts (the width of the palm, not its half thickness) was not tried.

## 3. Puppet Pose recognises limbs (point 3)

**What the map reads** (`code_ref/automap.py`, read-only copy of the Puppet Pose prototype's automatic map): only the deform bones, their parent links (by parent; a connection is not needed), their head and tail positions and, for the head end only, whether a path bone has vertex weights; the lowest mesh vertex for the ground.
It reads no bone names, no IK settings and no rotation limits: it writes its own joint boxes by class. **No bone settings were set**: plain Blender bone properties are not read by the map.
Rules (header of the file): main path = from the root along the child with the biggest subtree, preferring children in the midline plane (the x of the root joint); chest = a joint of that path that is neither the first nor the last and has at least two branches of at least two bones, ties to the head end;
a branch is a **limb** when another branch with the same number of bones mirrors it about the root's x within 1 % of the longest dimension, a **tail** when all its joints lie in the midline, else **free** (no limits); a leaf whose tip is within 3 % of the longest dimension of the ground is a **foot** pin, when the lowest vertex is within that band.
**What Quick Rig gives it** (shapes with a mirror pair of chains on the main chain): exact mirror pairs on one parent bone (section 1); the main chain snapped to the mirror plane within 2.5 x the symmetry tolerance (a spine 5 mm off the plane made every pair "free");
at least 3 bones on the main chain of a symmetric shape with two or more child chains (a chest must be an inner joint); at least 2 bones on a limb from 1.2 radii on (a branch of one bone is not a limb); the last joint of a leg moved down to the sole (1 % of the size above the lowest point) so the foot tip is inside the ground band.
Role names (`chains.assign_roles`): `spine`, `head` (last bone of a main chain with at least 3 bones), `leg.L`, `arm.L`, `wing.L` (a flat sheet), `tail`, `neck`; at most 3 pairs, otherwise plain `limb.A`. A tree, a tentacle, an octopus and a glove keep `main` / `limb.A`: no roles where there is no mirror pair.

**Headless, the map on rigs made by the operator (`tests/t5_puppet.py` via `run_puppet_all.sh`; round 1 -> round 2):**

| shape | joints | chest | limbs | tail | free | foot pins | worst of 4 tip drags, % of size |
|---|---|---|---|---|---|---|---|
| teddy | 29 -> 27 | spine.003 -> head | 0 -> 4 | 0 -> 0 | 6 -> 2 | 0 -> 2 | 0.40 -> 0.86 |
| T-rex | 26 -> 23 | spine.001 -> spine.001 | 4 -> 4 | 1 -> 1 | 0 -> 0 | 2 -> 2 | 1.64 -> 1.68 |
| giraffe | 26 -> 27 | limb.B.001 -> head | 4 -> 4 | 1 -> 1 | 0 -> 0 | 4 -> 4 | 1.62 -> 1.64 |
| balloon dog | 34 -> 29 | spine.004 -> spine.003 | 4 -> 4 | 1 -> 1 | 0 -> 0 | 2 -> 2 | 1.67 -> 1.86 |
| duck | 14 -> 14 | spine.001 -> spine.001 | 2 -> 2 | 1 -> 1 | 0 -> 0 | 0 -> 0 | 30.4 -> 30.9 |
| octopus | 43 -> 42 | spine.002 -> none | 0 -> 0 | 0 -> 0 | 7 -> 0 | 0 -> 0 | 1.11 -> 1.20 |
| tree | 128 -> 116 | none -> main.004 | 0 -> 0 | 0 -> 1 | 0 -> 4 | 0 -> 0 | 15.1 -> 14.8 (degenerate mesh edges, see the round 1 review) |

Every rig was accepted by the solver (core ready). The round 1 review said "finds no limb on any"; the map did find limbs on the T-rex, giraffe, balloon dog and duck in round 1; it found none on the teddy, the case that mattered.
The chest of the teddy and the giraffe is the head bone: the teddy's two ears are not a mirror pair (the centre line gives one long and one short ear chain), so the head joint has two branches of two bones, as many as the shoulders, and ties go to the head end; the giraffe is similar. Limbs, tail and pins are right.
The octopus: its eight arms all hang on the root bone, which cannot be a chest, so the map has no path joint with branches (it had "free" ones before). No limits either way. The tree now shows a chest and 4 "free" branches (structure the map reads by itself; no limbs, no pins; names stay `limb.A`).
The duck's drag miss of 30 % of size is the same in both rounds (the duck is 0.1 m; cause not investigated).
**One window self-test each on the teddy and the octopus** (`puppet_copy/`, a copy of the Puppet Pose launcher, 18 s each, the launcher's own test flag): ready, Pose Mode, Puppet Pose tool and sidebar tab active, 27 and 42 joints, no errors; screenshots `screens/puppet_selftest_teddy.png` and `_octopus.png`, both looked at (joints as dots, drag hints). No drag in a window: not checked.

## 4. Detail scale (point 4)

**Definition.** The centre-line methods always run at 0.6 or higher (`graph.centre_line` clamps lower values; before, 0.2 made them prune spurs of 6 radii, which took the duck's wings and the teddy's arms). Below 0.6 a leaf limb is removed when its share
sqrt(volume share x length share) of the shape is under 0.078 x ((1 - Detail)^4 - 0.4^4) (`chains.limb_share_threshold`, `prune_small_limbs`). Volume = sum of radius squared times length over the limb (without the attach node, which carries the parent's thick radius); the length share likewise.
So Detail 0 keeps limbs above 0.078, 0.2 above 0.031, 0.4 above 0.008, 0.6 and above everything the centre line found. Shares measured: teddy arm 0.137, leg 0.099, ear stub 0.009, snout 0.011; duck wing 0.046, tail 0.157; glove finger 0.06 to 0.15, stub 0.020; octopus arm 0.09; tree twigs 0.001 to 0.06.
(A first version cut 0.002 at the default and took 10 of the 29 twigs of the dense tree: good -> unusable; the shipped version cuts nothing at 0.6.) The redo panel wording is unchanged.

**Bones / chains at Detail 0.2, 0.6, 0.9 (round 1 -> round 2):**

| shape | 0.2 | 0.6 (default) | 0.9 |
|---|---|---|---|
| duck | 3 / 1 -> 10 / 4 | 10 / 4 -> 10 / 4 | 20 / 10 -> 16 / 10 |
| teddy | 5 / 1 -> 16 / 6 | 22 / 7 -> 20 / 8 | 28 / 10 -> 28 / 10 |
| tree | 99 / 29 -> 29 / 6 | 99 / 29 -> 90 / 29 | 102 / 30 -> 93 / 30 |
| glove | 18 / 5 -> 16 / 5 | 20 / 6 -> 18 / 6 | 31 / 13 -> 29 / 13 |
| octopus | 35 / 8 -> 33 / 9 | 35 / 8 -> 33 / 9 | 33 / 9 -> 33 / 9 |

At 0.2 the teddy keeps spine, both arms and both legs and the long ear chain (6 of 8 truth chains; the snout and the short ear stub go), the duck keeps both wings and the tail, the tree keeps the trunk and its five biggest limbs, the glove drops its stub; the octopus is not changed by Detail (all arms carry 0.07 to 0.09).
Pictures: `pics/detail_r2_a.png` (duck, teddy, glove at 0.2 / 0.6 / 0.9), `pics/detail_r2_b.png` (tree, octopus), `pics/detail_r1_a.png` (round 1: duck and teddy at 0.2 lose their limbs). Window: Detail typed 0.2 and 0.9 in the redo panel with real events: teddy 16 and 28 bones (section 8).

## 5. Auto on open cloth and on assemblies (point 5)

**Open meshes.** `graph.has_boundary`; on an open mesh the Auto rule drops "voxel thinning must find at least as many ends as contraction" (trousers: 11 ends by contraction against the truth's 3, 2 by voxel thinning). Trousers: Blob, usable -> good, 30 -> 6 bones (truth 5). The open tentacle and the boot already took Blob.
**Assemblies.** `pieces.py` (new): 3 to 40 shells, each closed (every edge used twice), touching (triangle boxes overlap when grown by 0.5 % of the size, or the closest vertices are nearer than 0.35 of the thinner shell's smallest box side: the chair's legs are 0.28 of the seat's thickness away, the robot's hand block 0.18 from its forearm, the chair's back and far legs 1.25 and more),
one connected group of at least 3 shells covering at least 60 % of the triangles. Then no centre line is made: one bone per shell, head at the contact point (mean midpoint of the closest vertex pairs), tail at the far end of the shell, unconnected parent link; root = the shell standing on the ground, or the shell touching most others when several stand on it (chair: the seat).
Weights: weight 1 on the shell's bone (`build.bind_pieces`). The 28 open tubes of the shell tree are not an assembly (not closed); two unrelated objects far apart are not either (fewer than 3 shells). A first version took the most-touched shell as the root: the lamp's upper arm touches four parts (overlapping hinges) and turning the lower arm moved the base: fixed by the ground rule.
Shape has a new entry **Separate Pieces** to force it; on a single shell it falls back to Auto.

| shape | bones round 1 -> round 2 (truth) | pose follow median / minimum, Rigid weights, round 1 -> round 2 | stay | worst stretch |
|---|---|---|---|---|
| lamp (7 objects) | 21 -> 8 (4) | 0.09 / 0.00 -> 0.91 / 0.06 (6 of 7 parts matched) | 1.00 | 1.00 |
| chair (6 objects) | 20 -> 6 (6) | 0.00 / 0.00 -> 0.79 / 0.57 | 1.00 | 1.00 |
| robot arm (3 blocks) | 6 -> 3 (5) | 0.00 / 0.00 -> 0.89 / 0.81 | 0.63 -> 1.00 | 1.00 |

Round 1's lamp number 0.09 is reproduced. The measure fits parts badly (hinge cylinders sit across truth chains, one lamp part is not matched), so the picture is the better evidence: `pics/lamp_pose.png`, the bone of the lower arm turned 40 degrees: round 1 moves no vertex, round 2 swings the lower arm, the upper arm and the head about the hinge and leaves the base. The picture was looked at.
**What got worse:** the stage 1 verdict scorer (it rewards a bone along every truth centre line) says lamp usable -> unusable (coverage 0.99 -> 0.96, ends 11 against 2) and chair coverage 0.68 -> 0.58 (unusable before and after); verdict counts over 38 shapes: 27 / 8 / 3 -> 28 / 6 / 4 (good / usable / unusable).
The lamp's 8 bones against 4 truth bones is outside 0.67 to 1.5 (truth counts hinge chains, the rig counts parts). Not checked in a window: lamp, chair, trousers (headless only; the operator ran with every Shape and Weights combination tried, `logs/final_modes.log`).

## 6. Recognise the rig by data (point 6)

The armature data gets `bfa_rig_version` = 1, `bfa_rig_prov` = `kit`, `bfa_rig_origin` = `quick_rig` (convention of `_misc/anim-rig-08-rig-description.md`, section 2.2). Not written: ids on bones, parts (this is only the "made by" tag; the description proper belongs to the rigging add-on).
`build.rig_of` finds the rig through the mesh's Armature modifier and that property; files made by round 1 have no property and are still found by the old name-prefix rule. Remove deletes the groups named after the armature's deform bones (current names), the modifier, the parent, the armature, and every custom shape object no other pose bone uses (and its collection when empty).
**Measured (`tests/r2_checks.py`, operators called with an undo step; 8 meshes: tentacle, duck, octopus, shell tree, lamp, teddy, chair, glove), round 1 -> round 2:** second run refused 8 of 8 -> 8 of 8; after renaming every bone, second run refused 0 of 8 -> 8 of 8; Remove restores the scene exactly after the renaming 0 of 8 -> 8 of 8;
undo, redo, Remove and undo of Remove restore the scene exactly 8 of 8 -> 8 of 8. Quick Bendy Bone then Remove (tentacle): rig found and second run refused in both; Remove leaves `BendyShape.Circle` and its collection in round 1, nothing in round 2.
Plain Blender 5.4 alpha opens the posed files of 6 meshes (tentacle, duck, teddy, lamp, shell tree, chair) and evaluates them with 0.0 m difference; the add-on is not loaded; the three properties stay on the armature data.
**Menu.** The entries are in Object > Parent (below the other parent entries) and in Add > Armature. In a real 1300 x 800 window the Object menu with a mesh selected shows Parent at 455 px from the top, the entries in its sub-menu at 434 and 454 px (`screens/ex2_x2_parent_submenu.png`); in round 1 the entry was below the window edge.
**Time (operator, Automatic weights, Python, seconds), round 1 -> round 2:** tentacle 0.48 -> 0.49, duck 0.77 -> 0.74, octopus 1.55 -> 1.58, shell tree 2.58 -> 3.06, lamp 2.42 -> 0.02, teddy 1.12 -> 1.07, chair 0.20 -> 0.01, glove 0.86 -> 1.02. The shell tree and the glove got slower (the assembly test, the hub merge); the shell tree's 28 open tubes are tested for closed shells before they are dismissed.

## 7. Bone count on unseen shapes (point 7)

Rule of round 1: bones of a chain = round(5 x sqrt(chain length / size of the shape)), at most one bone per 2 mean radii, at most 16; bends add joints. **The 6 shapes of the round 1 review and the 4 built now (truth bones; round 1 rule -> final):**

| shape | truth | round 1 | final | chains found (truth) |
|---|---|---|---|---|
| mushroom | 3 | 3 (1.00) | 3 (1.00) | 1 (2) |
| T-rex | 22 | 20 (0.91) | 17 (0.77) | 6 (8) |
| bananas | 16 | 20 (1.25) | 18 (1.12) | 6 (6) |
| jellyfish | 45 | 69 (1.53) | 59 (1.31) | 12 (13) |
| chair | 6 | 20 (3.33) | 6 (1.00) | 6 parts (6) |
| trousers | 5 | 30 (6.00) | 6 (1.20) | 1 (3) |
| hand with long fingers | 17 | 18 (1.06) | 16 (0.94) | 5 (6) |
| centipede | 41 | 75 (1.83) | 75 (1.83) | 18 (17) |
| coral | 26 | 23 (0.88) | 23 (0.88) | 9 (11) |
| spider | 26 | 61 (2.35) | 50 (1.92) | 9 (9) |

With the round 1 rule 5 of these 10 are within 0.67 to 1.5 (mushroom, T-rex, bananas, hand, coral); jellyfish 1.53 is just outside; chair and trousers fail through their chain counts (3.33, 6.00); the rule did not carry to the thin long limbs of the spider and the centipede (6 to 7 bones on legs the rule meant to give 2 to 4):
the straightening tolerance (1 radius) keeps every wiggle of a limb that is 40 to 100 radii long.
Final code: 8 of the 10 within range (centipede and spider stay outside).
**Adjustment, with a reason:** the straightening tolerance has a floor of 2 % of the chain length, capped at 1.5 radii (`chains.STRAIGHT_LEN_FLOOR`, `STRAIGHT_CAP`). Without the cap the coiled snake and hose leave their coils (bend measure 0.92 -> 2.43 radii). Sweep over all 38 shapes (floor, cap: shapes within range / shapes with a bone chain more than 1.5 radii off its centre line):
none 27 / 6; 1.5 % 30 / 9; 2 % 31 / 10; 3 % 30 / 14; 5 % 31, and the dense tree falls to 49 of 80 bones; 2 % capped at 3 radii 31 / 11; **2 % capped at 1.5 radii (shipped) 29 / 6**. Round 1: 25 / 7.
Final over 38 shapes: bones 1131 -> 996 (truth 816), median ratio 1.25 -> 1.12, shapes within range 25 -> 29, bend measure median 0.84 -> 0.86 radii, 95 % value 0.64 -> 0.63, chain count difference summed over shapes 57 -> 52.
Outside the range now: bicycle (28 / 11), flower stalk (31 / 12), snake (23 / 14), open tentacle (10 / 6), wrench (14 / 9), spider (50 / 26), centipede (75 / 41), lamp (8 / 4), robot arm (3 / 5). The floor was fitted on all 38 shapes (not held out).

## 8. Windows: real events and script calls

**TRY_ME flow, one self-quitting window per run (`live/run_win_r2.ps1`, `live/win_driver_r2.py`), final code, teddy and glove** (`logs/win_final_*.log`, `results/win_final_*.json`, `screens/final_*`).
Real events (simulated mouse clicks at screen positions found by screenshots, and key presses): click on the mesh; click on the Object menu in the header; mouse move onto Parent; click on Quick Rig from Mesh; the Last button (redo panel); clicks on the Shape drop-down and its entries (Blob, Limbs and Sheets, Auto); typed Detail 0.2 and 0.9; the Auto Bone Length checkbox; typed Bone Length 4 and 16; Weights > Smooth;
Ctrl+Z and Ctrl+Shift+Z; click on a bone; Shift+2 (Pose Mode); click on the bone; Ctrl+E, 30, Enter; key 2 (Edit Mode); click and Shift+click on the bones of the chain; click on the Armature menu and its Quick Bendy Bone entry; key 1; click on the mesh; Object > Parent > Remove Quick Rig.
Script calls: registering the two add-ons, solid shading, view all and the first undo push at the start; reading the scene state and the last operator's properties; screenshots; quitting. The renaming test of section 6 is a script call (data API), not a window test.
**Result: teddy 13 of 13 checks pass, glove 12 of 13.** The failure on the glove: the Shift+click on the middle of the limb bone selected `main.008`, a bone drawn over it in front view, instead of `limb.K.001` (the chain selection check); Quick Bendy Bone still ran and Remove still worked. A test-click ambiguity, not an add-on fault (inferred).
Observed: Detail typed 0.2 gives 16 bones on the teddy and 16 on the glove, 0.9 gives 28 and 29; Ctrl+Z removes the rig and Ctrl+Shift+Z brings the last redo result back; turning the first bone of a leg (`leg.001.R`, the hip joint at the body surface) by 30 degrees moves the mesh (largest move 44 mm); Remove also removes the bendy shape object.
The redo panel's new option In Front is listed in the last operator's properties (`in_front`); it was not clicked. **Not run in a window:** Separate Pieces (lamp, chair), the trousers, the shell tree, symmetry with X-Mirror, a rename in the Outliner.
**Puppet Pose: two windows** (section 3). **Launcher self-test** (`launch_user_window.ps1 -Mesh teddy -SelfTestSeconds 6`): the operator ran in the window, 20 bones, no errors, Object > Parent and Add > Armature menu types present (script run, not real events).

## 9. R1 to R4 again: what got worse

R1 (centre-line verdicts, stage 1 rule, 38 shapes): 27 good / 8 usable / 3 unusable -> 28 / 6 / 4. Better: trousers usable -> good, shell tree usable -> good. Worse: lamp usable -> unusable, chair coverage 0.68 -> 0.58 (both are pieces rigs now; the scorer does not know parts). Robot arm usable both (coverage 0.92 -> 1.00).
R2 (bones and chains): bones 1131 -> 996 (truth 816); shapes within 0.67 to 1.5 x truth bones 25 -> 29 of 38. Worse: T-rex 20 -> 17 bones (0.91 -> 0.77); bend measure median 0.84 -> 0.86 and larger by more than 0.3 radii on teddy 1.18 -> 2.35, cactus 0.52 -> 0.98, giraffe 1.11 -> 1.47, dragon 1.66 -> 2.16, hose 1.15 -> 1.46, snake 0.92 -> 1.49, scarf 0.86 -> 1.42,
dense tree 4.51 -> 8.13, shell tree 4.76 -> 5.98 (the trees' twigs are 1 cm thick: 8 radii is 8 cm); better by more than 0.3: flower stalk 2.32 -> 1.10, jellyfish 1.90 -> 1.42, spider 3.59 -> 2.32, bare tree 4.59 -> 2.38, low-poly duck 0.76 -> 0.38. Shapes above 1.5 radii: 7 -> 6. Every shape: `results/R2_chain_table.txt`.
R3 (pose): follow median of medians 0.942 -> 0.888; mean of minima 0.718 -> 0.652. Shapes with follow lower by more than 0.03: balloon dog 0.86 -> 0.80, centipede 0.96 -> 0.90, coral 0.81 -> 0.75, dragon 0.95 -> 0.78, duck 0.83 -> 0.66, low-poly duck 0.83 -> 0.71, flower stalk 1.00 -> 0.82, gingerbread 0.94 -> 0.86, hand with long fingers 0.90 -> 0.83,
hose loop 0.27 -> 0.06 (a ring: the test turns a bone "a third of the way", the number means little), robot arm 1.00 -> 0.89 (pieces rig, see section 5), starfish 0.94 -> 0.87, teddy 0.91 -> 0.81, bare tree 0.96 -> 0.88. Worst stretch worse: dragon 8.6 -> 13.6, shell tree 1.5 -> 2.0, snake 1.3 -> 1.4; 99.9 % stretch worse by more than 5 %: none;
worst stretch better by more than 10 %: 23 of 38. Weights: Automatic stays the default (Smooth was not re-measured).
R4: undo, redo, Remove and undo of Remove restore the scene exactly 8 of 8 (round 1 8 of 8); plain Blender 6 of 6 within 1e-5 m (0.0 m); register and unregister twice passes (inside `r2_checks.py`); operator times in section 6 (shell tree 2.58 -> 3.06 s and glove 0.86 -> 1.02 s slower; lamp and chair faster). The two-objects test of round 1 (duck and tentacle 0.3 m apart: 2 pieces, one armature, one root) was not re-run: not checked.
Puppet map: teddy chest spine.003 -> head, giraffe limb.B.001 -> head, octopus free 7 -> none, teddy drag miss 0.40 -> 0.86 % of size, balloon dog 1.67 -> 1.86, tree chest none -> main.004.

## 10. Not checked

A drag in a Puppet Pose window; Separate Pieces, the trousers, the shell tree, symmetry with X-Mirror and an Outliner rename in a window; the In Front checkbox by click; HiDPI; plain Blender in a window; production meshes; whether a rigger agrees with the truth bone counts;
the Puppet duck drag miss (30 % of size, same in round 1); the two-objects test of round 1; C++ speed (the times in NATIVE_NEEDS.md are estimates); a held-out test of any threshold of this round; a flat-palm local radius for hubs; Smooth weights re-measured on the new rigs.

## 11. Files (relative to this folder)

`handover/` (add-on `bfa_quick_rig/`, `launch_user_window.ps1`, `launch_puppet.ps1`, `code/launch_user.py`, `blend/` with the five re-made rigged files and `all_meshes.blend`, `TRY_ME.md`); `FINDINGS_R2.md`; `NATIVE_NEEDS.md`; `tests/` (round 2: `r2_pose.py`, `r2_checks.py`, `r2_bendy.py`, `r2_plain_save.py`, `r2_modes.py`, `rv_chains.py`, `rv_score.py`, `cmp_chains.py`,
`pose_table.py`, `make_tables.py`, `lamp_pose.py`, `dbg_*.py`, drawing scripts; round 1 scripts it builds on); `run_final.sh`, `run_puppet_all.sh`, `run_bfa.sh`; `results/` (`tables.txt` is the source of the tables above); `pics/`; `screens/`; `logs/`; `live/` (window driver and launchers); `code_r1/` (round 1 add-on);
`code_ref/` (copies of the Puppet map and of Quick Bendy Bone that the tests use); `newshapes2/` (the four new shapes with truth); `puppet_copy/` (copy of the Puppet launcher for the self-tests); `raw/` (cached centre lines); `dump/` (mesh dumps for the pictures).
