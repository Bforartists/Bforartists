# Review: three centre-line methods compared (Quick Rig from Mesh, #7301, stage 1)

Independent review of `m1_voxel` (voxel thinning), `m2_spheres` (inside spheres) and `m3_contract` (mesh contraction).
Everything below was re-run from copies of the code in `code/`, headless in Bforartists, scored with a copy of the shared
scorer. Numbers are measured unless marked "inferred" or "estimate".

## 1. Verdict and recommendation

**Recommendation for the next stage: build Quick Rig from Mesh on mesh contraction (m3), and add voxel thinning (m1) as a
second path for fat, blob-like shapes, chosen per mesh. Drop the sphere method (m2).**
In plain words: contraction is the only method that gives a clean line through flat things (a scarf, starfish arms,
palm fronds, flower leaves), through trees made of separate tubes, through a desk lamp made of seven objects and
through open meshes, and it makes the fewest, tidiest chains. It was good or usable after a small clean-up on 25 of
the 28 test shapes. Its weak spot is fat side lobes on blobs: the rubber duck loses both wings at every Detail
setting, the gingerbread man its head, and on thick shapes the joints drift (the cactus arms join the trunk 15 cm too
high, the teddy's ears start at the neck). Voxel thinning is the
opposite: it finds the duck's wings and the teddy's limbs where they belong, but it fills every flat part with hundreds
of stray branches (scarf 1100 end points for 2, palm tree 591 for 8). Running both and keeping the voxel result only
when it is not much bushier than the contraction result ("d" below) gave 20 good, 7 usable after clean-up and 1
unusable of 28 shapes; the cleaner, cheaper version that decides from a thickness test before running anything ("a")
gave 18 / 7 / 3. Neither handles a dragon's wing membranes, and both pick rules were tuned on few blob meshes.
The sphere method lost on almost every class (16 of 28 unusable) and is the slowest. Remeshing first ("b") is not worth
it: it breaks open meshes and spends 12 s decimating the tree.

Status: **ready with warnings** for the next stage (graph to chains, Python prototype). Warnings: (1) contraction's
joints on thick parts drift (cactus arms 1.5 to 1.8 trunk radii too high, glove thumb at the wrist, teddy ears at the
neck), which the shared scorer does not see; (2) contraction
joins unrelated objects into one graph; (3) its vertex-to-node map is not a usable skin (section 9); (4) the voxel
path's duck result flips with a small triangulation change; (5) all defaults, both pick rules and my verdict rule were
set with these meshes in view, and the eight new shapes are the only outside test.

Verdict counts (a rigger's view: good = usable as it is; clean-up = usable after a few deletes, one joint moved or one short end bone added;
unusable = a main part missing, joints badly wrong, or many deletes). Details and rule in section 4.

| set | m1 voxel | m2 spheres | m3 contraction | b remesh + m3 | a classifier pick | d cross-check pick |
|---|---|---|---|---|---|---|
| 20 test meshes | 12 / 3 / 5 | 8 / 2 / 10 | 12 / 6 / 2 | 12 / 5 / 3 | 15 / 4 / 1 | 15 / 5 / 0 |
| 8 held-out shapes | 3 / 0 / 5 | 2 / 0 / 6 | 3 / 4 / 1 | 5 / 1 / 2 | 3 / 3 / 2 | 5 / 2 / 1 |
| all 28 | 15 / 3 / 10 | 10 / 2 / 16 | 15 / 10 / 3 | 17 / 6 / 5 | 18 / 7 / 3 | 20 / 7 / 1 |

(good / clean-up / unusable. "d" was written after the held-out results of m1 and m3 had been seen, so its held-out
row is not a clean test; "a" took its threshold from the 20 meshes only.)

### Failure classes (holds or fails, with the number; ends = found / truth end points)

| class | m1 voxel | m2 spheres | m3 contraction | b remesh + m3 |
|---|---|---|---|---|
| Blobs (duck, duck low poly, teddy, balloon dog) | holds: duck 4/4, low poly 4/4, teddy 5/7 (one ear), balloon 9/8. Fragile: duck wings lost in 1 of 3 re-triangulations | fails: duck 13/4 with one wing missing, low poly 28/4 | fails: duck and low poly 2/4 (no wings); teddy 7/7 with ears and head starting at the neck hub (clean-up); balloon holds 8/8 | fails as m3 on the duck (2/4); teddy 5/7 (ears missing) |
| Flat sheets (starfish, scarf, flower leaves, glove palm; held-out gingerbread, palm, squid fins, dragon) | fails: starfish 78/5, scarf 1100/2, flower 4866/7, gingerbread 98/5, palm 591/8; glove palm holds 7/6 | fails: 121/5, 495/2, 427/7, 275/5, 711/8; glove 54/6 | holds: 5/5, 2/2, 8/7, palm 8/8, gingerbread 4/5 (head short), glove 6/6 (palm hub); fails: dragon membranes (coverage 0.70) | holds as m3 (6/5, 4/2, 8/7, 9/8); dragon fails |
| Intersecting loose shells (tree_bare_shells, 28 shells) | topology holds (1 piece, coverage 1.00) but 74/29 ends: 45 stubs on the trunk | fails: 6 pieces, 167/29 | holds: 1 piece, 32/29, coverage 0.99 | holds: 29/29, coverage 0.94 |
| Several rigid objects (lamp 7 objects, robot arm 3 blocks) | robot holds 3/2; lamp fails 164/2 (base disc and shade are sheets) | fails: lamp 116/2 in 5 pieces, robot 168/2 | holds: robot 2/2; lamp 9/2 (short stubs across hinges), coverage 0.98 | lamp 9/2, robot 4/2 |
| Open meshes (tentacle_open, held-out boot_open) | holds: 4/2 (short fork at the open base), boot 2/2 | holds: 2/2, boot 3/2 | holds: 2/2; boot line runs up the back wall | **fails**: 163/2 and 72/2 (the remesh turns the open surface into a hollow wall) |
| Dense (tree_bare_dense, 241k triangles) | holds: 38/29, 13.4 s, 1.2 GB | 40/29 but 6 pieces, 4.7 s | holds: 29/29, 25.3 s | 29/29, coverage 0.88, 15.3 s |
| Re-triangulated (a third of the flat edges rotated, 7 meshes) | tubes hold; duck 4/4 -> 2/4; tree 43 -> 50 ends | tree 2 -> 7 pieces; others hold | tree coverage 0.88 -> 0.82, teddy 7/7 -> 5/7; tubes hold | holds: tree 29/29 and 0.94 both times |
| Cycles (hose loop; held-out bicycle frame, wrench ring) | holds all three (bicycle: plus a clutter of stubs on the saddle) | hose holds; bicycle loops kept but saddle clutter, wrench fails | hose and bicycle hold; wrench ring collapses into lines inside the hole | holds all three |
| Unrelated objects (duck and tentacle 0.3 m and 1 m apart, one call) | holds: 2 pieces | holds: 2 pieces | **joins them** into 1 piece | joins them |

## 2. What was done

1. Re-ran all three at their defaults on the 20 meshes, one Bforartists process per mesh and method, in sequence,
   3 runs each (median time). Graphs are identical in all 3 runs. Scored with the shared scorer.
2. Built 8 held-out shapes with ground truth (`heldout/build_heldout.py`: the mesh builder's helpers copied unchanged,
   new shapes at the end): giraffe, gingerbread man (14 mm thick), palm tree with 7 fat fronds, squid (mantle, 2 thin
   fins, 8 arms, 2 long tentacles), bicycle frame (2 closed loops), combination wrench (flat, ring end = a loop, open
   jaw), dragon (body, 4 legs, 2 wings with 6 mm membranes on finger tubes), boot with an open top. All single shells;
   the builder's checks: truth inside the mesh for 1391 of 1392 checked nodes, radius within 25 % on 702 of 714 checked nodes (5 more are end effects).
   Pictures: `heldout/pics/`.
3. Verdict per mesh and method from the pictures plus a fixed rule (section 4).
4. Combinations, all with real runs: (b) contraction on a voxel-remeshed union; (a) a thickness classifier that picks
   m1 or m3 per mesh; (d) a cross-check that runs m1 and m3 and picks by bushiness.
5. Graph to chains on tree, duck, octopus, teddy.
6. Claims: re-triangulation, two unrelated objects, m3 one-step ablation, m3 vertex-to-node map against simple
   baselines, m1 memory, m2 snake and shells.

Machine: 16 cores, shared: at the start 27 % CPU load from other programs (another review's short test windows ran
during these runs). The 3 runs of each mesh differ by at most about 10 %.

## 3. Holds: the records' numbers, re-run

All scorer numbers of all three records reproduce exactly: 60 of 60 mesh-method pairs, largest difference in coverage,
mean distance, ends, branches and pieces = 0. My times are lower than every record (the records were measured on a
busier machine). Columns: coverage, ends found/truth, pieces; time in seconds, record / review median of 3.

| mesh | tris | m1 cov, ends f/t, comps | m1 s record / review | m2 cov, ends, comps | m2 s record / review | m3 cov, ends, comps | m3 s record / review |
|---|---|---|---|---|---|---|---|
| duck_rubber | 8000 | 0.85, 4/4, 1 | 0.36 / 0.17 | 0.87, 13/4, 1 | 2.11 / 0.95 | 0.73, 2/4, 1 | 0.61 / 0.46 |
| tree_bare | 30494 | 1.00, 43/29, 1 | 22.16 / 12.43 | 1.00, 32/29, 2 | 9.65 / 4.70 | 0.88, 29/29, 1 | 2.74 / 2.14 |
| tree_bare_shells | 21708 | 1.00, 74/29, 1 | 14.82 / 11.36 | 0.99, 167/29, 6 | 8.83 / 4.79 | 0.99, 32/29, 1 | 1.40 / 1.14 |
| tree_bare_dense | 241082 | 1.00, 38/29, 1 | 15.53 / 13.37 | 0.99, 40/29, 6 | 8.70 / 4.70 | 0.97, 29/29, 1 | 31.05 / 25.28 |
| tentacle | 4640 | 1.00, 2/2, 1 | 0.33 / 0.30 | 1.00, 2/2, 1 | 0.46 / 0.31 | 1.00, 2/2, 1 | 0.23 / 0.16 |
| snake_coiled | 7224 | 1.00, 2/2, 1 | 0.18 / 0.15 | 1.00, 2/2, 1 | 0.53 / 0.37 | 1.00, 2/2, 1 | 0.28 / 0.21 |
| tail_fluffy | 5880 | 1.00, 2/2, 1 | 0.14 / 0.12 | 1.00, 2/2, 1 | 0.61 / 0.34 | 1.00, 2/2, 1 | 0.34 / 0.24 |
| hose_loop | 5344 | 1.00, 0/0, 1 | 0.10 / 0.10 | 1.00, 0/0, 1 | 0.38 / 0.23 | 1.00, 0/0, 1 | 0.16 / 0.13 |
| octopus | 14000 | 1.00, 9/9, 1 | 0.61 / 0.61 | 1.00, 8/9, 1 | 4.81 / 2.77 | 1.00, 9/9, 1 | 0.93 / 0.73 |
| starfish | 9000 | 1.00, 78/5, 1 | 0.43 / 0.44 | 1.00, 121/5, 1 | 2.44 / 1.77 | 0.99, 5/5, 1 | 0.60 / 0.47 |
| glove_hand | 10000 | 0.99, 7/6, 1 | 0.19 / 0.15 | 1.00, 54/6, 1 | 2.43 / 1.52 | 0.84, 6/6, 1 | 0.74 / 0.57 |
| cactus | 16000 | 1.00, 4/4, 1 | 0.13 / 0.16 | 1.00, 5/4, 1 | 4.97 / 3.01 | 0.90, 4/4, 1 | 1.71 / 1.40 |
| teddy_biped | 12000 | 0.96, 5/7, 1 | 0.16 / 0.16 | 0.92, 7/7, 1 | 1.93 / 1.13 | 1.00, 7/7, 1 | 0.94 / 0.68 |
| balloon_dog | 9000 | 0.96, 9/8, 1 | 0.26 / 0.16 | 0.96, 8/8, 1 | 1.61 / 0.80 | 0.91, 8/8, 1 | 0.61 / 0.42 |
| flower_stalk | 29998 | 1.00, 4866/7, 1 | 40.02 / 31.86 | 1.00, 427/7, 1 | 8.71 / 5.20 | 0.96, 8/7, 1 | 2.36 / 1.56 |
| lamp_desk | 2544 | 1.00, 164/2, 1 | 3.19 / 2.87 | 0.93, 116/2, 5 | 1.72 / 1.03 | 0.98, 9/2, 1 | 0.13 / 0.11 |
| scarf_ribbon | 9984 | 1.00, 1100/2, 1 | 1.73 / 1.43 | 1.00, 495/2, 1 | 5.57 / 3.49 | 1.00, 2/2, 1 | 0.82 / 0.64 |
| duck_rubber_lowpoly | 400 | 0.93, 4/4, 1 | 0.33 / 0.24 | 0.99, 28/4, 1 | 0.31 / 0.22 | 0.68, 2/4, 1 | 0.04 / 0.03 |
| tentacle_open | 4403 | 1.00, 4/2, 1 | 0.42 / 0.33 | 1.00, 2/2, 1 | 0.45 / 0.30 | 1.00, 2/2, 1 | 0.22 / 0.16 |
| robot_arm_blocks | 480 | 0.99, 3/2, 1 | 0.09 / 0.10 | 1.00, 168/2, 2 | 2.20 / 1.48 | 1.00, 2/2, 1 | 0.06 / 0.05 |
| **sum of times** | | | 101 / 76 | | 68 / 39 | | 46 / 37 |

Held on the claims checked (record -> review):

- m1 "one connected graph": 1 piece on all 20 meshes and all 8 held-out shapes; two unrelated objects 0.3 m and 1 m
  apart stay 2 pieces (bridging is limited to 4 x the sum of the end radii). Memory: record 1.0 to 1.1 GB peak for
  5.6 M voxels; review 1.11 GB (tree, 5.6 M voxels), 1.20 GB (dense tree, 5.4 M), 1.20 GB (flower, 6.0 M): about 10 %
  higher than written, same order.
- m2 "snake does not merge": ends 2/2, coverage 1.00, found-to-truth mean 0.00 and max 0.15 radius, so no link
  crosses between passes. Shells: +5 pieces and +138 ends, exactly as written.
- m3 ablation (one contraction step instead of 40): tree 0.99 (record 0.99), cactus 1.00 (1.00), teddy 0.64 (0.64),
  flower 0.86 (0.86), balloon 0.83 (0.83), glove 0.80 (0.80), low poly duck 0.61 (0.61). Table in section 9.
- m3 vertex-to-node "same chain" shares: tentacle 1.00, balloon 0.86, octopus 0.78, glove 0.58, teddy 0.59, duck 0.43
  (record 1.00 / 0.86 / 0.78 / 0.58 / 0.58 / 0.43). The numbers hold; what they mean does not (section 9).
- m3 "not stable under a change of triangulation": confirmed with a different re-triangulation (tree coverage 0.82,
  teddy 5/7 ends).

## 4. Per-mesh verdicts (what a rigger gets)

Rule (`chains_verdict.py`, `verdicts.py`; the first version counted only far-away chains and was written before the
numbers were read; after the first table the end-count term and the half-the-chains allowance for trees were added,
because sheet fill lies inside a sheet's truth radius and was not counted): extra = the larger of
(found chains that lie mostly more than one truth radius from the truth) and (found ends minus truth ends);
misses = truth chains covered below 0.5. Good: no miss, extra at most 2, right number of pieces. Clean-up: no main
part missing (minor parts: chains named ear, fin or head, i.e. ears, fins and the short head chain beyond the neck,
such as the duck's beak or the cookie's head), extra at most 8 or half the truth chains, pieces off by at most 2.
Unusable: anything else. I then looked at every picture (`compare/<mesh>.png`); where the picture disagreed with the
rule I changed the verdict, marked with *, reasons below the tables. A pick column (a, d) takes the verdict of the
method it picked.

20 test meshes:

| mesh | m1 voxel | m2 spheres | m3 contraction | b remesh+m3 | a classifier pick | d cross-check pick |
|---|---|---|---|---|---|---|
| duck_rubber | good | unusable | unusable | unusable | good | good |
| tree_bare | clean-up | clean-up | clean-up * | good | clean-up | clean-up |
| tree_bare_shells | unusable | unusable | clean-up | good | unusable | clean-up |
| tree_bare_dense | clean-up | unusable | good | clean-up | clean-up | clean-up |
| tentacle | good | good | good | good | good | good |
| snake_coiled | good | good | good | good | good | good |
| tail_fluffy | good | good | good | good | good | good |
| hose_loop | good | good | good | good | good | good |
| octopus | good | good | good | good | good | good |
| starfish | unusable | unusable | good | good | good | good |
| glove_hand | good | unusable | clean-up * | clean-up * | good | good |
| cactus | good | good | clean-up * | clean-up * | good | good |
| teddy_biped | clean-up | clean-up | clean-up * | clean-up * | clean-up | clean-up |
| balloon_dog | good | good | good | good | good | good |
| flower_stalk | unusable | unusable | good | good | good | good |
| lamp_desk | unusable | unusable | clean-up | clean-up | clean-up | clean-up |
| scarf_ribbon | unusable | unusable | good | good | good | good |
| duck_rubber_lowpoly | good | unusable | unusable | unusable | good | good |
| tentacle_open | good | good | good | unusable | good | good |
| robot_arm_blocks | good | unusable | good | good | good | good |
| **good / clean-up / unusable** | 12 / 3 / 5 | 8 / 2 / 10 | 12 / 6 / 2 | 12 / 5 / 3 | 15 / 4 / 1 | 15 / 5 / 0 |

8 held-out shapes:

| mesh | m1 voxel | m2 spheres | m3 contraction | b remesh+m3 | a classifier pick | d cross-check pick |
|---|---|---|---|---|---|---|
| giraffe | good | good | good | good | good | good |
| gingerbread | unusable | unusable | clean-up | clean-up * | clean-up | clean-up |
| palm_tree | unusable | unusable | good | good | good | good |
| squid | unusable | unusable | clean-up | good | clean-up | clean-up |
| bicycle_frame | unusable | unusable | good | good | unusable | good |
| wrench | good | unusable | clean-up * | good | clean-up * | good |
| dragon | unusable | unusable | unusable | unusable | unusable | unusable |
| boot_open | good | good | clean-up * | unusable | good | good |
| **good / clean-up / unusable** | 3 / 0 / 5 | 2 / 0 / 6 | 3 / 4 / 1 | 5 / 1 / 2 | 3 / 3 / 2 | 5 / 2 / 1 |

Changed after looking at the picture:

- tree_bare, m3: clean-up (rule said unusable): all 29 tips and 27 branch points present; twig lines sit up to a few twig radii off the centre, which the per-chain coverage counts as a miss.
- glove_hand, m3: clean-up (rule said good): fingers meet one palm hub; the thumb line starts at the wrist, not at the palm side.
- glove_hand, b: clean-up (rule said good): fingers meet one palm hub (star).
- cactus, m3: clean-up (rule said good): both arm junctions sit 14 to 17 cm (1.5 to 1.8 trunk radii) above the real arm bases.
- cactus, b: clean-up (rule said good): arm junctions placed off the real arm bases (diagonal joins).
- teddy_biped, m3: clean-up (rule said good): legs leave the pelvis and arms the neck as they should, but the head and both ears also start at the neck hub and the head line points to the snout.
- teddy_biped, b: clean-up (rule said good): both ears missing (minor); arms leave the spine 5 cm below the shoulders.
- gingerbread, b: clean-up (rule said good): the head is not reached (spine stops at the neck), as m3.
- wrench, m3: clean-up (rule said unusable): four lines inside the ring hole must be deleted; handle and jaws are right (rigid tool).
- boot_open, m3: clean-up (rule said good): the shaft line runs up the back wall to the open rim instead of the middle.

Measured on the held-out shapes (coverage, ends found/truth, pieces, median time in s):

| mesh | tris | m1 cov, ends f/t, comps (s) | m2 (s) | m3 (s) | b remesh+m3 (s) | d pick |
|---|---|---|---|---|---|---|
| giraffe | 14000 | 0.99, 6/6, 1 (0.28) | 1.00, 6/6, 1 (1.89) | 1.00, 6/6, 1 (0.94) | 1.00, 6/6, 1 (1.95) | m1 |
| gingerbread | 8000 | 1.00, 98/5, 1 (0.19) | 1.00, 275/5, 1 (1.60) | 0.93, 4/5, 1 (0.37) | 0.95, 4/5, 1 (1.56) | m3 |
| palm_tree | 20000 | 1.00, 591/8, 1 (1.30) | 1.00, 711/8, 1 (5.19) | 0.96, 8/8, 1 (1.08) | 0.92, 9/8, 1 (3.34) | m3 |
| squid | 14000 | 1.00, 58/13, 1 (1.38) | 0.99, 171/13, 1 (4.89) | 0.89, 11/13, 1 (0.79) | 0.93, 11/13, 1 (2.90) | m3 |
| bicycle_frame | 16000 | 1.00, 21/4, 1 (0.16) | 1.00, 29/4, 1 (2.34) | 0.96, 5/4, 1 (1.05) | 0.99, 6/4, 1 (1.34) | m3 |
| wrench | 5998 | 1.00, 2/2, 1 (0.08) | 1.00, 71/2, 1 (1.35) | 0.71, 2/2, 1 (0.49) | 1.00, 2/2, 1 (0.34) | m1 |
| dragon | 29996 | 0.99, 1867/12, 1 (8.63) | 1.00, 334/12, 1 (6.26) | 0.70, 11/12, 1 (1.94) | 0.74, 10/12, 1 (16.03) | m3 |
| boot_open | 7511 | 1.00, 2/2, 1 (0.08) | 1.00, 3/2, 1 (0.57) | 1.00, 2/2, 1 (0.39) | 1.00, 72/2, 1 (1.14) | m1 |

## 5. Changes: claims that do not hold or are overstated

1. **m3, "the vertex-to-node map gives weights for free ... a good first skin on tubes and a poor one in fat parts".**
   The map is worse than the simplest rule that needs no map: bind each vertex to the nearest node of the same graph.
   Same-chain share, map / nearest node / nearest point on an edge: octopus 0.78 / 0.94 / 0.96, balloon dog
   0.86 / 0.94 / 0.96, glove 0.58 / 0.79 / 0.87, teddy 0.59 / 0.75 / 0.88, duck 0.43 / 0.52 / 0.56; tentacle 1.00 for
   all. So the map adds nothing a later skinning step would use. (Measure: nearest truth chain of the vertex against the
   nearest truth chain of its node; crude at joints, the same for all columns.)
2. **m3, joints on thick parts.** The record says the teddy gets all limbs (coverage 1.00, ends 7/7) and lists the
   glove as "all 5 finger tips and the wrist end". Both hold as counts, but joints drift where the shape is thick:
   cactus arm junctions at 0.66 and 0.89 m against the true 0.52 and 0.72 m (1.5 to 1.8 trunk radii); glove thumb
   junction 3 cm below its true place (1.5 palm radii, at the wrist); teddy head and ears start at the neck hub (legs
   and arms are right: legs at 0.138 m against 0.14). The shared scorer does not see joint placement; the record
   mentions the straight lines in thick parts but not the junction offsets.
3. **m3, "contraction only earns its time on blobs".** Holds for the numbers listed, but it also earns on the flower (a
   tube-and-sheet mesh, not a blob: 0.86 -> 0.96) and costs on two meshes: one step is better on the lamp (6/2 ends
   instead of 9/2) and the starfish (found-to-truth 0.09 instead of 0.29 radius).
4. **m1, duck result.** The record's stability table shows the duck stable under re-triangulation (4/4 and 5/4). With
   a different re-triangulation (edges rotated only where the surface is flat, seeds 5, 6, 7) the duck lost both wings
   in 1 of 3 (seed 5: voxel 4.09 -> 3.78 mm, ends 2/4, coverage 0.73). The duck is the one blob where m1 beats m3, and
   it sits near a threshold.
5. **m1, "always one connected graph"**: holds at the default only. The record's own resolution test leaves the tree
   in 8 pieces at a 750k-voxel budget and 2 at 1.5M (`m1_voxel/res/`).
6. **m2, shells.** The record treats the extra pieces as a shells problem. The single-shell dense tree also falls into
   6 pieces (record table +5, not discussed in the text) and the re-triangulated tree into 7: bridging fails on thin
   twigs in general (cause inferred: the 40000-sample cap on 241k triangles; not checked).
7. **m3 joins unrelated objects** ("not checked" in the record): duck and tentacle 1 m apart become one graph.
8. **Scorer blind spots** (affect all records): coverage and end counts miss joint placement (point 2), and "spurious
   length" misses sheet fill when the truth radius is the in-plane half width (m1 scarf: spurious 0.00 with 1100 ends).

## 6. Defects the builders' tests did not show

- Combination b on open meshes: voxel remesh of an open surface makes a closed hollow wall, and contraction of a wall
  gives a net (tentacle_open 163/2 ends, boot_open 72/2). Any remesh-first design needs closed input or hole capping.
- m3 on an open boot: the shaft line climbs the back wall to the open rim instead of running down the middle.
- m3 on the wrench: the closed ring is replaced by four lines inside the hole (outside the mesh). Remeshing first (b)
  fixes this one.
- All methods fail on the dragon: membranes are sheets that m1 and m2 fill and that pull m3's wing lines into stars
  across the membrane (coverage 0.70, 3 truth chains missed).
- m2 time grows on re-triangulated input (duck 0.95 s median -> 4.5 s in one run; cause inferred: refinement samples on long triangles).

## 7. Combination results (step 5)

- **b, contraction on a voxel-remeshed union** (`code/combo_b/skeletonize.py`; voxel = thinnest thickness / 3, clamped
  to diag / 3000 .. diag / 100, decimate to 24000 triangles, then m3 unchanged). What it fixes: triangulation
  dependence (tree 29/29 and coverage 0.94 both plain and re-triangulated), the shell tree (29/29), the wrench ring.
  What it does not fix: duck wings, the dragon. What it breaks: open meshes. Cost: the decimation of the
  remeshed tree (986k quads at 2.4 mm) takes 12.3 s, the remesh itself 0.46 s (both already C++ in Blender, so a port
  does not make them faster); flower 34 s and 3.6 GB at 0.21 mm. Counts 17 / 6 / 5 of 28. Not recommended.
- **a, thickness classifier** (`classify_sheet.py`, `combo_pick.py`): 4000 surface samples, inward ray to the far wall
  (thickness t), then 12 rays in the tangent plane from the middle of the wall; a sample is sheet-like when the shortest
  of them is longer than t. Share of sheet-like samples above 0.03 -> m3, else m1. The threshold is the middle of the
  gap between glove (0.020, m1 right) and starfish (0.043, m3 right) on the 20 meshes; it is thin. It picks the worse of the
  two on the shell tree and the dense tree (m1 chosen, m3 better) and, held-out, on the bicycle (0.026 -> m1, saddle
  clutter) and the wrench (0.123 -> m3, ring lost). Counts 18 / 7 / 3 of 28. Cost: about 52k ray casts (Python not timed separately; inferred well under
  a second).
- **d, cross-check**: run m1 and m3; take m3 when m1 has more than 2 x (m3 ends) + 4 ends, else m1. It picks the better of the two on
  27 of 28 by verdict (dense tree: m1 picked, m3 was better; dragon: both fail), 20 / 7 / 1, but written after the held-out results had been seen. Margins on
  the 20 are small: duck 4 against a limit of 8, shell tree 74 against 68. Cost: both methods always run.

Which method each pick chose, with its reason:

| mesh | sheet share (>2) | a picks | d picks (m1 ends, m3 ends, limit) |
|---|---|---|---|
| duck_rubber | 0.003 | m1 | m1 (ends m1 4, m3 2, limit 8) |
| tree_bare | 0.000 | m1 | m1 (ends m1 43, m3 29, limit 62) |
| tree_bare_shells | 0.000 | m1 | m3 (ends m1 74, m3 32, limit 68) |
| tree_bare_dense | 0.000 | m1 | m1 (ends m1 38, m3 29, limit 62) |
| tentacle | 0.000 | m1 | m1 (ends m1 2, m3 2, limit 8) |
| snake_coiled | 0.000 | m1 | m1 (ends m1 2, m3 2, limit 8) |
| tail_fluffy | 0.000 | m1 | m1 (ends m1 2, m3 2, limit 8) |
| hose_loop | 0.000 | m1 | m1 (ends m1 0, m3 0, limit 4) |
| octopus | 0.000 | m1 | m1 (ends m1 9, m3 9, limit 22) |
| starfish | 0.043 | m3 | m3 (ends m1 78, m3 5, limit 14) |
| glove_hand | 0.020 | m1 | m1 (ends m1 7, m3 6, limit 16) |
| cactus | 0.000 | m1 | m1 (ends m1 4, m3 4, limit 12) |
| teddy_biped | 0.000 | m1 | m1 (ends m1 5, m3 7, limit 18) |
| balloon_dog | 0.000 | m1 | m1 (ends m1 9, m3 8, limit 20) |
| flower_stalk | 0.657 | m3 | m3 (ends m1 4866, m3 8, limit 20) |
| lamp_desk | 0.231 | m3 | m3 (ends m1 164, m3 9, limit 22) |
| scarf_ribbon | 0.900 | m3 | m3 (ends m1 1100, m3 2, limit 8) |
| duck_rubber_lowpoly | 0.001 | m1 | m1 (ends m1 4, m3 2, limit 8) |
| tentacle_open | 0.000 | m1 | m1 (ends m1 4, m3 2, limit 8) |
| robot_arm_blocks | 0.000 | m1 | m1 (ends m1 3, m3 2, limit 8) |
| giraffe (held-out) | 0.000 | m1 | m1 (ends m1 6, m3 6, limit 16) |
| gingerbread (held-out) | 0.444 | m3 | m3 (ends m1 98, m3 4, limit 12) |
| palm_tree (held-out) | 0.528 | m3 | m3 (ends m1 591, m3 8, limit 20) |
| squid (held-out) | 0.109 | m3 | m3 (ends m1 58, m3 11, limit 26) |
| bicycle_frame (held-out) | 0.026 | m1 | m3 (ends m1 21, m3 5, limit 14) |
| wrench (held-out) | 0.123 | m3 | m1 (ends m1 2, m3 2, limit 8) |
| dragon (held-out) | 0.571 | m3 | m3 (ends m1 1867, m3 11, limit 26) |
| boot_open (held-out) | 0.000 | m1 | m1 (ends m1 2, m3 2, limit 8) |

Timing of combination b:

| mesh | voxel (mm) | remesh quads | thickness s | remesh + decimate s | m3 s | total median s | peak MB |
|---|---|---|---|---|---|---|---|
| duck_rubber | 2.00 | 11566 | 0.07 | 0.04 | 1.72 | 1.83 | 405 |
| tree_bare | 2.40 | 989210 | 0.08 | 14.30 | 1.08 | 15.47 | 1841 |
| tree_bare_shells | 2.34 | 1037318 | 0.08 | 15.52 | 1.18 | 15.86 | 1895 |
| tree_bare_dense | 2.45 | 951184 | 0.45 | 13.60 | 1.21 | 15.26 | 1873 |
| tentacle | 4.20 | 26252 | 0.06 | 0.11 | 1.09 | 1.35 | 442 |
| snake_coiled | 5.76 | 17686 | 0.06 | 0.07 | 1.26 | 1.46 | 458 |
| tail_fluffy | 7.32 | 7224 | 0.06 | 0.03 | 0.73 | 0.79 | 354 |
| hose_loop | 9.18 | 4976 | 0.05 | 0.02 | 0.46 | 0.50 | 367 |
| octopus | 3.10 | 35362 | 0.07 | 0.20 | 1.15 | 1.42 | 479 |
| starfish | 1.61 | 27676 | 0.07 | 0.12 | 1.30 | 1.50 | 422 |
| glove_hand | 2.50 | 9718 | 0.06 | 0.04 | 1.07 | 1.18 | 413 |
| cactus | 14.33 | 6814 | 0.07 | 0.06 | 0.90 | 1.10 | 396 |
| teddy_biped | 6.08 | 11292 | 0.08 | 0.05 | 1.70 | 1.82 | 398 |
| balloon_dog | 5.13 | 8980 | 0.07 | 0.06 | 1.13 | 1.26 | 396 |
| flower_stalk | 0.21 | 2193280 | 0.09 | 31.09 | 1.37 | 34.20 | 3630 |
| lamp_desk | 0.93 | 175552 | 0.06 | 1.84 | 1.96 | 3.28 | 694 |
| scarf_ribbon | 1.38 | 260420 | 0.07 | 2.99 | 1.19 | 4.25 | 712 |
| duck_rubber_lowpoly | 2.00 | 11538 | 0.05 | 0.04 | 1.47 | 1.56 | 374 |
| tentacle_open | 4.15 | 40356 | 0.05 | 0.25 | 1.22 | 1.46 | 497 |
| robot_arm_blocks | 5.55 | 6794 | 0.05 | 0.02 | 0.68 | 0.72 | 370 |
| giraffe | 8.71 | 24492 | 0.09 | 0.23 | 1.71 | 1.95 | 447 |
| gingerbread | 1.82 | 24658 | 0.07 | 0.13 | 1.36 | 1.56 | 411 |
| palm_tree | 7.64 | 177128 | 0.09 | 2.01 | 1.24 | 3.34 | 632 |
| squid | 1.71 | 150474 | 0.07 | 1.44 | 1.41 | 2.90 | 606 |
| bicycle_frame | 7.00 | 13032 | 0.08 | 0.06 | 1.19 | 1.34 | 452 |
| wrench | 2.91 | 3644 | 0.06 | 0.02 | 0.26 | 0.34 | 379 |
| dragon | 1.85 | 978750 | 0.10 | 14.22 | 1.54 | 16.03 | 1815 |
| boot_open | 4.45 | 14952 | 0.06 | 0.06 | 0.99 | 1.14 | 493 |

## 8. From graph to chains (step 6)

Builder: split the graph at every node that is not a plain chain node (degree other than 2), simplify each piece with
Douglas-Peucker to a tolerance of a fraction of the mean radius (0.25, 0.5, 1.0); one bone per segment left. The same
builder on the truth graph gives the reference. "tiny" = pieces shorter than 2 mean radii (stubs a rigger deletes);
jitter = median turn angle at plain chain nodes (on sparse graphs such as m3 and b this is mostly real bends between
few nodes, not noise); junction error = truth branch point to nearest found branch point,
in truth radii.

| mesh | graph | chains | tiny chains | bones (tol 0.25 / 0.5 / 1.0 r) | node spacing (r) | jitter (deg) | junction error median / max (r) | radius ratio (share within 25 %) |
|---|---|---|---|---|---|---|---|---|
| tree_bare | truth graph (artist: 28 chains, 80 bones) | 55 | 0 | 225 / 164 / 122 | 2.24 | 1.4 | 0.00 / 0.00 | 1.00 (100 %) |
| tree_bare | m1 | 82 | 22 | 734 / 343 / 191 | 0.52 | 10.4 | 1.03 / 3.09 | 0.92 (87 %) |
| tree_bare | m2 | 57 | 1 | 263 / 192 / 134 | 2.22 | 1.9 | 0.73 / 37.12 | 0.98 (100 %) |
| tree_bare | m3 | 55 | 0 | 172 / 127 / 86 | 2.24 | 3.6 | 3.25 / 10.36 | 1.17 (49 %) |
| tree_bare | b | 55 | 0 | 217 / 152 / 107 | 2.62 | 6.0 | 2.17 / 7.58 | 1.76 (22 %) |
| duck_rubber | truth graph (artist: 6 chains, 8 bones) | 4 | 0 | 9 / 9 / 6 | 0.41 | 2.4 | 0.00 / 0.00 | 1.00 (100 %) |
| duck_rubber | m1 | 4 | 0 | 6 / 5 / 4 | 0.44 | 10.2 | 0.12 / 0.12 | 0.89 (96 %) |
| duck_rubber | m2 | 23 | 16 | 42 / 34 / 26 | 0.64 | 35.6 | 0.42 / 0.42 | 0.73 (44 %) |
| duck_rubber | m3 | 1 | 0 | 6 / 4 / 3 | 0.97 | 25.1 | - | 1.13 (82 %) |
| duck_rubber | b | 1 | 0 | 4 / 4 / 4 | 0.98 | 22.8 | - | 1.11 (90 %) |
| octopus | truth graph (artist: 9 chains, 33 bones) | 9 | 1 | 49 / 33 / 25 | 0.92 | 4.6 | 0.00 / 0.00 | 1.00 (100 %) |
| octopus | m1 | 11 | 3 | 63 / 36 / 33 | 0.75 | 11.9 | 0.51 / 0.51 | 0.87 (85 %) |
| octopus | m2 | 8 | 0 | 58 / 49 / 32 | 0.56 | 6.2 | 0.85 / 0.85 | 0.89 (98 %) |
| octopus | m3 | 9 | 0 | 51 / 37 / 29 | 1.40 | 13.3 | 0.35 / 0.35 | 1.12 (80 %) |
| octopus | b | 10 | 1 | 68 / 41 / 31 | 0.95 | 19.4 | 0.26 / 0.26 | 1.02 (95 %) |
| teddy_biped | truth graph (artist: 8 chains, 17 bones) | 9 | 2 | 13 / 13 / 9 | 0.27 | 2.0 | 0.00 / 0.00 | 1.00 (100 %) |
| teddy_biped | m1 | 6 | 1 | 15 / 12 / 9 | 0.94 | 18.4 | 0.64 / 1.46 | 0.81 (68 %) |
| teddy_biped | m2 | 11 | 5 | 18 / 16 / 13 | 0.50 | 5.8 | 0.50 / 0.77 | 0.94 (94 %) |
| teddy_biped | m3 | 8 | 1 | 16 / 14 / 10 | 1.34 | 28.4 | 0.34 / 0.68 | 1.07 (65 %) |
| teddy_biped | b | 6 | 1 | 13 / 12 / 9 | 1.10 | 34.5 | 0.65 / 1.47 | 1.02 (86 %) |

Reading it:
- **m3 gives the fewest and tidiest chains**: on the tree the same 55 pieces as the truth graph, no stubs, 127 bones at
  0.5 radius (truth graph 164); octopus 9 pieces (truth 9); teddy 8 (truth 9). Weak points: joints (tree median 3.3,
  max 10 truth radii off, small in metres on thin twigs; the teddy's ears at the neck; the cactus arms 1.5 to 1.8 trunk
  radii too high) and radius 12 to 17 % high (49 % of
  tree nodes within 25 %). Its nodes are spaced 1.0 to 2.2 radii, close to a usable bone length already.
- **m1 needs a cleaning pass before chains**: 22 stubs on the tree, nodes every 0.5 radius with about 10 degrees of
  jitter, so 343 bones at 0.5 radius (twice the truth graph). Joints within about 1 radius, radius 0.92 (87 % within
  25 %) because it is measured to the real surface.
- **m2 is best on clean tubes** (tree: radius 0.98, all within 25 %, 192 bones, 1 stub) but clusters on blobs (duck:
  23 pieces, 16 stubs) and has one tree joint 37 radii off.
- Splitting at every branch point makes twice as many chains as an artist wants (tree truth graph 55 pieces against 28
  artist chains, 164 against 80 bones): the next stage must run a chain through a junction (continue along the thicker
  or straighter child) instead of cutting there. That holds for every method.

## 9. Claim tables

m3 one-step ablation (coverage, ends found/truth):

| mesh | m3 default cov, ends f/t | m3 one contraction step | record (one step) |
|---|---|---|---|
| duck_rubber | 0.73, 2/4 | 0.73, 2/4 |  |
| tree_bare | 0.88, 29/29 | 0.99, 29/29 | 0.99 |
| tree_bare_shells | 0.99, 32/29 | 1.00, 30/29 |  |
| tree_bare_dense | 0.97, 29/29 | 0.98, 29/29 |  |
| tentacle | 1.00, 2/2 | 1.00, 2/2 |  |
| snake_coiled | 1.00, 2/2 | 1.00, 2/2 |  |
| tail_fluffy | 1.00, 2/2 | 1.00, 2/2 |  |
| hose_loop | 1.00, 0/0 | 1.00, 0/0 |  |
| octopus | 1.00, 9/9 | 1.00, 9/9 |  |
| starfish | 0.99, 5/5 | 0.99, 5/5 |  |
| glove_hand | 0.84, 6/6 | 0.80, 5/6 | 0.8 |
| cactus | 0.90, 4/4 | 1.00, 4/4 | 1.0 |
| teddy_biped | 1.00, 7/7 | 0.64, 3/7 | 0.64 |
| balloon_dog | 0.91, 8/8 | 0.83, 8/8 | 0.83 |
| flower_stalk | 0.96, 8/7 | 0.86, 9/7 | 0.86 |
| lamp_desk | 0.98, 9/2 | 1.00, 6/2 |  |
| scarf_ribbon | 1.00, 2/2 | 1.00, 2/2 |  |
| duck_rubber_lowpoly | 0.68, 2/4 | 0.61, 2/4 | 0.61 |
| tentacle_open | 1.00, 2/2 | 1.00, 2/2 |  |
| robot_arm_blocks | 1.00, 2/2 | 1.00, 2/2 |  |

m3 vertex-to-node map against baselines (share of vertices whose node lies on the vertex's own truth chain):

| mesh | record: m3 map | review: m3 map | m3 graph, nearest node | m3 graph, nearest edge point | m1 nearest edge point | m2 nearest edge point |
|---|---|---|---|---|---|---|
| tentacle | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| balloon_dog | 0.86 | 0.86 | 0.94 | 0.96 | 0.97 | 0.95 |
| octopus | 0.78 | 0.78 | 0.94 | 0.96 | 0.99 | 0.99 |
| glove_hand | 0.58 | 0.58 | 0.79 | 0.87 | 0.96 | 0.97 |
| teddy_biped | 0.58 | 0.59 | 0.75 | 0.88 | 0.84 | 0.79 |
| duck_rubber | 0.43 | 0.43 | 0.52 | 0.56 | 0.86 | 0.71 |

Re-triangulation (coverage, ends found/truth, pieces; plain -> re-triangulated):

| mesh | m1 plain -> retri | m2 plain -> retri | m3 plain -> retri | b plain -> retri |
|---|---|---|---|---|
| duck_rubber | 0.85, 4/4, 1 -> 0.73, 2/4, 1 | 0.87, 13/4, 1 -> 1.00, 16/4, 1 | 0.73, 2/4, 1 -> 0.73, 2/4, 1 | 0.73, 2/4, 1 -> 0.73, 2/4, 1 |
| teddy_biped | 0.96, 5/7, 1 -> 1.00, 6/7, 1 | 0.92, 7/7, 1 -> 0.96, 8/7, 1 | 1.00, 7/7, 1 -> 0.95, 5/7, 1 | 0.81, 5/7, 1 -> 0.88, 5/7, 1 |
| tentacle | 1.00, 2/2, 1 -> 1.00, 2/2, 1 | 1.00, 2/2, 1 -> 1.00, 2/2, 1 | 1.00, 2/2, 1 -> 1.00, 2/2, 1 | 1.00, 2/2, 1 -> 1.00, 2/2, 1 |
| snake_coiled | 1.00, 2/2, 1 -> 1.00, 2/2, 1 | 1.00, 2/2, 1 -> 1.00, 2/2, 1 | 1.00, 2/2, 1 -> 1.00, 2/2, 1 | 1.00, 2/2, 1 -> 1.00, 2/2, 1 |
| glove_hand | 0.99, 7/6, 1 -> 1.00, 7/6, 1 | 1.00, 54/6, 1 -> 1.00, 50/6, 1 | 0.84, 6/6, 1 -> 0.84, 7/6, 1 | 0.90, 7/6, 1 -> 0.91, 7/6, 1 |
| octopus | 1.00, 9/9, 1 -> 1.00, 10/9, 1 | 1.00, 8/9, 1 -> 1.00, 11/9, 1 | 1.00, 9/9, 1 -> 1.00, 9/9, 1 | 0.99, 9/9, 1 -> 1.00, 9/9, 1 |
| tree_bare | 1.00, 43/29, 1 -> 1.00, 50/29, 1 | 1.00, 32/29, 2 -> 0.99, 46/29, 7 | 0.88, 29/29, 1 -> 0.82, 30/29, 1 | 0.94, 29/29, 1 -> 0.94, 29/29, 1 |

## 10. Code reading

- All three use only `bpy`, `bmesh`, `mathutils` and `numpy`; every `skeletonize.py` starts with a header (purpose,
  connections, limits) and comments the non-obvious steps, as the track rules ask. No UI in these spikes, so the UI
  conventions do not apply.
- The records contain no local paths and no words about how the work was made. Two m3 run scripts hard-code an
  absolute path to the meshes (code, not record; minor).
- m1 limits bridging by distance (4 x sum of end radii), m3 joins every piece to the main piece whatever the distance:
  for the tool, m3's join needs the same kind of limit (two selected unrelated objects should give two rigs).
- m3 welds vertices closer than 1e-6 of the box diagonal before contraction, so UV-seam splits are welded; pieces that
  only touch are joined by distance after contraction.
- The m1 thinning (8 parity classes so the parallel removal equals a sequential one) was read, not proven; the graph
  is one piece on all 28 shapes, which is consistent with it.
- No patch was made: the defects found are design questions (join limit, joint placement, pick rule), not small bugs.

## 11. Port cost of the recommendation (m3, plus m1 for blobs, plus a pick rule)

What Blender already has in C++ (looked up in the source tree): BVH ray cast and nearest point (`BLI_kdopbvh.hh`,
`BKE_bvhutils.hh`), KD tree (`BLI_kdtree_new.hh`), disjoint sets (`BLI_disjoint_set.hh`), heaps (`BLI_heap.hh`,
`BLI_inplace_priority_queue.hh`), the cotangent weight used by the Laplacian Deform modifier
(`cotangent_tri_weight_v3`, `MOD_laplaciandeform.cc`), a sparse solver wrapper over Eigen SparseLU
(`intern/eigen`, `EIG_linear_solver_*`), voxel remesh and mesh-to-volume on OpenVDB (`BKE_mesh_remesh_voxel.hh`,
`GEO_mesh_to_volume.hh`), collapse decimation (`bmesh_decimate_collapse.cc`).

What must be written:
- m3: per-step cotangent Laplacian with the hold weights and a matrix-free conjugate gradient (the system changes every
  step, so a direct factorisation would be redone 40 times; the prototype needs 491 to 624 iterations in total), the
  face-driven edge collapse with union-find, re-centring on the original vertices, radius, prune, join with a distance
  limit (new). Roughly 600 to 800 lines (estimate).
- m1: inside test (own ray parity as now, or OpenVDB mesh-to-volume: whether it handles open and overlapping shells like
  the prototype's capping and union is to check), sparse tile grid, distance layers, simple-point thinning with a
  26-neighbour lookup (precomputed 2^26-bit table, 8 MB, or the prototype's on-demand cache), graph, prune, bridge.
  Roughly 1000 to 1300 lines (estimate).
- Pick rule and chain builder: small.

Speed (estimates, not measured; the Python numbers are measured):
- m3: Python 0.03 to 2.1 s up to 30k triangles, 25.3 s on 241k (15.2 s contraction, 9.2 s edge collapse). In C++:
  one sparse product on 120k vertices is about a million multiply-adds (about 1 ms), 624 of them plus 40 weight rebuilds
  and a heap collapse: about 0.5 to 1.5 s for 241k triangles and about 0.1 to 0.3 s for the 30k tree.
- m1: Python 12.4 s on the tree (5.6M voxels), 32 s on the flower. Time follows the voxel count, not the triangles; the
  builder's estimate of 0.5 to 1.5 s single-threaded for 5.6M voxels is plausible (the thinning is parallel by class),
  under 50 ms for duck-sized shapes.
- With the cross-check (d) both run: about 1 to 3 s on the tree, inside "a few seconds" for 250k triangles, above the
  1 s target for 30k when the shape is a fine tree. The classifier (a) runs one method only (tens of milliseconds for
  the rays) but chose the worse method on 2 of the 8 new shapes and 2 of the 20.

## 12. Not checked

- Detail settings other than the defaults; rotation and scale stability (the records cover them).
- A per-part classifier, an adaptive voxel size (idea c), m2's medial radius used to clean another graph (idea d's
  other form); hole capping before the remesh of combination b.
- Real production meshes (non-manifold, flipped normals, UV-seam splits, very large scenes); Blender (non-Bforartists).
- C++ timings and memory (all port numbers are estimates); m1's thinning correctness beyond the results.
- Whether a rigger agrees with my verdicts; the truth chains and the held-out truth were not reviewed by a rigger.
- The cause of m2's pieces on the dense tree; licence or patent status of the published ideas.

## 13. Files (relative to this folder)

- `REVIEW.md` (this file), `review_text.txt` + `build_review.py` (assemble it), `make_tables.py`, `tables/`.
- Re-run: `rerun.py` (harness: one method, N repetitions, median time, peak memory), `rerun_all.sh`, `run_bfa.sh`,
  `run_phase2.sh`, `score.py` (copy of the shared scorer), `score_review.py`, `compare_builders.py`;
  results `rerun/<m1|m2|m3>/<mesh>.skel.json` + `.time.json` + `scores.json`, `rerun/compare_builders.json`.
- Code copies: `code/m1`, `code/m2`, `code/m3` (unchanged), `code/combo_b/skeletonize.py` (combination b).
- Held-out: `heldout/build_heldout.py`, `heldout/meshlib.py` (copy), `heldout/out/` (8 `.blend`, truth `.skel.json`,
  `manifest.json`, `checks.json`), `heldout/dump/`, `heldout/pics/`, `heldout/res/<m1|m2|m3>/`.
- Combinations: `classify_sheet.py`, `combo_pick.py`, `combo/sheet_*.json`, `combo/{a,b,d}_{orig,heldout}/`.
- Verdicts and chains: `chains_verdict.py`, `verdicts.py`, `overrides.json`, `verdicts.json`, `verdicts.md`,
  `chains_measure.py`, `chains/chains_measure.json`.
- Claims: `claim_two_objects.py`, `retri_test.py`, `claims_weights.py`, `claims/` (two objects, re-triangulation,
  ablation, weights, `scripts/`).
- Pictures: `draw_compare.py`, `montage.py`, `compare/<mesh>.png` (28 sheets: truth, m1, m2, m3, b, d; front, side,
  top).
