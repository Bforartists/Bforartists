# What the C++ port of Quick Rig from Mesh needs, step by step (round 2)

Python prototype `bfa_quick_rig` (stage 2 of #7301, round 2). One section per step; each is one file in the add-on, so the port can follow the same order.
"Exists" means something in the Bforartists/Blender source tree that was looked up by name (not run). Times are the Python times of `FINDINGS_R2.md`.
Estimates are marked as estimates. Sections marked NEW or CHANGED differ from round 1.

## 0. Operator and data model (CHANGED)

- One operator, Object Mode, selected mesh objects, `REGISTER | UNDO`, options in the redo panel: Shape (Auto, Limbs and Sheets, Blob, Separate Pieces), Detail, Bone Length (Auto or factor),
  Max Bones, Straighten, Root, Weights, Symmetry, In Front.
- Result is plain data: one armature object, ordinary bones, one bone collection `Deform`, vertex groups named after the bones, an Armature modifier first in the stack,
  mesh parented to the armature with the parent inverse set. No drivers, no new DNA. (`ED_armature_*` edit-bone API, `BKE_modifier_new`, `BKE_object_defgroup_*`.)
- NEW: three custom properties on the armature DATA, following the rig description convention (`_misc/anim-rig-08-rig-description.md`, section 2.2): `bfa_rig_version` = 1,
  `bfa_rig_prov` = `kit`, `bfa_rig_origin` = `quick_rig`. In C++: `IDProperty` on `bArmature` (`IDP_AddToGroup`, `IDP_NewInt`, `IDP_NewString`). Plain Blender keeps and ignores them
  (checked: a posed file evaluates identically, 0.0 m difference on 6 of 6). The rig description proper (ids on bones, parts) is not written: this is only the "made by" tag.
- Limbs that start at the body surface have a parent link without `BONE_CONNECTED` (offset kept). Bone `parent` is the nearest of the two parent bones next to the attach joint.
- Everything between "gather" and "bones" works on plain arrays and has no Blender data in it: it can be a `blender::` free function library with tests.
- Undo: one operator, one memfile undo step. A script calling the operator must pass `undo=True`.

## 1. Gather (`pipeline.analyse`, `graph.gather_world`)

Unchanged: world-space vertices and triangles of the evaluated meshes, one BVH. Python: 4 ms at 4000 triangles, 0.1 s at 241k.

## 2. Centre line, limbs and sheets: mesh contraction (`skeleton_contract.py`) and 3. blobs: voxel thinning (`skeleton_voxel.py`)

Unchanged (round 2 did not touch them). See the round 1 estimates: contraction roughly 600 to 800 lines, voxel thinning roughly 1000 to 1300 lines, both not measured in C++.
CHANGED use: the methods are always run at Detail 0.6 or higher (`graph.centre_line` clamps lower values); Detail below 0.6 prunes limbs by size afterwards (section 6).

## 4. Auto: which method, and when no centre line at all (`graph.centre_line`, `pieces.detect`) (CHANGED)

1. NEW: separate rigid parts first. Shells (`BLI_disjoint_set` over triangles; exists), every shell closed (each edge used twice), 3 to 40 shells, touching = triangle-box overlap
   of the shells grown by 0.5 % of the size (`BLI_bvhtree_overlap`; exists) OR closest vertices nearer than 0.35 of the thinner shell's smallest box side (KD tree `BLI_kdtree_3d`; exists),
   one connected group with at least 3 shells covering 60 % of the triangles: then no centre line is computed (chair 0.01 s, lamp 0.02 s in Python).
2. Contraction, join, count ends E_c; more than 12: keep contraction. Otherwise voxel thinning, E_v; take it when E_c <= E_v <= E_c + max(3, E_c / 4).
   NEW: on an OPEN mesh (an edge used by one triangle) the lower bound is dropped: voxel thinning is taken when E_v <= E_c + max(3, E_c / 4) (trousers: 11 ends against 2).
The thresholds are fitted to the test shapes (see `FINDINGS_R2.md`: not a held-out test); keep them as named constants and expose the choice in the redo panel.

## 5. Graph clean-up (`graph.py`) (CHANGED)

- Inside radius, joining pieces, refine, root: as in round 1 (BVH nearest point, BVH overlap, ray casts, Dijkstra).
- NEW `merge_hubs`: two junctions joined by a path of nodes with two neighbours shorter than one inside radius (the larger of the two) become one node at the middle; on a mirror symmetric
  shape a hub within 0.6 radii of the plane is put on it. Repeated until nothing changes. Small graph code, about 60 lines.
- CHANGED `through_child`: the child that carries the most volume beyond the junction continues the chain: sum over the edges below of (mean inside radius)^2 x edge length, times
  (1 + 0.25 x cos of the turn) for non-root junctions. NEW: a junction whose two best children are mirror twins (volumes within 70 %, opposite sides of the plane, far points mirror
  images within one radius) ends the chain, both start new chains (the two ears). The links are decided again after `place_junctions` has re-hung the limbs (volumes change).
- `place_junctions` unchanged; it now also records the exit node (the point where the limb leaves its parent's volume) in `Tree.placed`.

## 6. Chains and bones (`chains.py`) (CHANGED, about 600 lines of plain C++, no library)

- NEW limb start: the chain starts at the exit node (OFFSET, default), the nearest of the two bones next to the attach joint is the parent, no connection. CONNECTOR (one short bone from the parent's
  line to the exit node) and CENTRE (round 1) exist as options for tests; OFFSET was chosen by posing (FINDINGS_R2.md section 1).
- NEW `prune_small_limbs`: leaf chains whose share sqrt(volume share x length share) of the piece is below 0.078 x ((1 - Detail)^4 - 0.4^4) are removed, repeated (Detail 0.6 and above: nothing).
- NEW roles: `assign_roles` (mirror pairs on the main chain: leg when the tip is within max(6 % of the size, 2 radii) of the ground, wing when flat (PCA of the vertices nearest to the chain), else arm;
  a midline side chain: neck when it climbs, else tail; at most 3 pairs), `name_chains`; the main chain gets at least 3 bones on a symmetric shape with at least 2 child chains; the last
  joint of a leg is moved down to 1 % of the size above the lowest point. These exist for the Puppet Pose map (FINDINGS_R2.md section 3), not for the names.
- Straightening: tolerance = max(1.0 x radius, voxel noise, min(2 % of the chain length, 1.5 radii)). A limb that starts at the surface has at least 2 bones from 1.2 radii on (4 radii before).
- Symmetry: the main chain is snapped to the plane within 2.5 x the tolerance (a spine 5 mm off the plane made every pair "free" in the Puppet Pose map).

## 7. Weights (`weights.py`, `build.bind_pieces`) (CHANGED)

Smooth and Automatic as in round 1. NEW Separate Pieces: weight 1 on the bone of the part (`vertex_bone` from the analysis; for an object whose vertex count differs from the evaluated one,
rigid by the nearest bone). No search at all: O(vertices).

## 8. Armature, vertex groups, modifier, remove (`build.py`, `pieces.py`) (CHANGED)

`ED_armature_ebone_add`, parent and connect flags, bone collections, roll, vertex groups, Armature modifier, parenting as in round 1.
NEW `pieces.build`: one bone per shell, head at the contact point with its parent shell (mean midpoint of the closest vertex pairs within 1 % of the size of the smallest distance), tail at the far end of the
shell along the direction head to centroid (longest PCA axis when the contact is at the middle); the root is the shell on the ground, or the shell touching most others when several stand on it.
NEW Remove: finds the rig by the armature data property (old rigs without it by the chain-name prefix), removes the groups named after the deform bones, the Armature modifier, the parent, the armature,
and every bone shape object that no other pose bone uses (Quick Bendy Bone leaves one); `BKE_id_delete`, `BKE_libblock_free_us`.

## 9. Things the port should decide, not copy

- The constants of round 1 (0.03 x size floor, 0.6 x radius floor, Auto thresholds, join limit) and these new ones, all fitted by eye on the 38 test shapes: hub radius factor 1.0, mirror twin ratio 0.7,
  volume vs straightness 0.25, Detail share 0.078 and power 4, straightening floor 2 % and cap 1.5 radii, 3 bones for a main chain, pieces: 0.35 of the thickness for "touching", 3 to 40 shells.
- A single symmetry plane at the middle of the box; a port should use the object's local X plane or let the user choose.
- The role names (leg, arm, wing, tail, neck, head) are guesses from geometry. The tool that reads them is the Puppet Pose map, which reads structure only (section 3 of FINDINGS_R2.md); do not make a feature depend on the names.
- The rig description proper (stable bone ids, parts, switches) is not written; when the native rigging add-on defines it, Quick Rig should write it instead of the three tag properties.
- Weights come from the original vertices; modifiers that change the vertex count before the Armature modifier are not accounted for.
