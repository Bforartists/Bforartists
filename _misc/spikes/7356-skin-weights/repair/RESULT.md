# Repair of today's automatic weights (#7356, step 2)

> **Read with [the review](review/REVIEW.md).** Where the two differ, the review's number counts. File and folder names below are those of the research workspace: result files, most pictures and superseded copies are not included ([folder guide](../README.md)).

> **What the review changed in the reading of this record:** size matters less than position (the "times 10" row was measured on characters already 8 to 14 m away); a sleeve is repaired only when none of its points sees a bone; "meshes that need no repair come out as today" holds for 38 of 50 character runs, the rest differ slightly; fix 1 must compare places, not point numbers, and changes characters at the origin too.

Measured in Bforartists 5.3.0 (Blender 5.4.0 Alpha core), headless, with a Python wrapper around today's
operator. Nothing was built.

## 🌍 In short

"With Automatic Weights" was made to fail on purpose, and the causes were read in the code. The wrapper
repairs the total failures: on all 25 cases of the test bench every point has weights, where today 3 cases
get none at all. Meshes that need no repair come out as today. Along the way a fourth cause turned up that
the design does not name, and it is the largest one for results: **today's weights depend on where the
character stands and how big it is, even when nothing fails.** A ray can be stopped by the triangles of the
very point it starts from. The wrapper does not fix that by default. A small native change does.

## 🎨 For the artist

### Why

You press the button and get "Bone Heat Weighting: failed to find solution for one or more bones". The mesh
does not follow the bones at all. Or it says nothing, and a sleeve stays behind.

### What stops failing

| Situation | Today | With the repair |
|---|---|---|
| 🐜 Character built very small (about 2 cm tall, or a 3 mm hand) | Nothing is weighted, on all five test characters | Weighted, bends almost like the full size one (head: less close) |
| 🧱 Very dense mesh at normal size (540,000 points) | Nothing is weighted | All weighted, but it takes 108 s and about 4 GB |
| 👕 A sleeve or layer that completely covers the skin in one mesh | The layer gets nothing, with no message | The layer gets weights from the bones inside |
| 🔺 One tiny loose triangle away from the body | Usually nothing is weighted | All weighted |
| ✂️ One flat triangle (three points on a line) | Nothing is weighted | All weighted |

### What it looks like

Before: move a bone and the mesh, or the layer, stays where it was. After: it follows.

### What the repair does not cure

- 📍 **A character that stands away from the world origin** gets different, and worse, weights. On the test
  dog moved 10 m up, a bent leg lands up to 29 % of the dog's size away from where it should. An optional
  switch (`centre`) cures most of it, but it also changes characters that showed no error, so it is off.
- 👚 **Clothes joined into the body that are only partly hidden.** A shirt of which a few points can see a
  bone gets those bones everywhere. There is no gap and no message. The switch "every piece alone" cures it.
- 👁️ **Eyeballs** are still bent by eyelid and brow bones, as today.
- 🧵 **Unwelded seams** (split edges) open when posed, as today.

## 🔧 Technical details

### 1. What the code does

`meshlaplacian.cc` unless named otherwise.

| Question | Answer |
|---|---|
| Which bones can heat a point? | `heat_set_H` (503-538): only those within 1e-4 (relative) of the smallest distance. The distance is made longer when the point's normal looks away (`heat_source_distance`, 471-486). If the closest bone is hidden, there is no second choice: `H = 0` |
| When is a bone hidden? | `heat_ray_source_visible` (434-469) casts from the point to the bone; `bvh_callback` (364-394) stops it at any triangle that faces the ray, **the point's own triangles included**. The start is nudged by `vector * 1e-5` (453) |
| When does a point get nothing? | (a) the whole solve fails; (b) its connected piece has no heat at all; (c) every bone gives it less than 0.025 (`heat_limit_weight`, 610-622) |
| When is the whole solve abandoned? | One matrix is factorised for all bones (least squares, `M^T M`, sparse LU in `intern/eigen/intern/linear_solver.cc`). A row of zeros, or a piece with no heat whose pivot comes out as exactly zero, fails it. `heat_bone_weighting` breaks at the first bone (793-796); `armature_skinning.cc` 446-448 only warns |
| What depends on size? | `cotangent_tri_weight_v3` returns 0 when the cross product (twice the area) is at most `FLT_EPSILON`, about an edge of 0.4 mm. `max(mindist, 1e-4)` (530). The ray nudge is relative to the ray, but float precision is relative to the distance from the origin |
| Loose pieces | The matrix is block diagonal, so pieces are already separate systems. They meet only through the rays (one piece hides bones from another) and through the shared factorisation |
| Non-manifold edges | The cotangent weight is divided by the number of faces on the edge (172-174). No failure seen |

### 2. Smallest reproductions (`tests/shapes.py`, at size 1 unless said)

| Cause | Reproduction | Message | Points without weights today | Repair that cures it |
|---|---|---|---|---|
| Size | two spheres, eyeball inside, sleeve at 0.001 | the failure above | 100 % | scale |
| Covered layer | tube inside an open sleeve | none | 50 % (the sleeve) | pieces |
| Stray piece | capsule plus a far small triangle | the failure above (at 0.1 and 10: none) | 100 % (at 0.1 and 10: 3 points) | pieces |
| Flat triangle | three points on a line on the cap | the failure above, at every size | 100 % | pieces (without flat triangles) plus fill |
| No failure | open tube, holed tube, inward normals, doubled point, loose point, eyeball inside | none | 0 % | none needed |

With all repairs, every shape is fully weighted at all seven sizes.

### 3. Each repair alone, points without weights

| Case | today | scale | pieces | fill | all |
|---|---|---|---|---|---|
| sleeve over arm (218) | 108 | 108 | 0 | 0 | 0 |
| flat triangle (112) | 112 | 112 | 2 | 0 | 0 |
| stray triangle (113) | 113 | 113 | 0 | 0 | 0 |
| light biped x0.001 (666) | 666 | 0 | 666 | 0 | 0 |
| light biped x0.01 | 666 | 0 | 122 | 0 | 0 |
| heavy biped x0.1, 5 objects (6388) | 4466 | 0 | 326 | 0 | 0 |
| head x0.1 (5722) | 5722 | 0 | 899 | 0 | 0 |
| heavy biped joined, moved 10 m up | 498 | 498 | 0 | 0 | 0 |

- **scale** is the repair for size. **pieces** is the repair for layers, stray pieces and flat triangles.
- **fill** alone removes every gap, but where nothing was solved it can only hand each point its nearest
  bone. On the light biped at x0.001 that bends 3.9 % of the height away from the right shape, against
  0.27 % with scale. It is a safety net, not a repair.
- All five characters (light and heavy biped, realistic hand, dog, stylized head) get **nothing** today at
  0.001 and 0.01 times their size; head and heavy biped body also at 0.1.

### 4. Test bench, 25 cases (`results/bench`, `results/bench_compare.json`)

| | today | repaired |
|---|---|---|
| Cases with no weights at all | 3 (two bodies x0.01, 540k points) | 0 |
| Wrong-part weight, mean, median of the cases nobody failed | 0.79 % | 0.79 % |
| Time, light and heavy character | 0.01 to 1.9 s | 0.02 to 1.9 s |
| 200k points | 26.6 s | 27.5 s |
| 540k points | fails after 8 s | 108 s, 3.9 GB extra memory |

Point by point, on the cases where today's method gives weights:

- 15 identical.
- `quad_dog`: up to 0.0058, because today's operator can store a weight slightly above 1 and Python
  clamps it (with all repairs off, the two bench meshes checked are identical to today).
- The others differ by at most 0.035 (male body with face bones, 6 points above 0.01): **scale** fired x2
  because one real triangle was below the tolerance. This is the change the design expects.

### 5. 🔎 Finding: results depend on place and size without any failure

Today's operator only, same character, nothing dropped, no error:

| Change | light biped | hand | dog |
|---|---|---|---|
| times 2, 8 or 1024 (exact in float) | 0 | 0.00006 | 0 |
| times 10 | 0.08 | 0.33 | 0.47 |
| moved (10, 7, 3) m | 0.74 | 0.97 | 0.95 |

Largest weight difference. A numpy re-statement of the solver (`tests/shadow.py`, single-segment bones)
matches today's weights (difference 0.0007 at most). With **one change, a ray ignores triangles that hold
its own point**:

| Largest difference to the same character at its own size | light biped | hand | dog |
|---|---|---|---|
| times 10, times 1000, moved 1, 10 or 100 m: today | up to 0.51 | up to 0.66 | up to 1.00 |
| same with the change | 0.0000 | 0.0003 | 0.012 |

The test characters stand 8 to 14 m from the origin. There, today's weights differ from the changed solve
on 100 of 666 points (light biped), 516 of 831 (hand) and 390 of 590 (dog), by up to 0.48 and 1.5 % of
size when posed. On the stylized head, standing 8.7 m away, the mean difference is 0.11 and posed 8.6 %.

**What "safe size" means.** Size alone is not it. A safe copy is (a) large enough that no real triangle is
below the tolerance, (b) near the origin, (c) scaled by a power of two so that nothing else changes. (a) and
(c) are on. (b) is the `centre` switch:

| `centre` on, against the changed solve | largest | mean | posed |
|---|---|---|---|
| light biped, hand, dog | 0.012 or less | 0.0001 or less | 0.00 % |
| heavy biped body | 0.14 | 0.0013 | 0.00 % |
| stylized head | 0.91 | 0.0084 (today 0.11) | 1.7 % (today 8.6 %) |

So centring is a large improvement, not a full cure. It is off because it changes meshes that showed no
error. That is a decision for the maintainer.

### 6. Loose pieces: what was measured

Two modes: `on_failure` (default: only pieces left more than half empty) and `always`.

| Case | today (joined) | `on_failure` | `always` |
|---|---|---|---|
| Heavy biped with clothes joined: shirt | 50 % each on the two breast bones | same as today | same as when the shirt is a separate object |
| Same, posed difference to separate objects | 22.6 % of height | 22.6 % | 0 |
| Bench `body_male_shell_joined`, wrong-part mean | 0.77 % | 0.77 % | 0.82 % (as the separate-object case) |
| Bench `wing_bird` (4 pieces), wrong-part mean | 1.34 % | 1.34 % | 1.76 % (worse; up to 0.91 per point) |
| 500 small spheres (17,000 points) | 0.1 s, 306 points empty | 0.35 s, 0 empty | 7.4 s, 0 empty |

`always` removes all hiding between pieces. That helps a covered layer and hurts where one piece rightly
hides a bone from another. The bench shows no gain for it, so it is not the default.

Eyeball inside the head (piece that no bone needs to pass through):

| Choice | Weight spread across the eye | Worst edge stretch in the bends |
|---|---|---|
| whole-mesh solve (today), or alone | 0.995 | about 310 % |
| copy from the nearest surface | 0.91 | about 2500 % (worst, rejected) |
| one averaged weight for the whole piece | 0 | 16 % |

A piece inside another is treated like any other piece. Making eyes rigid is a rule of its own and is not
part of this repair.

Seams (skin cut into 7 to 14 unwelded parts): seam gaps are as large today as with `always`
(up to 0.69 to 0.97). The repair neither causes nor cures them.

### 7. The method (`methods/native_repaired.py`)

| Option | Default | What it does |
|---|---|---|
| `scale` | on | Only if a real triangle would be dropped: power-of-two factor on temporary copies |
| `scale_mode` | `needed` | `unit` always brings the copy to 1 to 2 units (changed nothing at own size on the five characters) |
| `centre` | off | Moves copies of a far-away character to the origin |
| `pieces` | `on_failure` | Solves a piece alone; `always` for every piece |
| `fill` | on | Spreads from weighted neighbours, then nearest weighted surface, then nearest bone |

On every run the caller's transforms, mesh, parent, selection and active object were checked and left as
found, with one Armature modifier (groups on, envelopes off) and one group per deform bone.

## 🛠️ Plan for the native fix

All in `meshlaplacian.cc`, plus one call in `armature_skinning.cc`. Each upstream hunk small and marked
`/* BFA - why */`, new code in new functions. No DNA, RNA or file change. The envelope path is untouched.

| # | Change | Where | Clean meshes |
|---|---|---|---|
| 1 | **A ray skips triangles of its own point.** Add `source_vert` to `BVHCallbackUserData`, set it in `heat_ray_source_visible`, return early in `bvh_callback` | 3 hunks of 1 to 3 lines | **Change** (today's noise goes). Needs a yes from the maintainer |
| 2 | **The solve cannot fail.** New `heat_pin_unsolvable()`: join points only over triangles with non-zero weight; every group without any `H > 0` gets `H = 1` with no right-hand side | new function, one call after the `heat_set_H` loop | Byte identical: nothing is pinned |
| 3 | **Covered pieces get heat.** New function: for points of a group left without heat, run `heat_set_H` again, ignoring triangles of other pieces | new function, one test in `bvh_callback` | Byte identical |
| 4 | **Fill.** New `heat_fill_unweighted()` after the bone loop: spread over edges, then nearest weighted point of the same mesh (the BVH tree is already there) | new function, one call | Only points that have no weight |
| 5 | **Size.** New `heat_safe_scale()` before the call to `heat_bone_weighting`: if a real triangle is below the tolerance, multiply `verts`, `root`, `tip` by a power of two (they are local copies) | new function, one call | Byte identical when no triangle is dropped |

Order: 2, 4 and 5 are safe alone. 3 needs 2. Number 1 is the one that changes results and should be its own
pull request with before and after pictures. `every piece alone` would be the same test as in 3, applied to
all points: one line, no extra solves, so the 500-piece cost disappears.

Risks:

- Weight Paint mode: fill must respect the selected bones, the vertex mask, locked groups and mirroring.
  Simplest first version: fill only when parenting.
- Fill from another object (a separate layer that got nothing) is not possible inside the per-object call.
- A group with very few heat points still spreads them over everything. Only 1 and "every piece alone"
  reduce that.
- Number 2 pins an arbitrary value. The pinned block should be tried with obtuse triangles (negative
  weights) before shipping.
- Merges: the file rarely changes upstream; hunk 1 sits in code that has been stable for years.

## Not checked

- No C++ was written or built. Numbers for the native plan come from the numpy re-statement, which covers
  only fix 1, only single-segment bones and only one mesh per character. Fixes 2 to 5 are reasoned, not tested.
- No picture was looked at; every statement rests on numbers. Nothing was tried by hand in a window.
- B-Bones: present in the character tests, not isolated as a cause.
- Mirrored weighting, Weight Paint mode, locked groups, shape keys, objects with shear or negative scale,
  parented or constrained inputs, meshes already carrying modifiers other than Subdivision.
- Subdivision Surface was kept on the copies but no test case had it.
- The wrapper clamps weights above 1; today's operator does not.
- Why some rounding sensitivity remains on the head and heavy biped after centring.
- Time and memory of the 540k case were not broken down.
- The bench was run from a copy of its scripts taken during this session; it may have changed since.

## Files

- `methods/native_repaired.py`: the method.
- `tests/`: `shapes.py`, `causes.py`, `sweep.py`, `probe.py`, `shadow.py`, `selfhit.py`, `centred.py`,
  `measure.py` (with `run_real.sh`), `pieces.py`, `extra.py`, `wing.py`, `bench_compare.py`, `tables.py`,
  `inspect_subjects.py` and helpers; `run.sh` starts a script headless.
- `results/*.json`, `results/bench/` (today and repaired), `results/bench_always_native_repaired/`.
