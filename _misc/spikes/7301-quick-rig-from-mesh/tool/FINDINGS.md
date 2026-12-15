# Quick Rig from Mesh (#7301), stage 2: the tool. Findings

Python add-on `bfa_quick_rig` (folder `bfa_quick_rig`), run headless in Bforartists 5.3 (Windows, release build), 28 shapes: the 20 test meshes and the 8 held-out shapes of the stage 1 review.
All numbers were measured by the scripts in `tests\` (results in `results\`, pictures in `pics\`, window screenshots in `screens\`). Inferred or not checked is marked. Distances "in truth radii"
are divided by the radius of the truth centre line at that place. The Auto thresholds, the 0.03 x size bone floor, the stub rule and the join limit were fitted to these same 28 shapes: **none of the totals below is a held-out test.**

## 0. Short answer

- Select mesh objects, Object menu or Add > Armature or sidebar Tool tab: `object.bfa_quick_rig_from_mesh` makes one armature (connected chains, bone collection `Deform`), vertex groups named after the bones and an Armature modifier, in one undo step, with the redo panel
  (Shape, Detail, Bone Length Auto or factor, Max Bones, Straighten, Root, Weights, Symmetry). `object.bfa_quick_rig_remove` takes it away again. Both work in a real window with real simulated events (R7).
- Centre line verdicts (stage 1 rule, no picture overrides): **Auto 19 good / 7 clean-up / 2 unusable of 28**. The stage 1 cross-check ("d") scored 20 / 7 / 1 on the same rule. Contraction alone 18 / 5 / 5, voxel alone 13 / 5 / 10 (stage 1: 19 / 4 / 5 and 15 / 3 / 10). So Auto v2 is **not better** than the stage 1 pick by this rule: it is one mesh worse (the bare tree, see R1), better in chain counts and in time.
- Joint placement (weak point 1), 173 truth junctions: median error 1.09 -> 0.68 truth radii, share within 1 radius 0.45 -> 0.57; the mean error only 2.26 -> 2.07. It helps the thick-part cases (cactus 1.12 -> 0.72, squid 1.09 -> 0.12, glove max 1.47 -> 0.90 on contraction) and hurts some (bicycle max 4.7 -> 12.8, balloon dog max 2.4 -> 4.1 in Auto).
- Weights: every vertex of all 28 meshes has weights (0 zero-weight vertices) and, after normalising, sums of 1. **Blender's Automatic weights beat my Smooth weights**: follow median 0.94 against 0.85, worst-edge stretch median 2.1 against 7.2. Default is therefore Automatic with a fall-back to Smooth (it fell back once: the 241k-triangle tree).
- Fails: the dragon (wing membranes), the gingerbread head, squid fins, wrench ring, duck wings carry only part of the wing (one bone per fat lobe), lamp Rigid Pieces follow the wrong bone on several parts, one stray bone under the robot arm, the tree's Automatic weights have a few extreme edges (stretch 146 to 2359 on four limbs in the Puppet drag test, 909 in the 30 degree test), Puppet Pose's automatic map finds the chest on 2 of 5 rigs and no limb pairs.

## R1. Centre-line verdict, Auto, with the joint-placement measure

Method: `tests\t2_all.py` runs `pipeline.analyse` (Auto, defaults) on each mesh, the graph after clean-up (rooted trees, junctions placed, cycles cut) is scored with the shared scorer and the verdict rule of the stage 1 review (`tests\score_all.py`; rule: good = no missed truth chain, at most 2 extra, right number of pieces; clean-up = no main part missing, extra at most max(8, half the truth chains)). "Joint median / max": for each truth chain that starts at a real branch point of the truth graph, the distance from that point to the nearest branch point of the rig (a joint where 3 or more bones meet), in truth radii at that place. The shared scorer does not see this.

| mesh | method picked | coverage | ends found/truth | verdict (rule) | extra | joint median / max (truth radii) |
|---|---|---|---|---|---|---|
| balloon_dog | voxel | 0.96 | 13/8 | usable | 5 | 0.25 / 4.11 |
| bicycle_frame | contraction | 0.99 | 10/4 | usable | 6 | 2.38 / 12.83 |
| boot_open | voxel | 1.00 | 3/2 | good | 1 | - |
| cactus | voxel | 1.00 | 4/4 | good | 0 | 0.30 / 0.48 |
| dragon | contraction | 0.72 | 22/12 | unusable | 13 | 8.64 / 16.03 |
| duck_rubber | voxel | 0.85 | 4/4 | good | 0 | 0.12 / 0.12 |
| duck_rubber_lowpoly | voxel | 0.93 | 4/4 | good | 0 | 0.04 / 0.04 |
| flower_stalk | contraction | 0.97 | 8/7 | good | 1 | 1.79 / 2.46 |
| gingerbread | contraction | 0.93 | 5/5 | usable | 0 | 0.10 / 0.13 |
| giraffe | voxel | 0.99 | 7/6 | good | 1 | 0.19 / 0.23 |
| glove_hand | voxel | 0.99 | 7/6 | good | 1 | 1.09 / 1.09 |
| hose_loop | voxel | 1.00 | 2/0 | good | 2 | - |
| lamp_desk | contraction | 0.99 | 10/2 | usable | 8 | - |
| octopus | voxel | 1.00 | 8/9 | good | 0 | 0.47 / 0.47 |
| palm_tree | contraction | 0.95 | 8/8 | good | 0 | 2.38 / 2.38 |
| robot_arm_blocks | voxel | 0.88 | 4/2 | usable | 2 | - |
| scarf_ribbon | contraction | 1.00 | 2/2 | good | 0 | - |
| snake_coiled | voxel | 1.00 | 2/2 | good | 0 | - |
| squid | contraction | 0.92 | 12/13 | usable | 0 | 0.12 / 6.33 |
| starfish | contraction | 1.00 | 5/5 | good | 0 | 0.42 / 0.42 |
| tail_fluffy | voxel | 1.00 | 2/2 | good | 0 | - |
| teddy_biped | contraction | 1.00 | 8/7 | good | 1 | 0.34 / 0.61 |
| tentacle | voxel | 0.98 | 2/2 | good | 0 | - |
| tentacle_open | voxel | 1.00 | 4/2 | good | 2 | - |
| tree_bare | contraction | 0.89 | 29/29 | unusable | 0 | 2.99 / 9.39 |
| tree_bare_dense | contraction | 0.98 | 29/29 | good | 0 | 1.57 / 4.45 |
| tree_bare_shells | contraction | 0.99 | 33/29 | usable | 4 | 0.27 / 1.23 |
| wrench | voxel | 1.00 | 4/2 | good | 2 | 0.52 / 0.72 |


Counts by method (same rule, no picture overrides): Auto 19 / 7 / 2; contraction only 18 / 5 / 5; voxel only 13 / 5 / 10. The two unusable in Auto: the dragon (coverage 0.72, wing membranes as in stage 1) and `tree_bare` (contraction: 29 of 29 ends and 29 chains against 28, but one thin truth twig, `limb_4_b1_t0`, is covered 0.42, which the rule counts as a missing main part; stage 1 had set this verdict to clean-up by looking at the picture). With voxel thinning the tree is "clean-up" (38 ends for 29, 33 chains). I chose the contraction result for trees: it has the right number of chains, 3 to 13 s less time, but its thin twig lines lie off the centre by a few twig radii.

**Auto rule (changed from stage 1, `graph.centre_line`).** Contraction first; more than 12 end points: keep it and do not run voxel thinning; otherwise run voxel thinning and take it when E_c <= E_v <= E_c + max(3, E_c / 4). Stage 1 rule: E_v <= 2 E_c + 4 (tied 74 / 74 on the shell tree and took the worse graph). Reason for "not fewer": when voxel thinning finds fewer ends than contraction (teddy 5 against 7, octopus 8 against 9) contraction already has all the limbs and is the cleaner graph. Not shown on held-out meshes.

**Joint placement, before and after** (`results\R1_joint_auto.md`, `R1_joint_limbs.md`; "before" = stage 1 graph nodes, hubs kept; same raw centre lines, only the steps switched):

| set | what | median (truth radii) | mean | share within 1 radius |
|---|---|---|---|---|
| Auto, 173 junctions | before | 1.09 | 2.26 | 0.45 |
| | junction placement only (child re-attached where it leaves the parent's volume) | 1.09 | 1.87 | 0.47 |
| | junction placement + node centring (`refine_centre`, contraction graphs only) | 0.68 | 2.07 | 0.57 |
| contraction only, 173 junctions | before | 1.10 | 2.33 | 0.41 |
| | both | 0.76 | 2.29 | 0.55 |

Per mesh (contraction only, before -> after both): cactus median 1.12 / max 1.51 -> 0.72 / 0.98 (both arm junctions within 1 radius); squid 1.09 -> 0.12; flower 3.03 -> 1.79; giraffe 0.65 -> 0.31; glove max 1.47 -> 0.90; dragon 9.84 -> 8.64 (still wrong); bicycle max 4.66 -> 12.83 and balloon dog max 4.43 -> 15.07 (worse: node centring moves nodes in fat blobs, which is why it is not used on voxel graphs and the balloon dog is picked as voxel in Auto).
What the stage 1 review named: the cactus arm junctions were 1.5 to 1.8 trunk radii too high; with contraction only they are now 0.72 / 0.98 truth radii off (the truth radius there is 0.091 m); in Auto the cactus is taken from voxel thinning (0.30 / 0.48). Teddy ears and glove thumb: the teddy's six junctions are within 0.61 truth radii (median 0.34); the glove (Auto picks voxel) has 1.09 / 1.09 with 1 of 5 within one radius: **the glove thumb is still off** in Auto.
Honest reading: the placement rule of the brief (nearest point of the parent line to where the child leaves the parent's volume) alone moved very little (it is right for horizontal branches only: an oblique branch's nearest axis point lies r / tan(angle) above its real base). The version in the tool extends the child's line back from the leaving point and takes where it comes closest to the parent line, and adds the centring of nodes; together they give the numbers above.

**Weak point 2, unrelated objects.** `tests\t7_two_objects.py`: duck and tentacle 0.3 m apart: 2 pieces, 0 joins, one armature with one `root` bone; 1.0 m apart: 2 pieces; 0.1 m (overlapping): 1 piece. The lamp (7 touching or overlapping objects) is 1 piece, the 28-shell tree is 1 piece (stage 1 contraction joined everything regardless of distance). Rule: pieces are joined when their meshes touch (per-shell BVH trees grown by 0.25 x radius that overlap) or the gap between their centre lines minus the radii is at most 1.0 x the smaller piece's thickness (this joins the robot arm's blocks, which have gaps of 0.86 of their thickness). The robot arm picked as voxel in Auto still has one stray 2-node piece under its base (`robot_arm_blocks`: 2 chains): not joined.
**Weak point 3, chains through junctions.** Found chains / truth chains: tree 29 / 28, shell tree 33 / 28, palm 8 / 8, octopus 8 / 9, starfish 5 / 5, cactus 3 / 3 (table R2). The stage 1 builder cut at every junction (55 pieces for the tree).

## R2. Chains, bones, pictures

Found chains and bones against the truth chains and the artist's bones (`sum of truth chain nodes - 1`). Pictures: `pics\auto_sheet_orig.png`, `pics\auto_sheet_heldout.png` (front and side per mesh: mesh grey, bones blue, joints green, root orange, truth line brown), one sheet per mesh with a top view in `pics\auto\`. I looked at all of them.

| mesh | triangles | method | found chains / truth chains | bones / artist bones |
|---|---|---|---|---|
| balloon_dog | | BLOB | 12 / 10 | 35 / 17 |
| bicycle_frame | | LIMBS | 9 / 11 | 73 / 11 |
| boot_open | | BLOB | 2 / 2 | 5 / 4 |
| cactus | | BLOB | 3 / 3 | 13 / 10 |
| dragon | | LIMBS | 22 / 16 | 90 / 40 |
| duck_rubber | | BLOB | 4 / 6 | 7 / 8 |
| duck_rubber_lowpoly | | BLOB | 4 / 6 | 8 / 8 |
| flower_stalk | | LIMBS | 8 / 7 | 62 / 12 |
| gingerbread | | LIMBS | 4 / 6 | 10 / 11 |
| giraffe | | BLOB | 6 / 8 | 50 / 23 |
| glove_hand | | BLOB | 6 / 6 | 22 / 21 |
| hose_loop | | BLOB | 2 / 1 | 33 / 9 |
| lamp_desk | | LIMBS | 10 / 4 | 24 / 4 |
| octopus | | BLOB | 8 / 9 | 69 / 33 |
| palm_tree | | LIMBS | 8 / 8 | 55 / 34 |
| robot_arm_blocks | | BLOB | 2 / 3 | 9 / 5 |
| scarf_ribbon | | LIMBS | 2 / 1 | 24 / 10 |
| snake_coiled | | BLOB | 2 / 1 | 61 / 14 |
| squid | | LIMBS | 11 / 13 | 92 / 37 |
| starfish | | LIMBS | 5 / 5 | 26 / 15 |
| tail_fluffy | | BLOB | 1 / 1 | 6 / 5 |
| teddy_biped | | LIMBS | 7 / 8 | 21 / 17 |
| tentacle | | BLOB | 1 / 1 | 19 / 6 |
| tentacle_open | | BLOB | 4 / 1 | 27 / 6 |
| tree_bare | | LIMBS | 29 / 28 | 142 / 80 |
| tree_bare_dense | | LIMBS | 29 / 28 | 142 / 80 |
| tree_bare_shells | | LIMBS | 33 / 28 | 151 / 80 |
| wrench | | BLOB | 4 / 4 | 34 / 9 |


Reading: simple tubes get one chain (truth 1) but 2 to 3 chains where the voxel graph keeps a short fork at the base (tentacle_open 4 chains, snake 2, hose 2 because a ring is cut). Bone counts are above the artist's bones on thin things (tree 142 against 80, squid 92 against 37, octopus 69 against 33): the bone length rule is 3.5 local radii with a floor of 0.03 x size, and Straighten 0.5. Duck 7 bones against 8, teddy 21 against 17, glove 22 against 21. Pictures: the duck wings and tail are found, the head chain is one bone; the teddy has legs, arms, head and one ear; the dragon's wings are stars of short chains; the lamp has stray bones across its hinge cylinders; the snake and the hose are rooted in the middle (ground nodes of a flat shape).

## R3. Weights and the pose test

Method (`tests\t3_pose.py`): rig with `pipeline` + `build` (not the operator, so the Automatic fall-back is counted), check every vertex, then rotate the first bone of every child chain by 30 degrees about its local X and compare with the truth chains of the test mesh. A found chain is matched to the truth chain whose tip is nearest. *follow* = share of the limb's truth vertices (the truth chain and everything below it) that move at least half of what a rigid rotation about the bone head gives; *stay* = share of the rest of the mesh (not within 2 truth radii of the limb start) that moves less than 1 % of the limb length; *stretch* = largest ratio of edge length after / before, over the whole mesh. A mesh with a single chain (tentacle, tail, scarf) is tested on a bone a third of the way along. "Limbs tested" counts matched chains: it is 1 to 10, so the medians rest on few limbs.

Smooth (own weights, version 2: bones that share a joint blend with weight exp(-gap difference / tau), tau = 0.5 x the thinner radius):

| mesh | vertices | zero weight | sum != 1 | limbs tested | follow median / min | stay median / min | worst edge stretch (max / 99.9 %) | Automatic fell back |
|---|---|---|---|---|---|---|---|---|
| balloon_dog | 4502 | 0 | 0 | 8 | 0.80 / 0.00 | 1.000 / 0.650 | 7.4 / 3.4 | no |
| bicycle_frame | 7998 | 0 | 0 | 3 | 1.00 / 0.95 | 0.999 / 0.617 | 22.4 / 7.6 | no |
| boot_open | 3808 | 0 | 0 | 1 | 0.33 / 0.33 | 1.000 / 1.000 | 7.7 / 2.4 | no |
| cactus | 8002 | 0 | 0 | 2 | 0.85 / 0.79 | 0.995 / 0.991 | 3.6 / 2.0 | no |
| dragon | 14980 | 0 | 0 | 7 | 0.84 / 0.24 | 1.000 / 0.886 | 54.2 / 13.5 | no |
| duck_rubber | 4002 | 0 | 0 | 3 | 0.29 / 0.29 | 1.000 / 0.813 | 5.7 / 3.8 | no |
| duck_rubber_lowpoly | 202 | 0 | 0 | 3 | 0.32 / 0.29 | 1.000 / 0.831 | 1.7 / 1.7 | no |
| flower_stalk | 14999 | 0 | 0 | 6 | 0.99 / 0.18 | 0.829 / 0.127 | 7.5 / 1.6 | no |
| gingerbread | 4002 | 0 | 0 | 3 | 0.77 / 0.73 | 1.000 / 1.000 | 6.5 / 3.2 | no |
| giraffe | 7002 | 0 | 0 | 5 | 0.81 / 0.79 | 1.000 / 0.643 | 15.0 / 6.5 | no |
| glove_hand | 5002 | 0 | 0 | 4 | 0.84 / 0.71 | 0.999 / 0.994 | 31.5 / 16.6 | no |
| hose_loop | 2672 | 0 | 0 | 1 | 1.00 / 1.00 | 0.853 / 0.853 | 38.7 / 26.6 | no |
| lamp_desk | 1288 | 0 | 0 | 7 | 0.08 / 0.02 | 1.000 / 0.679 | 11.2 / 8.1 | no |
| octopus | 7002 | 0 | 0 | 7 | 0.78 / 0.74 | 1.000 / 0.872 | 25.3 / 9.6 | no |
| palm_tree | 10002 | 0 | 0 | 6 | 0.87 / 0.81 | 0.984 / 0.976 | 7.1 / 1.7 | no |
| robot_arm_blocks | 246 | 0 | 0 | 2 | 0.72 / 0.45 | 0.500 / 0.000 | 7.2 / 7.2 | no |
| scarf_ribbon | 4994 | 0 | 0 | 1 | 1.00 / 1.00 | 1.000 / 1.000 | 2.1 / 1.2 | no |
| snake_coiled | 3614 | 0 | 0 | 1 | 1.00 / 1.00 | 1.000 / 1.000 | 1.2 / 1.2 | no |
| squid | 7002 | 0 | 0 | 10 | 0.85 / 0.81 | 1.000 / 0.625 | 17.7 / 6.4 | no |
| starfish | 4502 | 0 | 0 | 4 | 0.80 / 0.57 | 0.999 / 0.951 | 22.2 / 9.3 | no |
| tail_fluffy | 2942 | 0 | 0 | 1 | 1.00 / 1.00 | 1.000 / 1.000 | 1.4 / 1.3 | no |
| teddy_biped | 6002 | 0 | 0 | 6 | 0.72 / 0.14 | 1.000 / 0.951 | 7.7 / 4.2 | no |
| tentacle | 2322 | 0 | 0 | 1 | 1.00 / 1.00 | 1.000 / 1.000 | 1.2 / 1.1 | no |
| tentacle_open | 2233 | 0 | 0 | 1 | 1.00 / 1.00 | 1.000 / 1.000 | 1.2 / 1.1 | no |
| tree_bare | 15249 | 0 | 0 | 27 | 0.91 / 0.09 | 1.000 / 0.952 | 4.0 / 1.3 | no |
| tree_bare_dense | 120543 | 0 | 0 | 27 | 0.95 / 0.82 | 1.000 / 0.999 | 4.7 / 1.1 | no |
| tree_bare_shells | 11045 | 0 | 0 | 27 | 0.99 / 0.95 | 1.000 / 0.998 | 2.5 / 1.4 | no |
| wrench | 2999 | 0 | 0 | 1 | 1.00 / 1.00 | 1.000 / 1.000 | 5.6 / 3.5 | no |
| **28 meshes** | | 0 | 0 | | median of medians 0.85 | 1.000 | median 7.2 / 3.3 | 0 |

Automatic (Blender's bone heat; the groups are normalised afterwards so that every vertex sums to 1; the fall-back to Smooth is counted):

| mesh | vertices | zero weight | sum != 1 | limbs tested | follow median / min | stay median / min | worst edge stretch (max / 99.9 %) | Automatic fell back |
|---|---|---|---|---|---|---|---|---|
| balloon_dog | 4502 | 0 | 0 | 8 | 0.86 / 0.03 | 0.990 / 0.650 | 2.6 / 1.7 | no |
| bicycle_frame | 7998 | 0 | 0 | 3 | 1.00 / 0.98 | 0.998 / 0.625 | 7.8 / 4.8 | no |
| boot_open | 3808 | 0 | 0 | 1 | 0.42 / 0.42 | 1.000 / 1.000 | 1.4 / 1.4 | no |
| cactus | 8002 | 0 | 0 | 2 | 0.94 / 0.90 | 0.998 / 0.997 | 2.5 / 1.6 | no |
| dragon | 14980 | 0 | 0 | 7 | 0.90 / 0.24 | 0.991 / 0.792 | 8.6 / 3.1 | no |
| duck_rubber | 4002 | 0 | 0 | 3 | 0.80 / 0.80 | 1.000 / 0.859 | 2.2 / 1.9 | no |
| duck_rubber_lowpoly | 202 | 0 | 0 | 3 | 0.84 / 0.83 | 1.000 / 0.636 | 2.0 / 1.9 | no |
| flower_stalk | 14999 | 0 | 0 | 6 | 1.00 / 0.29 | 0.829 / 0.120 | 1.9 / 1.3 | no |
| gingerbread | 4002 | 0 | 0 | 3 | 0.94 / 0.89 | 1.000 / 1.000 | 2.0 / 1.5 | no |
| giraffe | 7002 | 0 | 0 | 5 | 0.89 / 0.88 | 1.000 / 0.652 | 2.1 / 1.9 | no |
| glove_hand | 5002 | 0 | 0 | 4 | 0.89 / 0.77 | 0.989 / 0.941 | 4.6 / 3.3 | no |
| hose_loop | 2672 | 0 | 0 | 1 | 1.00 / 1.00 | 0.837 / 0.837 | 12.2 / 11.6 | no |
| lamp_desk | 1288 | 0 | 0 | 7 | 0.14 / 0.04 | 1.000 / 0.258 | 2.3 / 2.2 | no |
| octopus | 7002 | 0 | 0 | 7 | 0.95 / 0.93 | 0.974 / 0.870 | 4.0 / 2.3 | no |
| palm_tree | 10002 | 0 | 0 | 6 | 0.93 / 0.92 | 0.993 / 0.992 | 3.0 / 1.7 | no |
| robot_arm_blocks | 246 | 0 | 0 | 2 | 0.68 / 0.55 | 1.000 / 1.000 | 1.1 / 1.1 | no |
| scarf_ribbon | 4994 | 0 | 0 | 1 | 1.00 / 1.00 | 1.000 / 1.000 | 1.3 / 1.3 | no |
| snake_coiled | 3614 | 0 | 0 | 1 | 1.00 / 1.00 | 1.000 / 1.000 | 1.4 / 1.1 | no |
| squid | 7002 | 0 | 0 | 10 | 0.90 / 0.86 | 1.000 / 0.625 | 5.9 / 3.2 | no |
| starfish | 4502 | 0 | 0 | 4 | 0.93 / 0.74 | 1.000 / 0.998 | 2.4 / 2.1 | no |
| tail_fluffy | 2942 | 0 | 0 | 1 | 1.00 / 1.00 | 1.000 / 1.000 | 1.5 / 1.4 | no |
| teddy_biped | 6002 | 0 | 0 | 6 | 0.89 / 0.30 | 0.990 / 0.967 | 2.1 / 1.8 | no |
| tentacle | 2322 | 0 | 0 | 1 | 1.00 / 1.00 | 1.000 / 1.000 | 1.4 / 1.3 | no |
| tentacle_open | 2233 | 0 | 0 | 1 | 1.00 / 1.00 | 1.000 / 1.000 | 1.4 / 1.3 | no |
| tree_bare | 15249 | 0 | 0 | 27 | 0.96 / 0.11 | 1.000 / 0.954 | 909.2 / 1.2 | no |
| tree_bare_dense | 120543 | 0 | 0 | 27 | 0.95 / 0.82 | 1.000 / 0.999 | 4.7 / 1.1 | tree_bare_dense |
| tree_bare_shells | 11045 | 0 | 0 | 27 | 1.00 / 0.97 | 1.000 / 1.000 | 1.6 / 1.2 | no |
| wrench | 2999 | 0 | 0 | 1 | 1.00 / 1.00 | 1.000 / 1.000 | 1.7 / 1.6 | no |
| **28 meshes** | | 0 | 0 | | median of medians 0.94 | 1.000 | median 2.1 / 1.7 | 1 |

Smooth version 1 (blend within 1.2 radii of a joint along the bone), for the record, 28 meshes: follow median of medians 0.93, stay 1.000, worst stretch median 14.3 / 4.9 (max / 99.9 %). Version 2 lowered the stretch (7.2 / 3.3) and lowered the follow (0.85), mostly on the duck (wings 0.49 -> 0.29): a flat wing is one thin bone and the body bone is closer to most of its vertices. Neither Smooth reaches the Automatic numbers.

Findings: (1) 0 vertices without weights and 0 vertices with sums other than 1 on all 28 meshes for Smooth; Blender's raw automatic weights do NOT sum to 1 (thousands of vertices per mesh): `bind_automatic` normalises the bone groups, after which the check passes. (2) Automatic needed the fall-back once (tree_bare_dense, 120k vertices after evaluation: some vertices had no weight); it handled the loose-shell tree, the open tentacle and the open boot without fall-back. (3) Rigid Pieces on the lamp and the robot arm: stretch 1.00, but follow 0.09 (lamp) and 0.63 (robot): the majority vote picks one bone per shell and for several hinge parts it is not the bone the truth chain assigns: **fails** as a general rule for lamps. (4) The worst edges: Smooth 54 on the dragon, 31 octopus, 33 starfish (hard border where an arm leaves a fat body about a joint deep inside it), Automatic 2.1 median but one 909 on `tree_bare`.

## R4. Time, undo, remove, second run, plain Blender, register

**Time per step** (Python, one process per mesh, nothing of mine running beside, whole operator without the redraw; `tests\t4_timing.py`, `results\R4_timing.md`):

| mesh | triangles | method | bones | total (s) | centre line | other analysis | armature | weights (own) | groups, parent, modifier |
|---|---|---|---|---|---|---|---|---|---|
| balloon_dog | 9000 | BLOB | 35 | 0.66 | 0.57 | 0.05 | 0.001 | 0.01 | 0.03 |
| bicycle_frame | 16000 | LIMBS | 73 | 1.42 | 1.17 | 0.14 | 0.002 | 0.03 | 0.07 |
| boot_open | 7511 | BLOB | 5 | 0.52 | 0.46 | 0.02 | 0.001 | 0.00 | 0.03 |
| cactus | 16000 | BLOB | 13 | 1.55 | 1.45 | 0.03 | 0.001 | 0.01 | 0.06 |
| dragon | 29996 | LIMBS | 90 | 10.76 | 10.34 | 0.23 | 0.002 | 0.08 | 0.11 |
| duck_rubber | 8000 | BLOB | 7 | 0.65 | 0.60 | 0.02 | 0.001 | 0.00 | 0.03 |
| duck_rubber_lowpoly | 400 | BLOB | 8 | 0.26 | 0.24 | 0.02 | 0.001 | 0.00 | 0.00 |
| flower_stalk | 29998 | LIMBS | 62 | 26.02 | 25.71 | 0.15 | 0.002 | 0.05 | 0.11 |
| gingerbread | 8000 | LIMBS | 10 | 0.63 | 0.57 | 0.03 | 0.001 | 0.00 | 0.03 |
| giraffe | 14000 | BLOB | 50 | 1.33 | 1.17 | 0.08 | 0.002 | 0.02 | 0.05 |
| glove_hand | 10000 | BLOB | 22 | 0.78 | 0.69 | 0.04 | 0.001 | 0.01 | 0.03 |
| hose_loop | 5344 | BLOB | 33 | 0.27 | 0.22 | 0.02 | 0.001 | 0.01 | 0.02 |
| lamp_desk | 2544 | LIMBS | 24 | 2.21 | 2.17 | 0.03 | 0.001 | 0.00 | 0.01 |
| octopus | 14000 | BLOB | 69 | 1.43 | 1.23 | 0.13 | 0.002 | 0.03 | 0.05 |
| palm_tree | 20000 | LIMBS | 55 | 2.46 | 2.23 | 0.11 | 0.002 | 0.03 | 0.08 |
| robot_arm_blocks | 480 | BLOB | 9 | 0.15 | 0.14 | 0.01 | 0.001 | 0.00 | 0.00 |
| scarf_ribbon | 9984 | LIMBS | 24 | 1.77 | 1.68 | 0.05 | 0.001 | 0.01 | 0.04 |
| snake_coiled | 7224 | BLOB | 61 | 0.45 | 0.36 | 0.05 | 0.002 | 0.01 | 0.03 |
| squid | 14000 | LIMBS | 92 | 2.26 | 2.01 | 0.15 | 0.003 | 0.03 | 0.05 |
| starfish | 9000 | LIMBS | 26 | 0.89 | 0.80 | 0.05 | 0.001 | 0.01 | 0.04 |
| tail_fluffy | 5880 | BLOB | 6 | 0.39 | 0.35 | 0.02 | 0.001 | 0.00 | 0.01 |
| teddy_biped | 12000 | LIMBS | 21 | 0.92 | 0.82 | 0.04 | 0.001 | 0.01 | 0.05 |
| tentacle | 4640 | BLOB | 19 | 0.47 | 0.42 | 0.03 | 0.001 | 0.00 | 0.01 |
| tentacle_open | 4403 | BLOB | 27 | 0.53 | 0.46 | 0.04 | 0.001 | 0.00 | 0.02 |
| tree_bare | 30494 | LIMBS | 142 | 2.61 | 1.89 | 0.50 | 0.004 | 0.12 | 0.09 |
| tree_bare_dense | 241082 | LIMBS | 142 | 24.65 | 21.78 | 0.98 | 0.004 | 0.97 | 0.92 |
| tree_bare_shells | 21708 | LIMBS | 151 | 2.29 | 1.06 | 1.09 | 0.004 | 0.07 | 0.06 |
| wrench | 5998 | BLOB | 34 | 0.63 | 0.57 | 0.03 | 0.001 | 0.01 | 0.02 |


The centre line dominates everywhere: contraction 0.1 to 2.7 s up to 30k triangles, 22 s at 241k; voxel thinning 0.1 to 1.5 s on blob-sized shapes. Where Auto runs both (shapes with 12 ends or fewer) the flower costs 26 s (voxel thinning on 30k triangles with fine leaves; stage 1 measured 32 s for it alone) and the dragon 10.8 s (contraction alone). Weights, armature, vertex groups together are under 0.3 s up to 30k triangles and about 2 s at 120k vertices. C++ timings: not measured.

**Checks** (`tests\t4_checks.py`, undo pushed as the interface does; tentacle, duck, octopus, shell tree, lamp with Rigid Pieces; first three also Smooth): the operator runs; **a second run on the same mesh is refused with a message and the scene hash is unchanged** (7 of 7); **Ctrl+Z (`ed.undo`) restores the scene exactly** (hash of objects, matrices, parents, modifiers, vertex groups, vertex positions, weights, bones) 7 of 7; redo restores the result exactly 7 of 7; **Remove restores the scene exactly** (same hash as before the run) 7 of 7, and undoing the Remove gives the rig back 7 of 7; register and unregister twice: passes (operator and panel gone after unregister).
**Plain Blender** (5.4 alpha daily, `tests\t4_plain_save.py` / `t4_plain_check.py`): rig saved from Bforartists with random rotations on every bone, evaluated posed vertices compared after opening in plain Blender: **maximum difference 0.0 m on 7 of 7 meshes** (tentacle, duck, octopus, tree, shell tree, teddy, lamp; first version of the comparison had a vertex order mismatch on the 28-object tree, fixed in the test, not in the add-on); no custom properties on armature or meshes; the add-on is not loaded in plain Blender.

## R5. Puppet Pose pairing

Setup (`tests\t5_puppet.py`, a copy of the puppet code in `code_ref\puppet_code`): `automap.auto_map` (the map `-Map auto` uses), `Core.setup(map)`, then dragging up to 4 tips by 25 % of the shape size (up and forward) with the solver, resting like the window timer, reading the miss and the mesh. **All 5 rigs were accepted** with no change to the rigs: deform bones, a parent chain, no naming needed. The solver has one joint per map joint (map joints = bones merged into joints plus one tip joint per chain end).

| rig | bones | map joints | solver joints | chest found | branches (limb / tail / free) | drags: tip miss % of size (worst) | worst edge stretch (max) |
|---|---|---|---|---|---|---|---|
| tentacle | 19 | 14 | 14 | None | 0 / 0 / 0 | 1.2 | 1.3 |
| duck_rubber | 7 | 11 | 11 | None | 0 / 0 / 0 | 28.2, 5.8, 11.1, 11.1 | 1.3, 2.2, 3.4, 3.3 |
| teddy_biped | 21 | 28 | 28 | spine.001 | 0 / 0 / 6 | 0.4, 0.4, 1.6, 0.1 | 3.0, 2.8, 2.3, 3.0 |
| octopus | 69 | 67 | 67 | spine.002 | 0 / 0 / 7 | 0.3, 0.1, 0.1, 0.2 | 5.1, 4.0, 4.5, 6.1 |
| tree_bare | 142 | 156 | 156 | None | 0 / 0 / 0 | 1.1, 0.6, 10.7, 15.5 | 146.2, 2358.9, 497.4, 641.5 |


What the map misses: **no "limb" is found on any of the five** (the map pairs a limb with a mirror limb of the same length within 1 % of the size and needs a chest with two or more limb branches on the main path; "chest" found on the teddy and the octopus only; the teddy's two arms are 6 "free" chains, the octopus's 7 arms "free"). Not found: the duck's chest (a 4-bone rig with two wings from one joint), the tentacle (no limbs by nature), the tree (binary junctions: never two limbs at one path joint). "Free" chains get no joint limits, so drags work but the poses are not limited. Hinges and foot pins: none (the rigs have no foot detection beyond the 3 % ground band). The tip miss is small (0.1 to 1.6 % of the size) on the tentacle, teddy, octopus and the first two tree tips; **the duck misses by 5.8 to 28 %** (a 7-bone rig, wings and head are single bones that cannot reach 25 % of the size), and two high tree tips miss by 10.7 and 15.5 %. Edge stretch: 1.3 to 6.1 on the first four rigs; **146 to 2359 on the tree** (the extreme edges come from the Automatic weights of the tree, also 909 in R3). Not checked: whether the maintainer finds the puppet drags usable on these rigs (a window test), and the pairing with the `.L/.R` names (the map does not read names; mirror pairing is by position).

## R6. Bendy pairing (a copy of the sister prototype in `code_ref\bfa_quick_bendy`, main folder state of the day)

`tests\t6_bendy.py`: convert the whole chain of the tentacle rig and of the tail rig, and the child chain `limb.D` (10 bones, 1.5 m) of the tree, through `armature.bfa_quick_bendy_bone` with undo pushed; vertices evaluated before and after.

| rig | bones converted | converted to | rest pose max vertex move | tip control moved sideways by 15 % of the chain: share of vertices near the tip that follow (>= 25 % of the offset) | far vertices moved |
|---|---|---|---|---|---|
| tentacle | 19 | one bendy bone + 2 controls | 1.4e-6 m | 1.00 (mean move 0.21 m of 0.21 m) | 0 |
| tail | 6 | one bendy bone + 2 controls | 2.1e-7 m | 1.00 (0.108 of 0.109 m) | 0 |
| tree limb D | 10 | one bendy bone + 2 controls | 9.5e-7 m | 1.00 (0.226 of 0.229 m) | 0 |

The mesh still follows and the rest pose does not move (all below 2e-6 m on chains of 0.7 to 1.5 m). For the plain chains, rotating the last bone gave 0.52 (tail) and 0.55 (tree) follow with a smaller mean move; the tentacle's plain-bone number (0.0) is a test fault (the last bone in the name list is not the tip bone): not used. Not checked: converting a chain with branches attached (a limb that has child limbs), Ctrl+Z after the conversion on a Quick Rig (R4 covers the Quick Rig operators only).

## R7. Live window

`live\run_win.ps1` + `live\win_driver_qr.py`: one self-quitting window per run (own PID, watchdog on exactly that PID, private settings, `--factory-startup --enable-event-simulate`), real events: Shift+A, typing "quick rig" in the menu search, Enter; the **Last panel** of the top bar (this build's redo panel) opened with a real click, Shape and Detail changed with real clicks and typed text; real Ctrl+Z and Ctrl+Shift+Z; Pose Mode with a limb rotated; Remove. Screenshots in `screens\` (`duck_*.png`, `tree_*.png`, `octopus_*.png`), logs `logs\win_*.log`, results `results\win_*.json`. All checks passed on **duck and tree (all_ok = True, 2 of 2 runs without a crash)**; the octopus run (8 checks) passed after the fix below.
- Add menu search found "Armature > Quick Rig from Mesh" and ran it; the redo panel clicks changed the rig: duck 7 / 7 / 4 bones, tree 142 / 142 / 148, octopus 70 / 11 / 69; Ctrl+Z after three redo changes removed the rig completely, Ctrl+Shift+Z brought back the last result; a 40 degree rotation of a limb moved the mesh (duck 0.066 m, tree 1.0 m, octopus 0.16 m); Remove took armature, modifier and groups.
- **Bug found by the window test and fixed:** the operator's poll required a selected mesh. The redo panel checks the poll in the state AFTER the operator (the armature is selected then), so the first version's redo panel did nothing (bones stayed 69 / 69 / 69). The poll now accepts any selected object and `execute` reports "Select one or more mesh objects". Scripted `ed.undo_redo` with changed properties also did not re-run the operator before the fix.
- Not checked in a window: the Object menu entry by a click (only Add menu search; the entry is in the Object menu by `VIEW3D_MT_object.append`, seen in the self-test as registered), a second window run in plain Blender, the sidebar buttons by a click, HiDPI scale.
- Launcher self-tests (`launch_user_window.ps1 -Mesh duck -SelfTestSeconds 6`, `-Mesh all`): both ran the operator in the window (7 bones, FINISHED, 0.7 s), took the screenshots `screens\selftest_*.png` and quit; the dry run of `launch_puppet.ps1 -Rig duck` prints the Puppet command with `-Map auto -Priority -Armature "duck_rubber Rig"`. The Puppet window itself was not started.

## What was not checked

Production meshes (non-manifold, flipped normals, huge scenes, meshes with Subdivision or Mirror modifiers before the Armature modifier); a mirror plane other than the middle of the box; Detail values other than 0.2, 0.3, 0.6, 0.9; rig description of `_misc/anim-rig-08` (skipped, as allowed); the 28 shapes as a held-out test (thresholds were set looking at them); C++ time and memory; whether a rigger agrees with the verdicts; plain Blender for the live window; the Puppet window by hand; HiDPI.

## Files

`bfa_quick_rig\` (add-on: `skeleton_contract.py`, `skeleton_voxel.py`, `graph.py`, `chains.py`, `weights.py`, `build.py`, `pipeline.py`, `ops.py`, `ui.py`), `launch_user_window.ps1`, `launch_puppet.ps1`, `TRY_ME.md`, `NATIVE_NEEDS.md`,
`blend\rigged\` (duck, tree, teddy, octopus, tentacle, tail), `blend\all_meshes.blend`, `tests\`, `live\`, `results\` (R1_table, R1_joint_*, R2_table, R3_tables, R4_timing, R5_table, win_*.json, per-mesh jsons), `screens\`, `pics\`, `code_ref\` (copies: puppet code, Quick Bendy Bone, weights version 1).
