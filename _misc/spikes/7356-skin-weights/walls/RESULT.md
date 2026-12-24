# Volume Weights: spheres and walls (#7356, step 4)

> **Read with [the review](review/REVIEW.md).** Where the two differ, the review's number counts. File and folder names below are those of the research workspace: result files, most pictures and superseded copies are not included ([folder guide](../README.md)).

🧱 **What and why.** Cubes fuse parts that only touch or come close, so heat crosses from finger to finger or arm to body. This step tried ways to build walls there, on top of the reviewed core (bone cores of real thickness). One idea works: **the mesh surface itself is the wall**. A link between two cubes is cut when two skins pass between them with air in between. The second idea, walls from spheres and the skeleton, works on test shapes but harms real joints, so it stays off. All of it is a Python and numpy prototype, run headless in Bforartists 5.3.0 (Blender 5.4.0 Alpha core).

**Verdict.** Touching parts with their own skin can now be kept apart reliably, at almost no cost. Parts modelled as one skin (fused, webbed, pushed into each other) cannot. By the bench's own decision rule the method is still **not** better than today's automatic weights everywhere: joints and borders are worse on many cases.

## 🎨 For artists

### What now stays apart
- ✋ **Fingers close together or touching.** Less neighbour finger weight than today's method on all 32 bench cases that have fingers or toes.
- 🦵 **Legs pressed together.** No weight from the other leg on the contact case, as today (the first prototype: 14.6 %).
- 💪 **Arm pressed on the body.** Much better than the first prototype, still not as clean as today.
- 👕 **Clothes on the skin** still move with the skin.
- 🧭 **Turning or shifting the character** no longer decides whether a gap is found. On test shapes the worst of 11 positions stays at or near zero.

![arm pressed on the body, left to right: today, first prototype, core, core with walls](../pics/arm_on_body.png)

### What still does not separate
- 🕸️ **Fused or webbed geometry.** One skin around two fingers has no air between them, so there is nothing to build a wall from.
- ➰ **Parts pushed into each other.** No air, no wall.
- 🔃 **Faces turned inside out.** A wall may be built, but the weights are then read from the wrong side.
- 🦶 **Toes** on one body got a weaker end joint with walls (not dead).

For these the drawn cut of the design stays necessary.

## 🔧 Technical details

### The ideas compared

| Idea | Separates touching skins | Fused or pushed together | Real joints | Cost | Verdict |
|---|---|---|---|---|---|
| "Centre" solid rule alone | by grid luck | no | fine | none | not enough |
| Surface walls on the "touch" rule | partly (up to 19 % left on turned shapes) | no | fine | very low | no: gap cubes bridge |
| **Surface walls on the "centre" rule** | **yes** | no | no dead joints; toes weaker on one body | 0.02 to 0.9 s | ✅ **recommended** |
| Spheres + skeleton, hops 2 | mostly; also overlapping test shapes | yes on shapes | **harms** female bodies, wing, arm on torso | 2 to 3 s | ❌ |
| Spheres + skeleton, hops 4, within 1.5 radii | weak on overlaps | hardly | same as surface walls alone | 2 to 3 s | ❌ does nothing on real rigs |
| Finer grid only for hands | not built | - | - | - | not needed for separation: 2.5 cubes across a finger was enough with walls |

### How the surface wall works (`methods/vh_walls.py`)
1. Along every grid line through cube centres, collect the triangle crossings and count the winding.
2. A stretch with winding 0 between two crossings is air between two pieces of material.
3. A link is cut when such a stretch lies between its two cube centres. A cube whose own centre is in such air loses all links (without this, gap cubes bridge the two sides).
4. Leaving is read 0.02 cube early and entering 0.02 cube late, so exact touching still counts as air.
5. A line that does not end at winding 0 (it went through a hole) cuts nothing.

Overlapping shells never reach winding 0, so they stay one body. No distance through the cubes is used anywhere.

### Test shapes, worst of 9 grid offsets and 2 turns (7 and 30 degrees)
Weight leaking into the other part, mean %. Offsets: none, a quarter and half a cube on each axis, and on all three. 6 cubes across a tube (2.5 across gives the same picture).

| Case | core | **core + surface** | core + skeleton | core + both |
|---|---|---|---|---|
| Two tubes, gap 0 / 0.5 / 1 cube | 12.5 / 9.6 / 0 | **0 / 0 / 0** | 2.4 / 0 / 0 | 0 / 0 / 0 |
| Two tubes, overlapping 0.5 cube | 3.6 | **3.5** | 0 | 0 |
| Comb of 5 fingers on a palm, gap 0 / 0.5 / 1 | 18.3 / 6.8 / 0 | **0 / 0 / 0** | 4.4 / 0 / 0 | 0 / 0 / 0 |
| Arm along a block, forearm from torso, gap 0 / 0.5 / 1 | 8.9 / 7.5 / 0 | **0 / 0 / 0** | 0 / 0 / 0 | 0 / 0 / 0 |
| Same, torso side from arm, gap 0 | 39 | **0** (1.8 at 2.5 across) | 50 | 2.8 |
| Two tubes with a thin web over half | 0 | **0** | 0 | 0 |
| Two sleeved tubes, gap 0.5 | 7.0 | **0.6** | 0 | 0 |
| One tube fully inside out | 10.2 | **7.1** | 7.1 | 7.1 |
| Half the faces of one tube flipped | 10.6 | **10.6** | 2.4 | 2.4 |

- **Flow through real joints.** Weight of a finger on its own bones at the finger root, comb: 0.63 to 0.86 (core), 0.69 to 0.87 (surface). No dead or torn joint.
- **Inside out tube:** the leak is from reading the weights a little below the skin along the normals, which then points outward. Without that step it is 0. Fix for later: orient each piece by its signed volume before reading (not built).
- **Exact contact on a cube centre.** With the thin wire sources one cube size gave 30 % on the torso side (5.6 and 6.4 cubes across: 0). With the core the same check gave 0.

### Thresholds and sensitivity
Measured with the thin wire sources, before the move to the reviewed core; turned 7 degrees.

| Threshold | Values tried | Effect | Chosen |
|---|---|---|---|
| Surface: early/late reading, cubes | 0 / 0.005 / 0.02 / 0.1 / 0.25 | gaps 0 to 0.5: 0.1 to 0.8 % up to 0.1; 0.25 up to 3.7 % | 0.02 (flat from 0 to 0.1) |
| Skeleton: hops | 1 / 2 / 3 / 4 | 4 leaks on the comb (7 to 9 %); without palm bones 2 already leaks 8 to 9 % | off |
| Skeleton: only within n radii | 1 / 1.5 / no limit | 1: 10 to 17 %, 1.5: 3 %, none: 0.2 % | off |
| Skeleton: remaining conductance | 0 / 0.01 / 0.1 / 0.5 | 0.1 already leaks 7 to 9 % | off |

**Resolution, real cases.** Coarser (2 cubes across the thin parts) gives nearly the same separation numbers. Finer changes only the hands: the bodies already sit at the limit of 320 cubes. Points to repaint on the realistic hand move from 3.0 % to 1.3 % (coarse) and 1.9 % (fine), so joints there do depend on the cube size.

### Spheres: how well does the radius match the part
Sphere radius (straight distance from the bone to the nearest skin) against the median of rays across the bone.

| Part | Ratio, over the test subjects |
|---|---|
| Upper arm, forearm, thigh, shin | 0.93 to 0.95 (heavy body), 0.48 to 0.76 (realistic body), 0.86 to 0.93 (dog, bird legs) |
| Fingers, thumb | 0.73 to 0.93 |
| Torso | 0.48 to 0.83 |
| Toes, forearm of the hand | 0.50 to 0.82 |
| Wing | 0.03: the radius is meaningless in a flat part |
| Tail | not measured (no sample found by the report) |

It matches the *nearest* ray (about 1.0), so a bone off the middle of its part reads too thin.

### Bench, 52 cases (second bench, its own measures)
*today / core / core + surface walls*. No case was lost by the volume method (today: 4). No point without weight.

| Measure (trust mark of the bench) | core: worse / equal / better than today | core + walls |
|---|---|---|
| Dead joints ✅ | 0 / 41 / 7 | 0 / 41 / 7 |
| Unrelated part ✅ | 4 / 27 / 17 | 1 / 22 / 25 |
| Neighbour finger or toe ✅ | 1 / 2 / 29 | 0 / 0 / 32 |
| Other leg ✅ | 6 / 23 / 5 | 6 / 23 / 5 |
| Points to repaint ⚠ | 14 / 12 / 21 | 13 / 12 / 22 |
| All or nothing borders ⚠ | 17 / 25 / 6 | 19 / 23 / 6 |
| Weakest joint ⚠ | 16 / 18 / 10 | 23 / 13 / 8 |
| Worst stretched edge ⚠ (median times) | 37 worse, 2.09 against 1.52 | 37 worse, 2.70 against 1.52 |

Single cases that matter:

| Case | today | first prototype | core | core + walls |
|---|---|---|---|---|
| Arm pressed on body: arm weight taken by torso % | 1.46 | 18.5 | 5.8 | 4.0 |
| Same: 99.9th percentile edge stretch | 1.54 | 16 | 6.1 | 2.5 |
| Closed hand: neighbour finger % | 1.24 | 14.7 | 2.01 | 1.06 |
| Dressed heavy body: neighbour finger % | 0.89 | 11.8 | 0.36 | 0.22 |
| Realistic body: weakest joint (toes) | 0.73 | 0.72 | 0.75 | 0.54 |

(The first prototype column is from the earlier run without bone cores.)

**Turned characters** (share of points whose weights change by more than 0.1): today 0 to 0.2 %; core 1.3 to 2.4 % (hand 4.0 %); with walls 1.6 to 3.5 % (hand 3.9 %). Walls add a little grid dependence.

**Spheres and skeleton walls on real rigs** (measured before the move to the core, hops 2): female bodies got 9 to 13 % all or nothing borders and twice the self intersections, the wing 4 dead joints, the light body with arm on torso a torn seam (99.9th percentile stretch 68). The skeleton does not say where a real joint is: upper arm to spine and thigh to thigh are far apart in bones and still one body.

### Recommendation
- `solid_rule="centre"`, `core=0.5`, `tie=100`, `surface_walls=True`, `wall_eps=0.02`, `skeleton_walls=False`.
- Keep the spheres only as thickness information. Do not build walls from them.
- Keep the drawn cut as the tool for fused and pushed together parts.

### Edits to the core modules (to merge with the joint ring work)
The copied modules are the reviewed (patched) versions. `vh_core.py`, `vh_cubes.py`, `vh_graph.py`, `vh_solve.py`, `vh_transfer.py` are unchanged. New: `vh_walls.py`, `vh_spheres.py`. All edits are in `volume_heat.py`, marked `7356-walls` (`edits_core.diff`):

1. Two imports.
2. `DEFAULTS`: `surface_walls`, `wall_eps`, `skeleton_walls`, `hops`, `reach`, `wall_strength`, `grid_offset` (all off by default; `grid_offset` is for tests).
3. After the grid is made: move it by `grid_offset`.
4. After the cube graph is built, before sources: call `add_walls`.
5. Reply: a `walls` report. New function `add_walls`.

Walls only change link weights, so they act before the bone cores and any ring.

### Cost
| | Time |
|---|---|
| Surface walls | under 0.2 s on most cases, 0.9 s on 540,000 points |
| Spheres and skeleton walls (Python) | 2 to 3 s |
| Whole method, bodies | 40 to 100 s; head with face rig about 200 s; hand 3 s |

Times are from a busy machine with several runs side by side. Surface walls need a few extra grids of one byte per cell.

### Known defects
- No walls in fused, webbed or pushed together geometry.
- Inside out faces break the reading step; half flipped faces are not handled.
- Lines through holes are ignored, so open meshes get fewer walls (holed body: 4,090 lines not trusted).
- Cubes cut off by walls make more points read the nearest cube (layered body: 35 to 134), and that lookup ignores walls.
- Walls weaken the toe joint on one body and raise the worst stretched edge compared with the core alone.
- Arm pressed on the body still takes 4 % against 1.46 % today; whether those surfaces cross each other was not checked.

### Not checked
- A real window, Weight Paint, undo; plain Blender.
- Parts that push into each other on a real character (the bench has none).
- Core thickness and tie values other than 0.5 and 100.
- Threshold sweeps and the sphere report were not repeated with the bone cores; the full bench was not run for skeleton walls with the cores.
- Most of the bench's side by side pictures; only the pictures here were looked at, and not all of those.
- The posed pictures are orthographic drawings by the test scripts, not viewport renders.
- A finer grid for thin parts was not built.

### Run again
`run.sh <test> [arguments]`: `robust.py pair|comb|torso|hard`, `shapes.py`, `thresholds.py`, `spheres_report.py`, `pictures.py`, `crosssection.py`. Bench, from `bench/`: `python run_bench.py --method methods/v_surf.py --cases all --no-pictures`, then `python make_tables.py --methods native_auto,v_core,v_surf --ref native_auto` and `python sanity.py --bad v_surf`. `methods_precore/` and the `w_*` wrappers are the version before the move to the reviewed core.
