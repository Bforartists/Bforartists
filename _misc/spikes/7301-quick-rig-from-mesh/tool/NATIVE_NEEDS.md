# What the C++ port of Quick Rig from Mesh needs, step by step

Python prototype `bfa_quick_rig` (stage 2 of #7301). One section per step; each is one file in the add-on, so the port can follow the same order.
"Exists" means something in the Bforartists/Blender source tree that was looked up by name (not run). Times are the Python times of FINDINGS.md section R4.
Estimates are marked as estimates.

## 0. Operator and data model

- One operator, Object Mode, selected mesh objects, `REGISTER | UNDO`, options in the redo panel: Shape, Detail, Bone Length (Auto or factor), Max Bones, Straighten, Root, Weights, Symmetry.
- Result is plain data: one armature object, ordinary connected bones, one bone collection `Deform`, vertex groups named after the bones, an Armature modifier first in the stack,
  mesh parented to the armature with the parent inverse set. Nothing else: no drivers, no custom properties, no new DNA. (`ED_armature_*` edit-bone API, `BKE_modifier_new`, `BKE_object_defgroup_*`.)
- Everything between "gather" and "bones" works on plain arrays (positions, triangles, graph nodes with radius, edges) and has no Blender data in it: it can be a `blender::` free function library with tests.
- Undo: one operator, so one memfile undo step. A script calling the operator must pass `undo=True` (known Blender behaviour, see the sister prototype's review).

## 1. Gather (`pipeline.analyse`, `graph.gather_world`)

World-space vertices and triangles of the evaluated meshes (`Object::runtime->mesh_eval`, `BKE_mesh_calc_loop_tri`), one BVH over all triangles (`BKE_bvhtree_from_mesh`, exists).
Python: 4 ms at 4000 triangles, 0.1 s at 241k (numpy). BVH build in Python is the slow part for big meshes (0.4 s at 241k); in C++ it is shared with the rest.

## 2. Centre line, limbs and sheets: mesh contraction (`skeleton_contract.py`)

Needs, in C++ (roughly 600 to 800 lines, estimate):
- per-step cotangent Laplacian with hold weights (the cotangent weight function exists: `cotangent_tri_weight_v3`, used by the Laplacian Deform modifier);
- a symmetric positive definite solve per step. Python uses a matrix-free conjugate gradient, 40 steps, 491 to 624 iterations in total (stage 1 numbers). Eigen is in `intern/eigen`
  (`EIG_linear_solver_*`, sparse). The system changes every step, so a direct factorisation is redone 40 times: measure before choosing (not measured);
- edge collapse with a priority queue and union-find (`BLI_heap.hh`, `BLI_disjoint_set.hh` exist; BMesh `BM_mesh_decimate_collapse` is a quadric decimator, not this rule);
- recentre on the original vertices, node radius, spur pruning ("Detail"): small graph code on a few hundred nodes.
Python times (stage 1, still true): 0.04 to 2.7 s up to 30k triangles, 31 s at 241k. Estimate for C++: 20 to 100 times faster (0.1 to 0.3 s at 30k, 2 to 5 s at 241k). Not measured.

## 3. Centre line, blobs: voxel thinning (`skeleton_voxel.py`)

Roughly 1000 to 1300 lines (estimate): inside test by ray parity per voxel column (or OpenVDB `GEO_mesh_to_volume`: whether it handles open and overlapping shells the way the prototype's capping and union do is not checked),
a sparse 16^3 tile grid, distance layers, topology-preserving thinning with a 26-neighbour simple-point table (precomputed 2^26 bits = 8 MB, or on-demand cache), graph, spur pruning, radius by BVH.
Python: 0.1 to 0.6 s on blob-sized shapes (duck 0.2 s), 12 s on the tree, 32 s on the flower; memory about 1.1 GB at 5.6 M voxels. Time follows the voxel count, not the triangle count.

## 4. Auto: which of the two (`graph.centre_line`)

Contraction first, join the pieces, count end points E_c. More than 12: keep contraction, do not run voxel thinning at all. Otherwise run voxel thinning, E_v, take it when E_c <= E_v <= E_c + max(3, E_c / 4).
Cost: the second method only for shapes with 12 ends or fewer, which are the cheap ones.
The thresholds were tuned on the 28 shapes of the review (see FINDINGS.md R1: this is not a held-out test); a C++ port should keep them as named constants and expose the choice (Shape: Limbs and Sheets / Blob).

## 5. Graph clean-up (`graph.py`)

- Inside radius of every node: `BVHTree::find_nearest` (exists). One query per node (a few hundred). In C++ microseconds.
- Joining pieces (weak point 2): shell labels per triangle (`BLI_disjoint_set`), per-shell BVH trees grown by 0.25 radius and a tree-tree overlap test (`BLI_bvhtree_overlap`, exists, the same call the Python `BVHTree.overlap` makes), plus the gap rule between centre-line samples. Kruskal over pieces. Small.
- Refine (centre of the cross-section): 12 rays per node per round, 3 rounds, `BLI_bvhtree_ray_cast` (exists). Python: 0.5 s for 1500 nodes; C++ would be a few ms.
- Root: lowest ground nodes, tree centre by Dijkstra from each (limit 40): small graph code.
- Tree, through child (thickest and straightest), junction placement (walk the child, nearest point on the parent line, back-extended line): small graph code, about 300 lines. No library needed.

## 6. Chains and bones (`chains.py`)

Douglas-Peucker with a per-point tolerance, anchor joints at junctions, bone length rule with a floor, at least 2 bones on a limb longer than 4 radii, stub removal, safety limit on the number of bones, symmetry pairing by resampled polylines,
names. About 400 lines of plain C++ (no library). The mirror test needs `BLI_bvhtree_find_nearest` on the mesh (exists).

## 7. Weights (`weights.py`)

Smooth: vertices x bones capsule distances; a bone count of a few hundred and a vertex count of 15k to 241k makes this the biggest cost in Python (0.2 s at 15k x 142 bones, about 4 s at 120k x 142). In C++ it is a loop over vertices with a spatial search over bone capsules (a BVH over bones or a uniform grid); there is no need for a dense vertices x bones matrix.
Automatic: Blender's own (`ED_object_vgroup_calc_from_armature`, exists, bone heat); the prototype checks that every vertex got a weight and otherwise falls back to Smooth.
Rigid pieces: shell labels (exists in step 5) and a majority vote of the nearest bone per shell.

## 8. Armature, vertex groups, modifier (`build.py`)

`ED_armature_ebone_add`, parent and connect flags, `bone collections`, roll by `ED_armature_ebone_roll_to_vector`, vertex groups `BKE_object_defgroup_add_name` + `BKE_defvert_add_index_notest`, `BKE_modifier_new(eModifierType_Armature)`, parenting with `ED_object_parent_set`
(or set the parent and the inverse by hand as the prototype does). Remove operator: the same calls in reverse; the prototype finds "its" rig by bone names (root, spine.NNN, limb.X.NNN with optional .L/.R) because no custom property is allowed.

## 9. Things the port should decide, not copy

- The 0.03 x size floor on bone length, the 0.6 x radius floor in `finish_radii`, the stub threshold (0.8 + 2.5 x (1 - Detail) radii) and the Auto thresholds are numbers fitted by eye to 28 shapes.
- The join limit (gap up to 1.0 x the thinner piece's thickness) decides what "touching" means; it is one number a user may want to see.
- A single symmetry plane at the middle of the box; a port should use the object's local X plane or let the user choose.
- Weights come from the original vertices; modifiers that change the vertex count before the Armature modifier are not accounted for.
