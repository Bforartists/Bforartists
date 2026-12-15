# m1_voxel: centre lines by voxel thinning (Quick Rig from Mesh, #7301, stage 1)

Code: `skeletonize.py` (module), `run_all.py`, `run_scores.sh` / `score_all.py`, `draw_pics.py`, `draw_detail.py`, `run_stability.py` / `score_stability.py`.
Results: `out/` (graphs, `scores.json`, `timing.json`, `pics/`, `contact_sheet.png`), `sweep/` (Detail), `stab/` (stability), `res/` and `extra/` (resolution tests), `mem/`.
All numbers: Bforartists headless, Python + numpy, one default parameter set (Detail 0.75). The machine was shared with two other jobs, so times vary by up to 2x between runs (tree_bare measured 12 to 26 s).

## Method
Published ideas followed (from memory, no code copied; licence status not checked, all are old textbook techniques): topology-preserving thinning with simple points (Bertrand/Malandain test), distance-ordered removal (Pudney/Bertrand style), removal in 8 parity classes so parallel equals sequential, spur pruning by branch length against local radius (lambda-medial-axis idea).
1. Triangles of all objects, world space. Open boundary loops are capped with a fan (for the fill only).
2. Voxel size h = 1st percentile of the local thickness (inward ray from 6000 surface samples, hit on the far wall) / 2.5, raised until the mesh volume needs at most 6 million voxels.
3. Inside voxels: ray parity in columns per shell, shells united (overlap and open shells work). Stored sparse in 16^3 byte tiles.
4. Layer distance to the outside (order only), thinning by layers; a voxel goes if it is a simple point and has 2 or more neighbours. The simple-point test is a table over the 26-neighbour pattern filled on demand (2k to 35k patterns used).
5. Graph from skeleton voxels (26 neighbours, triangles cut), radius = exact BVH distance to the mesh.
6. Prune: terminal branch removed if length + r_tip - r_junction < tau*r_junction + noise. Detail d (0..1): tau = 2*(0.025)^d, noise = 12*(1-d) voxels. Close junction voxels merged, specks dropped, separate pieces bridged (gap <= 4 x sum of radii), chains smoothed, every 2nd node kept.

## Score table, all 20 meshes, default settings
ends/branches = found/truth (branch = degree 3 or more; an 8-arm junction shows as several). coverage = fraction of truth chain length within one truth radius of the found graph. f>t / t>f = mean distance in truth radii, found-to-truth and truth-to-found. Times: build structure / extract (thinning + graph) / radius + prune + finish.

| mesh | s total | build / extract / prune (s) | ends f/t | branches f/t | comps | coverage | f>t mean rel | t>f mean rel | spurious | h mm | voxels |
|---|---|---|---|---|---|---|---|---|---|---|---|
| duck_rubber | 0.36 | 0.18 / 0.17 / 0.00 | 4/4 | 1/1 | 1 | 0.85 | 0.24 | 0.48 | 0.05 | 4.1 | 5135 |
| tree_bare | 22.16 | 11.58 / 10.37 / 0.20 | 43/29 | 38/27 | 1 | 1.00 | 0.12 | 0.11 | 0.00 | 2.9 | 5636283 |
| tree_bare_shells | 14.82 | 8.20 / 6.47 / 0.15 | 74/29 | 56/27 | 1 | 1.00 | 0.12 | 0.11 | 0.00 | 2.9 | 5210206 |
| tree_bare_dense | 15.53 | 8.13 / 7.15 / 0.25 | 38/29 | 39/27 | 1 | 1.00 | 0.12 | 0.11 | 0.00 | 2.9 | 5405212 |
| tentacle | 0.33 | 0.09 / 0.22 / 0.01 | 2/2 | 0/0 | 1 | 1.00 | 0.10 | 0.09 | 0.00 | 5.0 | 44138 |
| snake_coiled | 0.18 | 0.09 / 0.09 / 0.00 | 2/2 | 0/0 | 1 | 1.00 | 0.16 | 0.16 | 0.00 | 6.9 | 11126 |
| tail_fluffy | 0.14 | 0.08 / 0.06 / 0.00 | 2/2 | 0/0 | 1 | 1.00 | 0.10 | 0.10 | 0.00 | 14.0 | 2747 |
| hose_loop | 0.10 | 0.07 / 0.02 / 0.00 | 0/0 | 0/0 | 1 | 1.00 | 0.14 | 0.13 | 0.00 | 15.7 | 642 |
| octopus | 0.61 | 0.12 / 0.48 / 0.01 | 9/9 | 3/1 | 1 | 1.00 | 0.16 | 0.16 | 0.00 | 3.7 | 59291 |
| starfish | 0.43 | 0.12 / 0.29 / 0.02 | 78/5 | 37/1 | 1 | 1.00 | 0.20 | 0.07 | 0.00 | 1.9 | 48166 |
| glove_hand | 0.19 | 0.10 / 0.09 / 0.00 | 7/6 | 3/2 | 1 | 0.99 | 0.29 | 0.28 | 0.01 | 5.7 | 1856 |
| cactus | 0.13 | 0.09 / 0.03 / 0.00 | 4/4 | 2/2 | 1 | 1.00 | 0.17 | 0.16 | 0.00 | 26.2 | 1865 |
| teddy_biped | 0.16 | 0.09 / 0.07 / 0.00 | 5/7 | 2/3 | 1 | 0.96 | 0.27 | 0.36 | 0.00 | 14.2 | 2331 |
| balloon_dog | 0.26 | 0.11 / 0.15 / 0.01 | 9/8 | 6/3 | 1 | 0.96 | 0.37 | 0.41 | 0.05 | 7.5 | 4197 |
| flower_stalk | 40.02 | 9.29 / 28.06 / 2.63 | 4866/7 | 3810/5 | 1 | 1.00 | 0.85 | 0.03 | 0.09 | 0.3 | 6000114 |
| lamp_desk | 3.19 | 0.78 / 2.33 / 0.06 | 164/2 | 97/0 | 1 | 1.00 | 3.61 | 0.08 | 0.74 | 1.1 | 669418 |
| scarf_ribbon | 1.73 | 0.42 / 0.98 / 0.34 | 1100/2 | 637/0 | 1 | 1.00 | 0.46 | 0.02 | 0.00 | 1.7 | 196984 |
| duck_rubber_lowpoly | 0.33 | 0.07 / 0.23 / 0.01 | 4/4 | 1/1 | 1 | 0.93 | 0.23 | 0.34 | 0.04 | 3.4 | 9044 |
| tentacle_open | 0.42 | 0.11 / 0.30 / 0.01 | 4/2 | 1/0 | 1 | 1.00 | 0.12 | 0.10 | 0.00 | 5.0 | 42801 |
| robot_arm_blocks | 0.09 | 0.07 / 0.02 / 0.00 | 3/2 | 1/0 | 1 | 0.99 | 0.30 | 0.31 | 0.01 | 15.9 | 631 |

Read: works (right ends, 1 component, coverage 0.96 to 1.0, distances 0.1 to 0.4 radius): tentacle, tentacle_open (4 ends instead of 2), snake_coiled (passes do not merge), tail_fluffy, hose_loop (cycle kept, 0 ends), octopus (all 8 arms plus the head end), cactus, duck, duck_lowpoly (4/4 ends), glove (5 fingers found, 1 extra end in the wrist), balloon_dog (9/8), teddy (5/7 ends: misses ears/one limb tip, coverage 0.96), tree_bare, tree_bare_dense, tree_bare_shells (all twig tips found, coverage 1.00, but 38 to 74 ends instead of 29: short spurs on the trunk at the points where branch ends sit inside it), robot_arm_blocks (3 shells bridged into one graph; 1 extra branch). Fails: starfish (78 ends), scarf_ribbon (1100), flower_stalk (4866), lamp_desk (164; 74 % of the length is spurious). Those four are flat sheets: see below.

Radius: measured by the exact distance to the mesh, so it follows the surface independent of voxel size; I did not score it against the truth radius (not checked numerically). Flat parts report half thickness, not half width.

## Detail comparison
`sweep/detail_compare.png` (rows duck, tree, glove; columns Detail 0, 0.25, 0.5, 0.75, 1.0). Ends/branches found (truth: duck 4/1, tree 29/27, glove 6/2):
| Detail | duck | tree | glove |
|---|---|---|---|
| 0.0 | 2/0 | 31/31 | 2/0 |
| 0.25 | 2/0 | 31/31 | 6/2 |
| 0.5 | 2/0 | 34/32 | 6/2 |
| 0.75 (default) | 4/1 | 43/38 | 7/3 |
| 1.0 | 13/5 | 454/329 | 16/8 |
Low Detail loses the duck wings and tail and the glove fingers; 1.0 is unpruned (voxel noise spurs, tree 454 ends). One setting works between 0.5 and 0.75; 0.75 was chosen by looking at the duck (it is the first value that keeps wings and tail). That choice used these meshes: no held-out test.

## Stability (score against the transformed truth; same default parameters)
rot37 = 37 deg about Z then X; retri = pairs of triangles joined and cut on the longest diagonal; retri_flip = 30 % of edges rotated (can fold the surface); subdiv = every edge split once. Plain row is the normal run.
```
mesh           variant      sec  ends f/t   brn f/t   cmp   cov   f>t   t>f
balloon_dog    plain               9/8       6/3        1  0.96  0.37  0.41
balloon_dog    rot37       0.17    8/8       3/3        1  0.94  0.33  0.53
balloon_dog    scale0.1    0.15    9/8       6/3        1  0.96  0.37  0.41
balloon_dog    scale10     0.16    9/8       6/3        1  0.96  0.37  0.41
balloon_dog    retri       0.63    9/8       5/3        1  0.95  0.40  0.42
balloon_dog    retri_flip   0.37    8/8       3/3        1  0.93  0.29  0.46
balloon_dog    subdiv      0.27    8/8       5/3        1  0.94  0.35  0.40
duck_rubber    plain               4/4       1/1        1  0.85  0.24  0.48
duck_rubber    rot37       0.33    4/4       1/1        1  0.92  0.23  0.34
duck_rubber    scale0.1    0.29    4/4       1/1        1  0.85  0.24  0.48
duck_rubber    scale10     0.30    4/4       1/1        1  0.85  0.24  0.48
duck_rubber    retri       1.03    4/4       1/1        1  0.94  0.27  0.36
duck_rubber    retri_flip   0.45    5/4       2/1        1  0.84  0.31  0.42
duck_rubber    subdiv      0.38    4/4       1/1        1  0.91  0.21  0.31
glove_hand     plain               7/6       3/2        1  0.99  0.29  0.28
glove_hand     rot37       0.15    7/6       4/2        1  0.98  0.32  0.29
glove_hand     scale0.1    0.16    7/6       3/2        1  0.99  0.29  0.28
glove_hand     scale10     0.16    7/6       3/2        1  0.99  0.29  0.28
glove_hand     retri       0.28    8/6       4/2        1  0.98  0.37  0.33
glove_hand     retri_flip   0.18   11/6       3/2        1  1.00  0.35  0.26
glove_hand     subdiv      0.26    6/6       2/2        1  1.00  0.28  0.26
octopus        plain               9/9       3/1        1  1.00  0.16  0.16
octopus        rot37       0.65   10/9       3/1        1  1.00  0.16  0.16
octopus        scale0.1    0.62    9/9       3/1        1  1.00  0.16  0.16
octopus        scale10     0.62    9/9       3/1        1  1.00  0.16  0.16
octopus        retri       1.31    9/9       3/1        1  1.00  0.15  0.15
octopus        retri_flip   0.90   10/9       2/1        1  1.00  0.15  0.14
octopus        subdiv      0.81    9/9       1/1        1  1.00  0.17  0.16
snake_coiled   plain               2/2       0/0        1  1.00  0.16  0.16
snake_coiled   rot37       0.21    2/2       0/0        1  1.00  0.11  0.10
snake_coiled   scale0.1    0.21    2/2       0/0        1  1.00  0.16  0.16
snake_coiled   scale10     0.16    2/2       0/0        1  1.00  0.16  0.16
snake_coiled   retri       0.57    2/2       0/0        1  1.00  0.18  0.18
snake_coiled   retri_flip  17.46  531/2     418/0        1  1.00  0.37  0.04
snake_coiled   subdiv      0.20    2/2       0/0        1  1.00  0.18  0.18
teddy_biped    plain               5/7       2/3        1  0.96  0.27  0.36
teddy_biped    rot37       0.19    5/7       1/3        1  0.91  0.29  0.41
teddy_biped    scale0.1    0.17    5/7       2/3        1  0.96  0.27  0.36
teddy_biped    scale10     0.17    5/7       2/3        1  0.96  0.27  0.36
teddy_biped    retri       0.58    6/7       3/3        1  1.00  0.23  0.21
teddy_biped    retri_flip   0.17    7/7       3/3        1  1.00  0.27  0.20
teddy_biped    subdiv      0.29    5/7       2/3        1  0.96  0.27  0.36
tentacle       plain               2/2       0/0        1  1.00  0.10  0.09
tentacle       rot37       0.39    2/2       0/0        1  1.00  0.09  0.08
tentacle       scale0.1    0.44    2/2       0/0        1  1.00  0.10  0.09
tentacle       scale10     0.41    2/2       0/0        1  1.00  0.10  0.09
tentacle       retri       0.89    2/2       0/0        1  1.00  0.09  0.09
tentacle       retri_flip  22.68  254/2     194/0        1  1.00  0.46  0.03
tentacle       subdiv      0.37    2/2       0/0        1  1.00  0.10  0.09
tree_bare      plain              43/29     38/27       1  1.00  0.12  0.11
tree_bare      rot37      18.28   56/29     42/27       1  1.00  0.12  0.12
tree_bare      scale0.1   24.92   43/29     38/27       1  1.00  0.12  0.11
tree_bare      scale10    21.71   42/29     38/27       1  1.00  0.12  0.11
tree_bare      retri      20.95   38/29     39/27       1  1.00  0.12  0.11
tree_bare      retri_flip  47.15  371/29    398/27       1  1.00  0.33  0.11
tree_bare      subdiv     19.64   41/29     39/27       1  1.00  0.11  0.11

```
Scale 0.1 and 10: identical graphs (the rule scales with the mesh). Rotation, subdivision and clean re-triangulation: ends within +-1 to +-3 (tree 56/43/38/41 against 43), coverage within 0.05. Failure: retri_flip (surface folded by the edge rotation) changes the thickness estimate (first-percentile is fragile): h drops to 0.9 to 1 mm on tentacle and snake, giving 250 to 530 ends and 20 s. The tree survives with 371 ends. So the resolution rule is the weak point, not the thinning.

## Resolution rule: what was measured
- Tree needs small voxels: at h 5.9 mm (thin percentile 5 instead of 1) twigs broke into 13 pieces; at 5.6 mm 8 pieces, at 4.5 mm 2 pieces, at 3.5 mm (3M budget) 1 piece, 34 ends, coverage 0.99, 8.6 s; at 2.9 mm (default) 1 piece, 43 ends, coverage 1.0. Twig diameter is 5 mm, so h up to about 0.7 x the thinnest diameter works, 1.2 x fails.
- Blobs and tubes want the opposite: duck and glove at h = thin/1 lose limbs (coverage 0.6 to 0.7); at thin/5 or /10 the duck gets 9 or 33 ends (voxel noise spurs, prune strength does not scale).
- Flat sheets want COARSE voxels: with h = thin thickness (thin_div 1) starfish gives 6/5 ends, 2/1 branches, coverage 0.97 (good); scarf 222 ends; at default fine h they give 78 and 1100. The thin-thickness estimate cannot tell a 5 mm tube (needs fine) from a 5 mm sheet (needs coarse). Rows in `extra/`.
- flower_stalk: leaf edges taper to 0.5 mm, so h hit the 6M-voxel cap (0.25 mm). The stems are found exactly (see pic), leaves become tangles (4866 ends), 40 s, 1.1 GB.

## Answers to the questions of the brief
1. Resolution rule that works for both duck and tree: none single. "thinnest thickness / 2.5, capped by a voxel budget" gives duck 4.1 mm and tree 2.9 mm (both good) but fails sheets (too fine) and is fragile to bad normals. Cost is set by voxel count, not triangles: tree 30k and 241k triangles take about the same (15 to 25 s, 5.4 to 5.6M voxels).
2. Adaptive or two-pass grid: yes needed to do it right. Evidence: coarse is right for sheets and blobs, fine only for the thin tubes of the tree. Not built. A coarse pass that finds the thin tubes (fragmentation or thin-thickness regions) and a fine grid only there would also cut the 5.6M voxels.
3. Spur pruning: branch protrusion (length + tip radius - junction radius) against the junction radius, plus a few voxels of noise length, one slider. Works on tubes and blobs. Does NOT work on sheets: the spurs are long and the radius is the half thickness.

## What fails and why
- Sheets (starfish, scarf, flower leaves, lamp base and shade): thinning leaves many long side branches across the sheet; pruning by radius cannot remove them. Pictures: `out/pics/lamp_desk.png`, `starfish.png`, `scarf_ribbon.png`, `flower_stalk.png`. Also the curve stops about one half-width short of the end of a sheet.
- Extra ends on the trunk of the shell tree (overlap bumps), extra end in the glove wrist, teddy ears missing at default.
- Skeleton end points stop about one radius before the tip of a blob (duck head, beak not reached).
- Open meshes: capping boundary loops works for the tentacle with holes (4 ends instead of 2, a short fork at the open base). Non-planar or huge holes not tested. Ray-parity majority vote over 3 axes is the fallback for shells that stay open.
- Python speed: 11 to 26 s on the 30k-triangle tree (target under 1 s), flower 40 s.

## Time by step (seconds, default, tree_bare 30k triangles, one run each, shared machine)
gather 0.1-0.25, thickness + size 0.1-0.3, fill (parity) 4-7, tiles + layer distance 4-8, thinning 10-14, graph 0.06, radius 0.07, prune and finish 0.13. Small meshes: 0.1 to 0.8 s in total.
Memory: peak process 1.0 to 1.1 GB for 5.6M voxels (about 230 MB is the program itself); tile bytes themselves 108 MB; most of the rest is int64 temporaries.

## C++ port needs
- Sparse tile grid (16^3 bytes + tile index) as here; the neighbour pattern table (26-bit, only some 10^4 patterns ever occur; could be a precomputed lookup or on-demand cache). Thinning is local and parity-class parallel, so it threads well.
- Distance layers by BFS (cheap). Fill: Blender already has BVH (ray, nearest point) and OpenVDB voxel remesh / mesh-to-volume with a narrow band, which could replace my column parity and give a signed distance field (to check; resolution and memory behaviour with the 5 mm twig case not tested).
- Prune/graph: small (under 10k nodes), plain C++.
- Estimate (not measured): voxel loops in C++ 20 to 50 x faster than numpy, so the tree at 5.6M voxels would be about 0.5 to 1.5 s single-threaded, more with threads; the 250k-triangle case costs the same since time follows voxels. A real adaptive grid would be needed to make it robust and fast.

## Not checked
Radius error against truth; the 25 % rule on tube parts. Real production meshes (non-manifold, flipped normals, huge scenes). Hole capping beyond the one test mesh. Several unrelated shapes in one call (bridging would join them). Timing on an idle machine. Large voxel counts above 6M. Automatic choice of resolution by shape type. Blender (non-Bforartists) run. Mesh with modifiers beyond evaluated mesh. Licence of the techniques ("not checked").
