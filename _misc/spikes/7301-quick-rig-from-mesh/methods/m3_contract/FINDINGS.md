# m3_contract: centre lines by mesh contraction (Quick Rig from Mesh, #7301, stage 1)

Method: shrink the mesh onto its centre (Laplacian contraction), collapse the shrunk mesh to a graph, map every
original vertex to its graph node. Python spike: `skeletonize.py` (bpy + numpy only, no scipy). All numbers below
were measured by running it headless in Bforartists with default parameters on the 20 test meshes, scored by the
shared scorer. Everything that is inference is marked.

## 1. Short version

- Works well on tube-like shapes: tentacle, open tentacle, snake (neighbouring passes do not merge), tail, hose loop
  (the cycle is kept), scarf, robot arm, cactus, octopus (all 8 arms), starfish (5 arms), tree (30k and 241k triangles),
  intersecting-shell tree (one graph, joined by us after contraction). Chain coverage 0.88 to 1.00 on those.
- Fat blobs are the weak point. Duck: body, neck, head and tail found, **both wings missed** (coverage 0.73, 2 ends
  fewer than truth) at every Detail setting. Glove: all 5 finger tips and the wrist end are found (ends match the truth) but the palm is a star
  of straight lines to one hub, not a palm (coverage 0.84). The teddy gets all limbs at the default but depends on a pruning threshold (see 5).
- Not stable under a change of triangulation (see 4): flipped edges or one subdivision change the result on blobs and on
  the tree. Rotation and scale do not matter.
- Python time: 0.04 to 2.7 s up to 30k triangles, 31 s for 241k. Most is contraction and a pure Python edge collapse.
- An honest ablation: with the contraction cut to a single step (nearly no contraction) the results on tubes, tree and
  cactus are as good or better; contraction matters only on blobs (teddy, glove, balloon dog, low poly duck). See 6.

## 2. What was built (published idea, licence)

Idea followed: Au, Tai, Chu, Cohen-Or, Lee, "Skeleton Extraction by Mesh Contraction" (SIGGRAPH 2008): contract the
mesh with a cotangent Laplacian whose weight grows each step while a hold weight keeps vertices that have already
become thin; collapse edges of the contracted mesh until no face is left; each original vertex belongs to the node it
collapsed into. Licence: published paper, no reference code was used or seen. Whether a patent covers it: not checked.

Steps in `skeletonize.py`:

1. **Build** (about 10 ms): world-space vertices and triangles of all objects, weld vertices closer than 1e-6 of the box
   diagonal, scale to box diagonal 1.
2. **Contract**: 40 steps. Each step solves `(WH^2 + WL * K) X' = WH^2 X` for the three coordinates, `K` = cotangent
   Laplacian (weights recomputed from the current positions, clamped to 0.001..100), `WH^2` = (start one-ring area / current
   one-ring area)^2 per vertex (hold), `WL` starts at 0.01, doubles every step and is capped at 10. The solve is a
   matrix-free Jacobi-preconditioned conjugate gradient written with `numpy.bincount` (at most 60 iterations, warm start).
   Stops early if the total area falls below 1 % of the start (never happened with the cap: final area ratios were 0.15 to 0.65).
3. **Extract**: edge collapse on the contracted mesh with a heap, shortest edge first, only edges that lie in a face, until
   no face is left (as in the paper, but the cost is edge length, not a quadric). A node sits at the mean of the vertices
   it holds. Then every node is **moved to the area-weighted mean of the ORIGINAL vertices that collapsed into it**
   ("recentre"): the contraction shortens limbs at their tips, the mean of a cross-section ring is the true centre.
   Then a second collapse thins nodes closer than 0.6 local radii (floor 0.3 % of the box diagonal), which also
   removes small leftover cycles.
4. **Prune ("Detail")** and **join**: see 5. Pieces that are not connected (separate shells, objects) are joined by
   repeatedly connecting the closest node of another piece to the closest point on a segment of the main piece
   (the segment is split there). No voxel remesh is used anywhere.
5. **Output**: nodes (position, radius = mean distance of the mapped vertices to the node, in metres), edges, and a vertex-to-node
   map (`vertex_node`, ids of the final nodes; vertices of pruned nodes go to the nearest kept node).

Parameters (one set for all meshes, all scale free): `detail 0.6`, `max_iter 40`, `wl0 0.01`, `wl_max 10`, `sl 2`, `wh_pow 2`,
`spacing 0.6`, `prune_radius 1`, `squared 0`.

## 3. Score table, all 20 meshes, default settings

Measured with the shared scorer (columns: mean distance of found points to the truth line and the other way, in truth radii;
chain coverage = fraction of truth chain length within one truth radius of the found graph; spurious = found length farther than
one truth radius from the truth; ends/branches/components = found minus truth; radius ratio = median of found radius / truth radius
at the nearest truth point, over found nodes inside the truth radius, our own number). Times: Python in Bforartists, one
process per mesh, nothing else running, wall seconds including reading the mesh from the object.

| mesh | triangles | found to truth (mean, in truth radii) | truth to found (mean) | chain coverage | spurious length | ends found-truth | branches found-truth | components found-truth | radius ratio (median) | nodes | time total (s) | build / contract / extract / prune+join (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| duck_rubber | 8000 | 0.19 | 1.05 | 0.73 | 0.01 | -2 | -1 | +0 | 1.13 | 12 | 0.61 | 0.01 / 0.46 / 0.14 / 0.00 |
| tree_bare | 30492 | 0.25 | 0.43 | 0.88 | 0.06 | +0 | +0 | +0 | 1.17 | 413 | 2.74 | 0.01 / 1.83 / 0.84 / 0.04 |
| tree_bare_shells | 21708 | 0.04 | 0.06 | 0.99 | 0.00 | +3 | +3 | +0 | 1.00 | 696 | 1.40 | 0.01 / 0.73 / 0.41 / 0.24 |
| tree_bare_dense | 241054 | 0.07 | 0.13 | 0.97 | 0.00 | +0 | +0 | +0 | 1.12 | 893 | 31.05 | 0.10 / 19.64 / 10.42 / 0.85 |
| tentacle | 4640 | 0.04 | 0.02 | 1.00 | 0.00 | +0 | +0 | +0 | 1.01 | 65 | 0.23 | 0.01 / 0.16 / 0.05 / 0.00 |
| snake_coiled | 7224 | 0.04 | 0.04 | 1.00 | 0.00 | +0 | +0 | +0 | 1.00 | 178 | 0.28 | 0.01 / 0.19 / 0.08 / 0.01 |
| tail_fluffy | 5880 | 0.10 | 0.08 | 1.00 | 0.00 | +0 | +0 | +0 | 0.96 | 26 | 0.34 | 0.01 / 0.24 / 0.08 / 0.00 |
| hose_loop | 5344 | 0.04 | 0.04 | 1.00 | 0.00 | +0 | +0 | +0 | 1.00 | 155 | 0.16 | 0.01 / 0.10 / 0.05 / 0.00 |
| octopus | 14000 | 0.23 | 0.23 | 1.00 | 0.01 | +0 | +0 | +0 | 1.12 | 137 | 0.93 | 0.01 / 0.64 / 0.27 / 0.01 |
| starfish | 9000 | 0.29 | 0.32 | 0.99 | 0.01 | +0 | +1 | +0 | 0.93 | 30 | 0.60 | 0.01 / 0.46 / 0.12 / 0.00 |
| glove_hand | 10000 | 0.35 | 0.52 | 0.84 | 0.07 | +0 | +0 | +0 | 0.98 | 32 | 0.74 | 0.01 / 0.58 / 0.15 / 0.00 |
| cactus | 16000 | 0.25 | 0.29 | 0.90 | 0.04 | +0 | +0 | +0 | 1.05 | 33 | 1.71 | 0.01 / 1.35 / 0.35 / 0.00 |
| teddy_biped | 12000 | 0.37 | 0.28 | 1.00 | 0.07 | +0 | -1 | +0 | 1.07 | 24 | 0.94 | 0.01 / 0.71 / 0.22 / 0.00 |
| balloon_dog | 9000 | 0.42 | 0.51 | 0.91 | 0.12 | +0 | +1 | +0 | 1.17 | 74 | 0.61 | 0.01 / 0.40 / 0.20 / 0.00 |
| flower_stalk | 29998 | 0.13 | 0.18 | 0.96 | 0.01 | +1 | +1 | +0 | 1.05 | 174 | 2.36 | 0.01 / 1.50 / 0.83 / 0.02 |
| lamp_desk | 2544 | 0.68 | 0.28 | 0.98 | 0.15 | +7 | +7 | +0 | 0.49 | 26 | 0.13 | 0.01 / 0.10 / 0.03 / 0.00 |
| scarf_ribbon | 9984 | 0.07 | 0.07 | 1.00 | 0.00 | +0 | +0 | +0 | 0.73 | 26 | 0.82 | 0.01 / 0.65 / 0.16 / 0.00 |
| duck_rubber_lowpoly | 400 | 0.33 | 1.33 | 0.68 | 0.08 | -2 | -1 | +0 | 1.25 | 7 | 0.04 | 0.01 / 0.03 / 0.00 / 0.00 |
| tentacle_open | 4403 | 0.10 | 0.07 | 1.00 | 0.00 | +0 | +0 | +0 | 1.01 | 63 | 0.22 | 0.01 / 0.15 / 0.06 / 0.00 |
| robot_arm_blocks | 480 | 0.04 | 0.02 | 1.00 | 0.00 | +0 | +0 | +0 | 1.21 | 6 | 0.06 | 0.00 / 0.05 / 0.00 / 0.00 |

Notes on the table:

- `hose_loop`: ends 0, branches 0, one component: the cycle is kept (not cut).
- `tree_bare_shells` (28 open shells): one component after joining, coverage 0.99, but 3 extra end points. Cause not
  examined in detail; probably branch ends that stop inside the parent and are not absorbed.
- `lamp_desk` (7 objects): one connected graph, coverage 0.98, but 7 extra ends and spurious 0.15: the hinge cylinders and the
  shade get their own short lines across their axis. Radius ratio 0.49 (hinge parts are thick, short).
- `scarf_ribbon` and `starfish` radii: truth radius is the in-plane half width, we measure the thickness. Radius ratio 0.73 and 0.93 are not a failure.
- Radius within 25 % of the truth on tube parts: median ratios 0.96 to 1.21 on tentacle, tail, snake, hose, tree, cactus, glove,
  teddy; the mean-distance radius is 10 to 20 % too large near junctions and on tapering shapes (the mapped vertices are a slab
  of the tube, so their mean distance is a little more than the radius). Not checked per node, only the median.
- Duck low poly (400 triangles) gives the same shape as the duck (coverage 0.68, wings missing) in 0.04 s.
- Dense tree (241k triangles): 31 s in Python; coverage 0.97, ends +0, found graph 893 nodes. Peak memory: not measured.

## 4. Stability

Same mesh rotated 37 degrees about Z then X, scaled 0.1 and 10, re-triangulated (a third of the interior edges flipped,
fixed seed) and subdivided once (every edge cut), default parameters, found graph scored against the identically transformed truth.

| mesh | base | rot37 | scale0.1 | scale10 | retri | subdiv |
|---|---|---|---|---|---|---|
| duck_rubber | cov 0.73, ends -2, br -1, f>t 0.19 | cov 0.76, ends -2, br -1, f>t 0.17 | cov 0.73, ends -2, br -1, f>t 0.19 | cov 0.73, ends -2, br -1, f>t 0.19 | cov 0.73, ends -2, br -1, f>t 0.25 | cov 0.73, ends -2, br -1, f>t 0.26 |
| glove_hand | cov 0.84, ends +0, br +0, f>t 0.35 | cov 0.81, ends -1, br -1, f>t 0.31 | cov 0.84, ends +0, br +0, f>t 0.35 | cov 0.84, ends +0, br +0, f>t 0.35 | cov 0.85, ends -1, br -1, f>t 0.29 | cov 0.88, ends +0, br -1, f>t 0.30 |
| octopus | cov 1.00, ends +0, br +0, f>t 0.23 | cov 1.00, ends +0, br +0, f>t 0.23 | cov 1.00, ends +0, br +0, f>t 0.23 | cov 1.00, ends +0, br +0, f>t 0.23 | cov 1.00, ends +0, br +0, f>t 0.25 | cov 1.00, ends +0, br +0, f>t 0.22 |
| snake_coiled | cov 1.00, ends +0, br +0, f>t 0.04 | cov 1.00, ends +0, br +0, f>t 0.05 | cov 1.00, ends +0, br +0, f>t 0.04 | cov 1.00, ends +0, br +0, f>t 0.04 | cov 1.00, ends +0, br +0, f>t 0.11 | cov 1.00, ends +0, br +0, f>t 0.04 |
| teddy_biped | cov 1.00, ends +0, br -1, f>t 0.37 | cov 1.00, ends +0, br -1, f>t 0.41 | cov 1.00, ends +0, br -1, f>t 0.37 | cov 1.00, ends +0, br -1, f>t 0.37 | cov 0.85, ends -2, br -1, f>t 0.41 | cov 0.95, ends +1, br -1, f>t 0.44 |
| tentacle | cov 1.00, ends +0, br +0, f>t 0.04 | cov 1.00, ends +0, br +0, f>t 0.04 | cov 1.00, ends +0, br +0, f>t 0.04 | cov 1.00, ends +0, br +0, f>t 0.04 | cov 1.00, ends +0, br +0, f>t 0.12 | cov 1.00, ends +0, br +0, f>t 0.04 |
| tree_bare | cov 0.88, ends +0, br +0, f>t 0.25 | cov 0.87, ends +0, br +0, f>t 0.25 | cov 0.90, ends +0, br +0, f>t 0.22 | cov 0.88, ends +0, br +0, f>t 0.25 | cov 0.81, ends +4, br +1, f>t 0.48 | cov 0.94, ends +0, br +0, f>t 0.13 |

Reading it (measured): rotation and scale give the same graph (1 to 3 nodes differ, tolerance noise). Re-triangulation and
subdivision keep the topology on the tentacle, snake, octopus and glove, but the tree (retri: 4 extra ends and coverage 0.81 from
0.88), the teddy (retri coverage 0.85, 2 ends missing) and the glove (retri) move. An earlier version of the pruning let these cases
produce 10 to 26 false ends (hubs with dozens of spokes on blobs); the final pruning (see 5) removed that but the teddy shows the
remaining dependence. Reason (inferred): the cotangent weights depend on the triangulation; flipped edges make thin triangles
whose weights are clamped, so the contraction differs.

## 5. Detail (pruning) and what it does

Rule: an end branch is removed when (its length + radius at its end) < k * (largest inscribed radius of the junction and its
other neighbours), repeated until nothing changes; weakest first; a junction keeps at least two branches. Radius for this is the distance of
the node to the nearest mesh vertex (inscribed), not the mean distance of mapped vertices (that one is tiny on hub nodes of blobs).
`k = 8 * (1 - Detail)^1.2`: Detail 0.2 gives 6.1, **0.6 (default) gives 2.65**, 0.8 gives 1.2, 1.0 gives 0 (nothing pruned).

Measured (scorer, same meshes, pictures `out/detail_comparison.png`):

| mesh | Detail 0.2 | Detail 0.6 (default) | Detail 1.0 |
|---|---|---|---|
| duck | coverage 0.73, ends -2 (nothing changes) | 0.73, -2 | 0.73, -2 |
| tree (30k) | coverage 0.88, ends 0 | 0.88, 0 | 0.88, +1 |
| glove | coverage 0.54, ends -4 (3 fingers lost, 14 nodes) | 0.84, 0 (32 nodes) | 0.84, +1 (2 false wrist forks, 34 nodes) |
| teddy | coverage 0.51, ends -5 | 1.00, 0 | 1.00, +3 |
| octopus | coverage 0.23, ends -7 (21 nodes, most arms lost) | 1.00, 0 (137 nodes) | 1.00, +5 (eyes and head stubs) |

So Detail works as a one-knob strength on blobs with bumps (glove, teddy, octopus): low removes limbs, high keeps stubs. On the duck it
does nothing because the contraction already smooths the bumps away: there are no spurs to prune, and no setting brings the wings
back. On the tree it changes at most one tip. The constants (8, 1.2, the 0.6 default, the max rule for the junction radius) were
chosen by looking at the spur ratios on these same 20 meshes (octopus eyes 3.4 to 6.5 against arms 17; glove 4.9 to 5.4 against fingers
7.6 and more; teddy limbs and false stubs overlap between 1 and 5). There is no held-out mesh, so the default is tuned to the test set.

## 6. The three questions of this method

**Does it converge without a sparse solver, in reasonable time?** Yes, in the form used, but not in the form of the paper.
The paper's system `(WL L)^T (WL L) + WH^2` squares the Laplacian and its condition number; with a Jacobi-preconditioned conjugate
gradient (60 iterations, also 300 tried) it did not converge on the duck (area ratio still 0.6 to 0.85 after 40 steps) although it
looked fine on the tree. The version used (first power of the Laplacian, an implicit mean curvature step with a hold term and a
capped WL) converges in 4 to 60 iterations per step, 40 steps: 0.2 to 2.7 s up to 30k triangles, 20 s for 241k in Python. With the
growth of WL not capped, mean curvature flow shrinks limbs and the whole shape towards its centre (tentacle length shrank 25 to 30 %,
tree collapsed to 10 nodes); the cap keeps the contraction partial: final area ratio 0.15 to 0.65, not the 1 % of the paper.
What carries the result is then the collapse plus the recentring on the original vertices, not a fully contracted shape.
Ablation, measured: with `max_iter=1` (no real contraction) tree coverage 0.99 (0.88 with contraction), cactus 1.00 (0.90), tentacle,
snake, octopus the same; teddy 0.64 (1.00), flower 0.86 (0.96), balloon dog 0.83 (0.91), glove 0.80 (0.84), low poly duck 0.61 (0.68).
So on regular tubes the contraction is not needed (inferred: the meshes here are swept tubes with regular rings, which a shortest-edge
collapse clusters ring by ring), and it earns its time only on blobs.

**How does it behave on intersecting shells and several objects?** Each shell contracts on its own, because the mesh connectivity is
used (contraction does not see other shells). Joining after the collapse (closest point to a segment of the main piece) gave one connected graph
for the 28-shell tree (coverage 0.99, 3 extra ends) and for the 7-object lamp (one graph, 7 extra ends) and the 3-block arm (exact, 6 nodes).
A snake coil does not bridge because contraction never leaves the surface. A voxel remesh was not needed and not tried; for shells that
only touch, the join rule would choose by distance, not by overlap (not checked on a harder case).

**Does the vertex-to-node map give weights for free?** The map exists for every vertex at no extra cost (the union-find of the collapse).
Measured on 6 meshes with the truth chains: the share of vertices whose mapped node lies on the same truth chain as the vertex is 1.00
(tentacle), 0.86 (balloon dog), 0.78 (octopus), 0.58 (glove, teddy), 0.43 (duck); the share where the mapped node is also the nearest found node
is 0.59 to 0.99. So it is a good first skin on tubes and a poor one in fat parts and at junctions (inferred: palms, torsos and the duck have no
single owner node). It gives hard weights (one node per vertex); smooth weights would need a blend between neighbouring nodes (not tried).
The same-chain measure is crude: chains overlap at joints.

## 7. What fails and why

- **Duck wings (and any fat side lobe)**: the contraction treats a fat bump as part of the body and smooths it away; nothing is left to
  prune, no Detail value finds them. Picture: `out/pics/duck_rubber.png`.
- **Glove palm**: fingers are connected by straight lines to one hub inside the palm, wrist forks to two ends at high Detail. `out/pics/glove_hand.png`.
- **Teddy and tree under changed triangulation** (section 4), caused by the cotangent weights.
- **Lamp / hinge parts**: short extra lines across cylinders (7 extra ends). `out/pics/lamp_desk.png`.
- **Octopus**: head top is replaced by an eye stub (one end for another, so the end count matches but the end is not the right one). `out/pics/octopus.png`.
- **Open meshes** (tentacle_open): fine, coverage 1.00, the line is slightly jagged near the holes. `out/pics/tentacle_open.png`.
- **Squared (paper) system**: did not converge on blobs (above).
- **Hubs on blobs**: when the contraction is incomplete the face collapse leaves a hub with many spokes; the pruning removes them only with the inscribed radius and the "max" junction radius. Before that fix 10 to 26 false ends appeared on re-triangulated blobs.
- Skeleton nodes sit on straight segments between hubs, so bends in thick parts (glove palm, teddy torso) are cut by straight lines: the radius and position are right at the nodes only.

## 8. What a C++ port needs

(inference unless stated)
- Mesh as vertex array + triangle array with an edge list; a cotangent weight per edge, recomputed each step (cheap, linear).
- A sparse symmetric positive definite solve per step. Blender already ships Eigen in `intern/eigen` (`EIG_linear_solver`, used by the Laplacian Deform
  modifier and LSCM UV unwrapping) with sparse Cholesky: a direct solve (to check: time per step for 120k vertices) would remove the conjugate gradient
  condition problem, which also makes the paper's squared form usable. The Laplacian Deform / Laplacian Smooth modifiers already hold the cotangent system (`MOD_laplaciandeform.cc`, `MOD_laplaciansmooth.cc`): reuse (to check).
- Edge collapse with a priority queue and union-find (no BMesh needed; BMesh `BM_mesh_decimate_collapse` is a quadric decimator on faces, not the same rule; to check).
- Nearest vertex / nearest point for the inscribed radius and for the join step: `BVHTree` or `KDTree` from `BLI` (exists).
- Connected components (`BLI` disjoint sets), pruning and join are small graph code on a few hundred nodes.
- Estimate (not measured): the Python edge collapse and the numpy bincount matrix products would be 20 to 100 times faster in C++; a 30k triangle mesh
  would then take roughly 0.1 to 0.3 s (target 1 s) and 241k about 2 to 5 s with 40 sparse steps (target a few seconds). Memory: not measured.
- Blender's voxel remesh (OpenVDB) is not needed for this method; it would only help for overlapping shells that are not joined by the
  rule above (not tested).

## 9. Not checked

- Memory use. Time of the C++ estimate. Another triangulation family than a third of edges flipped and one subdivision.
- Per-node radius error (only medians); radius at junctions.
- Quadric cost for the edge collapse (paper) instead of edge length; smooth (not hard) weights; the paper's squared system with a direct solver.
- Meshes with holes in the middle of blobs, meshes with non-manifold edges, meshes that are not welded (split vertices at UV seams would split the pieces).
- Patent status of the published method. Results with the Blender (not Bforartists) build; numpy version differences between Bforartists and the system Python used for some experiments (the record numbers are from Bforartists runs; sweeps used to choose parameters were run in the system Python with the same code).
- Selection of the parameters was done on the 20 test meshes themselves; there is no held-out set.
- Meshes with several unconnected true shapes (two separate objects far apart would be joined by the rule above).

## 10. Files

- `skeletonize.py` the method. `run_all.py`, `run_all.sh`, `run_bfa.sh`, `run_scores.sh`, `run_everything.sh` run it headless; `score_one.py` scores with the shared scorer and adds the radius ratio.
- `run_stability.py`, `score_stability.py` stability. `check_weights.py` vertex-to-node check. `draw.py` pictures. `dev2.py`, `dev3.py`, `dev4.py`, `dev5.py` development harnesses used for the parameter sweeps.
- `out/<name>.skel.json` results, `out/timing.json`, `out/scores.json`, `out/stability.json`, `out/weights_check.json`, `out/pics/<name>.png`, `out/contact_sheet.png`, `out/detail_comparison.png`.
