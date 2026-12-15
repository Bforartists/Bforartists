# m2_spheres: centre lines from inside spheres found by ray casting (Quick Rig from Mesh, stage 1)

Method: shrinking-ball medial spheres from surface samples, thinned and averaged, joined by validated links into a
minimum spanning tree, short leaf branches pruned by one setting ("Detail"). Python with bpy, bmesh, mathutils
(BVHTree, KDTree) and numpy only. Code: `skeletonize.py` (module), `run_all.py` (headless run), `score_all.py`,
`draw_pics.py`, `radius_check.py`, `run_everything.sh` (all runs behind these numbers).

Published ideas followed (from memory, no code copied): shrinking-ball medial axis (Ma, Bajaj and others, 2012);
separation angle between the two contact points as noise filter (angle / lambda medial axis, Chazal and Lieutier 2005,
Giesen and others 2009); scale-axis style thinning (Giesen, Miklos, Pauly, Wormser 2009); pruning short branches against
local radius (common practice). Licence: published algorithms, no patent known to me; "not checked" formally.

## How it works (one default parameter set for all meshes)

1. Triangles in world space (all objects = one shape), BVH tree.
2. If more than 1 % of 1500 probed faces lie inside another shell (rays from just outside, first hit a back face), all faces
   are classified and the BVH is rebuilt from the outside faces only (needed for tree_bare_shells, lamp_desk).
3. Samples: every triangle centre (at most 40000, random subset beyond). Normal: face normal; on smooth faces (corner
   normals within 15 degrees of the face normal) the blended corner normals (twisted/tapered tubes do not tilt the ray).
   Triangles longer than twice the sphere they carry get extra grid samples (at most 60000 extra).
4. Shrinking ball: ray inward along the negated normal (first hit must be a back face), ball of half the hit distance, then
   repeat: nearest surface point q closer than 98 % of the radius -> radius |p-q|^2 / (2 n.(p-q)). Keep centre, radius,
   angle at the centre between the two contact points.
5. Drop spheres with angle below 40 * (1 - Detail) degrees.
6. Thin: biggest first; spheres inside the kept sphere grown by 1.35 are absorbed; the kept sphere moves to the mean
   centre and radius of the spheres within half its radius.
7. Links: 13 nearest neighbours; valid when sampled points along the link are inside (sign against nearest face normal)
   and at least half the smaller radius from the surface. Kruskal minimum spanning forest. Pieces are bridged by the
   shortest valid link (for crossing shells a looser "inside" test by axis rays against all faces). Non-tree links between
   two leaves far apart along the tree close loops.
8. Prune: a leaf branch goes when (distance leaf-junction + leaf radius - junction radius) < k * junction radius,
   k = 4 * (1 - Detail)^2; if all branches at a junction would go the longest stays; repeat to stability.
   Default Detail 0.6 (k 0.64, angle 16 degrees). Chosen by looking at duck, tree, glove, teddy, octopus at
   0, 0.25, 0.4, 0.5, 0.6, 0.75, 1.0: 0.5 lost a duck wing, 0.6 kept both. That is tuning on the test meshes.

## Score table, all 20 meshes, default settings

Scorer numbers (`meshes/score.py`). f2t = found-to-truth mean distance in local truth radii; cov = fraction of truth chain
length covered within one truth radius; spur = fraction of found length farther than one truth radius from the truth;
comp / ends / branches = found minus truth (truth count after the slash). Time = Python total, measured while other jobs
ran on the machine (noisy, roughly 1.5 to 2 times slower than a quiet run).

| mesh | f2t mean | f2t max | cov | spur | comp diff | ends diff/truth | branch diff/truth | nodes | time s |
|---|---|---|---|---|---|---|---|---|---|
| duck_rubber | 0.50 | 1.52 | 0.87 | 0.15 | 0 | +9/4 | +10/1 | 72 | 2.1 |
| tree_bare | 0.01 | 0.65 | 1.00 | 0.00 | +1 | +3/29 | 0/27 | 815 | 9.7 |
| tree_bare_shells | 0.26 | 1.21 | 0.99 | 0.01 | +5 | +138/29 | +100/27 | 1095 | 8.8 |
| tree_bare_dense | 0.00 | 0.67 | 0.99 | 0.00 | +5 | +11/29 | +1/27 | 992 | 8.7 |
| tentacle | 0.00 | 0.01 | 1.00 | 0.00 | 0 | 0/2 | 0/0 | 101 | 0.46 |
| snake_coiled | 0.00 | 0.15 | 1.00 | 0.00 | 0 | 0/2 | 0/0 | 269 | 0.53 |
| tail_fluffy | 0.01 | 0.20 | 1.00 | 0.00 | 0 | 0/2 | 0/0 | 41 | 0.61 |
| hose_loop | 0.00 | 0.01 | 1.00 | 0.00 | 0 | 0/0 | 0/0 | 167 | 0.38 |
| octopus | 0.06 | 0.87 | 1.00 | 0.00 | 0 | -1/9 | 0/1 | 404 | 4.8 |
| starfish | 0.39 | 0.90 | 1.00 | 0.00 | 0 | +116/5 | +145/1 | 1031 | 2.4 |
| glove_hand | 0.86 | 2.98 | 1.00 | 0.50 | 0 | +48/6 | +53/2 | 432 | 2.4 |
| cactus | 0.07 | 0.55 | 1.00 | 0.00 | 0 | +1/4 | +1/2 | 74 | 5.0 |
| teddy_biped | 0.11 | 1.09 | 0.92 | 0.01 | 0 | 0/7 | +2/3 | 53 | 1.9 |
| balloon_dog | 0.25 | 3.05 | 0.96 | 0.03 | 0 | 0/8 | +1/3 | 109 | 1.6 |
| flower_stalk | 1.46 | 13.92 | 1.00 | 0.20 | 0 | +420/7 | +533/5 | 2724 | 8.7 |
| lamp_desk | 3.47 | 8.00 | 0.93 | 0.83 | +4 | +114/2 | +81/0 | 942 | 1.7 |
| scarf_ribbon | 0.63 | 1.00 | 1.00 | 0.00 | 0 | +493/2 | +613/0 | 2132 | 5.6 |
| duck_rubber_lowpoly | 0.78 | 2.22 | 0.99 | 0.38 | 0 | +24/4 | +21/1 | 121 | 0.31 |
| tentacle_open | 0.00 | 0.02 | 1.00 | 0.00 | 0 | 0/2 | 0/0 | 101 | 0.45 |
| robot_arm_blocks | 0.97 | 2.19 | 1.00 | 0.46 | +1 | +166/2 | +72/0 | 372 | 2.2 |

Note: the scarf and starfish "cov 1.00, spur 0.00" are misleading: the found graph is a dense net filling the sheet, so every
truth point has a found line within one radius (the radius of a sheet is the half thickness here, and the truth radius is
the in-plane width). The end counts (+493, +116) and the pictures show the failure.

Radius (found / truth radius at the nearest truth node, `radius_check.py`): tentacle 0.98, snake 0.98, hose 0.98,
tree_bare 0.97 (100 % within 25 %), octopus 0.89 (99 %), teddy 0.93 (94 %), balloon_dog 1.08 (85 %), tail_fluffy 0.82
(100 %; the truth radius is the wide half of an oval section), cactus 0.75 (50 % within 25 %, ribbed surface), duck 0.76
median (51 % within 25 %).

Time split by step (Python, loaded machine; `out/timing.json`; seconds):

| mesh | triangles | build (gather + BVH) | spheres (rays + shrinking) | extract (thin, links, MST) | prune | total |
|---|---|---|---|---|---|---|
| duck_rubber | 8000 | 0.08 | 1.93 | 0.10 | 0.00 | 2.1 |
| tree_bare | 30494 | 0.11 | 8.82 | 0.72 | 0.01 | 9.7 |
| tree_bare_dense | 241082 | 0.75 | 7.08 | 0.85 | 0.01 | 8.7 |
| tentacle | 4640 | 0.02 | 0.38 | 0.06 | 0.00 | 0.46 |

The spheres step is 80 to 90 % of the time: about 100000 BVH queries per second from Python. tree_bare makes 90000
spheres, 60000 of them refinement samples on long triangles (budget used up; mostly not needed). An earlier run of the
same code on a quiet machine took 4.7 s for tree_bare. The 250k tree is capped at 40000 samples so it costs about as
much as the 30k tree. Memory stays small (a few arrays of 100000 x 3; no grid).

## Detail comparison (0.2 / 0.6 default / 0.9)

| mesh | Detail | cov | spur | ends diff/truth | nodes |
|---|---|---|---|---|---|
| duck_rubber | 0.2 | 0.43 | 0.11 | -2/4 | 11 |
| duck_rubber | 0.6 | 0.87 | 0.15 | +9/4 | 72 |
| duck_rubber | 0.9 | 1.00 | 0.19 | +17/4 | 95 |
| tree_bare | 0.2 | 1.00 | 0.00 | +3/29 | 815 |
| tree_bare | 0.6 | 1.00 | 0.00 | +3/29 | 815 |
| tree_bare | 0.9 | 1.00 | 0.00 | +5/29 | 817 |
| glove_hand | 0.2 | 1.00 | 0.50 | +14/6 | 368 |
| glove_hand | 0.6 | 1.00 | 0.50 | +48/6 | 432 |
| glove_hand | 0.9 | 1.00 | 0.51 | +65/6 | 458 |

Pictures: `out/det_0.2/pics/`, `out/det_0.6/pics/`, `out/det_0.9/pics/`. Earlier sweep at the extremes (Detail 0): duck 30
nodes and coverage 0.61, teddy 3 nodes, octopus 52 nodes and one arm left. So Detail is a working strength dial, but the
useful range is narrow (about 0.4 to 0.8) and the tree does not react at all (long twigs against their parent radius;
noise already removed by angle filter and thinning). The glove keeps 14 to 65 false ends at every setting because its
palm is a sheet, which the pruning rule cannot judge. At 0.9 the duck is fully covered but each wing tip, the tail and
the flat beak carry small clusters (+17 ends).

## Stability (scored against the transformed truth, same default parameters)

Ten meshes: duck_rubber, tree_bare, tentacle, octopus, glove_hand, snake_coiled, teddy_biped, balloon_dog, hose_loop, cactus.
- Rotated 37 degrees about Z then X: all scores within 0.01 of the default run; ends diff changes by at most 3
  (tree_bare +3 -> +6, branches 0 -> +2, components +1 -> +2).
- Scaled 0.1 and scaled 10: identical numbers except tree_bare (ends +3 -> +3 / +5, branches 0 -> +1 / +3).
- Subdivided once (4 times the triangles, same shape): scores equal or better (snake f2t max 0.15 -> 0.03, cactus 0.07 ->
  0.03); balloon_dog +1 component; tree_bare +3 components, ends +6; time 3 to 5 times higher.
Tables: `out/stab_rotzx/`, `out/stab_s0.1/`, `out/stab_s10/`, `out/stab_subdiv/` (`scores.txt`). Not run on the other ten meshes.
One random seed only; face order changes with re-triangulation, so the subset of faces differs.

## What fails and why

- **Flat parts** (starfish, scarf_ribbon, glove palm, flower_stalk leaves and head, lamp_desk base disc). A ball in a thin
  sheet has the half thickness as radius and its centres lie on the middle surface, so the graph covers a sheet. scarf_ribbon:
  2132 nodes, +493 ends for 2 (`out/pics/scarf_ribbon.png`); starfish: arms found but as outlines along the border of the
  middle surface (`out/pics/starfish.png`); flower_stalk: stems and side stems fine, each leaf and the head filled with a random
  tree (`out/pics/flower_stalk.png`). The pruning rule compares with the junction radius (the half thickness), so spurs
  of 5 cm survive. Not fixed; a second stage on the medial sheet (in-plane distance) would be needed, not tried.
- **glove_hand**: five finger lines on the true fingers, palm and cuff filled with spurs (spur 0.50, +48 ends).
- **lamp_desk**: rods and shade correct, the base disc fills with concentric rings; 4 extra pieces; 1161 hinge faces removed as inside.
- **robot_arm_blocks**: three pieces (+1 component), +166 ends: a box has a medial sheet and ridges, not a line. Gaps are not
  bridged on purpose (gap is outside the shape).
- **duck_rubber**: the medial set of a blob is a sheet or short segment. Found: vertical axis through the body, neck up to the
  middle of the head, wings and tail as chains, but small clusters at each end (+9). The head is a stalk end, not a chain. Result
  depends strongly on Detail (0.2: coverage 0.43; 0.5 lost the left wing).
- **duck_rubber_lowpoly (400 triangles)**: coverage 0.99, +24 ends, f2t 0.78: coarse faces make the samples poor.
- **tree_bare_shells**: all twigs found, but about 100 short side hairs (+138 ends) and 5 twig pieces not linked to the parent
  (+5 components): where a twig base is hidden inside its parent the cleaned surface has ragged holes. Without the face removal
  step: +51 components.
- **teddy_biped**: arms and legs found; ears and head chain pruned (coverage 0.92); at Detail 0.9 they return with spurs.
- **Zigzag**: centres scatter around the axis (up to a third of a radius on twisted tubes). Normal blending, averaging in
  thinning and pruning reduced this to under 0.01 radius mean error on tubes. Lines on blobs are straight edges between few nodes.
- **cactus** radii are 25 % low (rib valleys).

## Questions of the method

- **How noisy are medial points on blobs and flat parts?** Tubes: little after the three measures above (mean error 0.00 to
  0.01 radii). Blobs: large; the medial set is a thick sheet and the separation angle does not remove it (angles on a real
  medial sheet are large). Containment thinning and protrusion pruning help. Flat parts: the medial set is the sheet; not usable as a line.
- **How are spheres connected without jumping across gaps?** A link must lie inside (sign of nearest face normal at samples)
  and keep half the smaller radius from the surface. snake_coiled (passes one diameter apart) is perfect: cov 1.00, no cross
  links, no extra pieces. Cost 1 to 8 BVH queries per candidate. Where the nearest face belongs to another overlapping shell the sign is
  unreliable; bridging uses a looser axis-ray test.
- **Open meshes and intersecting shells?** Open: tentacle_open gives the same result as the closed tentacle (rays that escape
  through a hole are dropped). Intersecting shells: handled by removing inside faces and bridging; works for the twigs but leaves
  5 pieces and many hairs (tree) and 4 pieces (lamp). Not as clean as a single union shell.

## What a C++ port needs

- Data: triangle soup + BVH (Blender: BLI_bvhtree, ray cast and nearest point, used the same way here), vertex normals, a KD
  tree (BLI_kdtree), union-find, Kruskal. No sparse solver, no voxel grid, no OpenVDB.
- Cost: 8 to 12 BVH queries per sample. In C++ a query is about 0.5 to 2 microseconds, so 40000 samples is about 0.2 to
  0.8 s (inferred, not measured), parallel over samples (read-only BVH). Thinning, links and MST (0.7 s in Python for
  90000 spheres) should drop 20 to 50 times (inferred). 30k triangles under 1 s looks possible; 250k with the sample cap stays in the same range
  (only the BVH build grows). "To check": real C++ timing.
- To review: the refinement samples (60000 on the tree is waste; a cheaper rule is needed), the default Detail (tuned on these
  meshes), probing/removal of inside faces, loop closing (verified only on hose_loop).

## Not checked

- Open or inside-out meshes other than tentacle_open; non-manifold input; modifiers beyond the evaluated mesh.
- Stability on the other ten meshes, on a remeshed variant, on other random seeds.
- Radius accuracy on blobs and flat parts against anything but the design values.
- C++ timing, memory beyond "small", multi-threading.
- Detail on all 20 meshes (only duck, tree, glove in the table; teddy, octopus in the sweep).
- Output as bones, weights, chains; any sheet handling.
- Licence of the published ideas.

## Files

`skeletonize.py`, `run_all.py`, `run_bfa.sh`, `go.sh`, `run_everything.sh`, `score_all.py`, `draw_pics.py`, `radius_check.py`;
results in `out/` (`<name>.skel.json`, `timing.json`, `scores.json`, `scores.txt`, `contact_sheet.png`, `pics/<name>.png`
with front, side, top: mesh grey, truth blue, found orange, found end points green; `det_*` and `stab_*` folders).
`dbg/` holds throwaway debugging scripts.
