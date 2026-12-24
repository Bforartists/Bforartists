# Volume weights: the artist's controls (#7356, step 5)

> **Read with [the review](review/REVIEW.md).** Where the two differ, the review's number counts. File and folder names below are those of the research workspace: result files, most pictures and superseded copies are not included ([folder guide](../README.md)).

**What and why.** Automatic weights often need painting because the artist cannot tell them what they want. This prototype adds four controls on top of the volume method: a **joint ring** (how wide the blend at a joint is), a **cut** (weights must not cross here), a **protect** (keep what I painted) and a **clothes copy**. All of them work on numbers in small tests. The ring is stored in the bone's own envelope radius, the result is ordinary vertex groups, and nothing new is saved in the file. **It is not ready to replace today's automatic weights:** on the second bench the volume method still loses on several measures, with or without the ring. Nothing was seen in a window, and no gizmo was built.

## 🎨 For artists

### ⭕ Joint ring
**Why.** A knee wants a different blend from a finger, and painting it takes a long time.

**What.** A circle round the joint. Small circle: tight joint. Large circle: soft, wide joint.

**How.** At first the ring is as large as the limb, which bends about as today's weights do. Drag it and only the bones around that joint are solved again.

| Ring size | What you get |
|---|---|
| 0.25 to 0.5 | Tight. Good for hard joints. On a coarse body mesh the worst edge stretches up to 2 times more than at size 1. |
| 1 | About today's blend. |
| 2 | Soft. Less volume change at the body's elbow and knee and the light biped's knee, a little more at its elbow. On the hand it blends into the neighbour finger. |
| 4 | Usually the same as 2: a bone is never left without a core of its own, so the ring stops growing. |

![elbow of a light biped, five ring sizes and today](../pics/ring_elbow.png)

**Speed of a drag** (shared, busy machine, so these are upper values):

| Character | Points | Drag one ring | Solve everything again |
|---|---|---|---|
| Hand | 831 | 0.02 to 0.08 s | 0.1 to 0.3 s |
| Light biped | 666 | 0.07 to 0.7 s | 13 to 18 s |
| Detailed body | 10582 | 0.16 to 2.5 s | 58 to 74 s |

A hand feels live. A full body is slow but usable for a knee or a finger on the light biped; on the detailed body it is not live yet.

### ✂️ Cut
Put the points in a vertex group called `weights_cut`. Mark whole faces where two parts touch. Mark a line of edges where they are grown together.

| Case | Without cut | With cut | Today |
|---|---|---|---|
| Webbed fingers, leak (mean) | 0.93 % | 0.00 % | 0.56 % |
| Arm grown into the trunk, arm weight on trunk | 7.0 % | 4.9 % (line marked only part of the way) | not measured |
| Closed hand, weight on the neighbour finger | 10.0 % | 3.9 % | 1.2 % |
| Closed hand, older "centre" fill rule | 1.7 % | 0.9 % | 1.2 % |

The cut helps a lot but does not repair the closed hand alone. The fill rule matters more there.

### 🔒 Protect
Paint the area you like, then put it in `weights_protect` and run again. Those points do not change at all (largest change: 0). The new weights around them flow into your paint instead of stopping at a step.

| Largest step at the border | Held on the surface | Held half way down | Held right through | Patched in afterwards |
|---|---|---|---|---|
| Painted tube | 0.42 | 0.25 | 0.17 | 0.79 |
| Shoulder | 0.41 | 0.34 | not run | 0.53 |

A step remains when the paint is very different from what the method would do by itself.

### 👕 Clothes
| Case (points of cloth that go under the skin, ten poses) | Today | One body | Copy from skin |
|---|---|---|---|
| Body with a shell 12 mm above the torso | 111 | 37 | 28 |
| Body with hair, shirt, shoes, trousers | 30 | 17 | 12 |

The decided default is one body. These two cases favour the copy for clothes that are separate objects: less cloth goes under the skin, and the skin is not changed by the clothes. With one body the skin changes by up to 0.33 (634 points by more than 0.1 on the dressed body). **Please look at this decision again.** One body stays right for pieces that have no skin under them.

## 🔧 Technical details

### Base
The review's patched volume method (bone cores, read-back slightly below the skin). The five copied core files and the method file they come from are unchanged; the new method file is `ring_heat.py`. Core radius 0.6 of the limb radius and tie strength 100 were chosen by sweep.

| Core, tie 100 (hand) | 0.4 | 0.5 | 0.6 | 0.75 |
|---|---|---|---|---|
| wrong part (%) | 6.05 | 5.60 | 5.17 | 4.67 |
| points changed > 0.1 when turned 7 degrees (%) | 2.8 | 3.1 | 3.6 | 4.2 |

Today's wrong part on that hand is 3.88 %. On the light biped core 0.6 changed no point on a 7 degree turn or a half cube shift.

### The formulation
One heat balance per bone, targets summing to 1, so weights stay between 0 and 1 and sum to 1.

- Ring radius `R`, limb radius `b`, wanted 10 to 90 % blend width `T = 1.62 R` (1.62 is today's width on tubes).
- **Natural** field `w0`: core ties only. Its width is about `1.57 b`.
- **Narrower** (`T` below natural): in the joint zone each cube gets a sink `K = (h / l)²` towards a target: `w0`, with the two bones' combined share given to the bone on that side of the bisector plane. `l` comes from a measured table.
- **Wider**: the two bones' cores are untied within a distance `d` of the joint, `d` from a second measured table. A bone keeps at least a fifth of its core.
- The zone is cubes within 4 limb radii of the joint, nearest joint first, where the pair already owns more than half.
- No distance is measured through the cubes. Heat solve and straight distances only.

Width on a tube matched the target within 2 % from 0.25 to 4.5 ring sizes (short tube bones clamp at the largest size). Joint position error at most 0.09 cube. Moving the grid half a cube changed at most 0.13 (size 0.25), 0.04 (1) and 0.02 (2). A bone 0.4 limb radii long keeps 0.94 / 0.65 / 0.65 of its own weight at its end for sizes 0.25 / 1 / 2.

### Candidates compared (on the first, wire-thin bone sources; kept as record in `methods_wire`)
| Candidate | Width it can reach (in limb radii) | Problem |
|---|---|---|
| Thickness of the bone source | 0.8 to 4.9 | joint middle drifts to 0.39 |
| Conductance of links | 1.65 to 5.9 | cannot go narrow enough |
| Sharpening each joint after the solve | 0.65 to 12.9 | not a heat balance, loses volume |
| Sink (narrower) | 0.06 to 4.3 | cannot widen |
| Freed source (wider) | 4.55 to 7.2 | cannot narrow |
| **Sink + freed source (chosen)** | all of the range | wire widths drift with cube size |

The thick core replaced the wire: natural width fell from 4.55 to 1.57 limb radii. It still varies with cube size (1.43 to 1.78 from 64 to 256 cubes).

### Data conventions
| Control | Data | Rule |
|---|---|---|
| Ring | child bone `head_radius` (joint with its parent); parent `tail_radius` written too when connected | on disagreement the child's head counts and is reported. `envelope_distance` unused. The Armature modifier's envelope option is never touched |
| Cut | vertex group `weights_cut` | a face with all corners marked is a wall; other marked edges become a sheet pushed inward through the body. Needs outward normals |
| Protect | vertex group `weights_protect` (> 0.5) | existing deform weights kept and held in the solve, down to half the thickness by default. Locked groups are not supported yet |
| Clothes | option `clothes=[objects]` | skin solved alone; cloth takes the weights under it along the inward normal, then one smoothing pass |

### ❓ Open design point: the ring is overwritten
With the default option the method measures the limb and **writes the radius on every full run**, so a ring the artist dragged is lost on the next run. The option "keep" reads it, but a rig never measured then gives Blender's default radius. Nothing new may be stored, so the two cannot be told apart for sure. Suggested: a separate "Measure rings" action, and treat untouched default radii as not measured. This needs your decision.

### Gizmo (described, not built)
A circle in the bisector plane at the joint, radius = ring. Drag to resize. While dragging, show the blend as two circles half a width up and down the bones, live weights, and the solve time. Each mouse move solves only the nearby bones; on release, solve everything.

### Edits to core modules
- No edit inside the copied core files.
- At import, the ring module sets the solver's coarsest level size to 300 (a drag took 2 s before).
- A warm start needs a 5 times tighter tolerance under a sink; this is set in the ring module only.

### Drag accuracy
Local drag against solving everything again: field differs by at most 0.004; at most 1 point differs by more than 5 % (four-bone limit). Coarse preview (cubes twice as large): 0.3 s hand, 1.7 s light biped, 7.6 s detailed body, with 150, 3 and 453 points off by more than 0.1.

### Second bench (20 comparable cases out of 52)
"Worse / equal / better" than today, default options.

| Measure | With ring | Ring off (12 small cases) |
|---|---|---|
| points without weight | 0 / 19 / 1 | 0 / 12 / 0 |
| dead joints | 1 / 18 / 1 | 1 / 10 / 1 |
| unrelated part weight | 13 / 5 / 2 | 6 / 4 / 2 |
| neighbour finger or toe | 11 / 0 / 1 | 4 / 0 / 1 |
| points to repaint | 12 / 1 / 6 | 4 / 2 / 5 |
| all or nothing borders | 0 / 16 / 4 | 0 / 8 / 4 |
| worst stretched edge | 13 / 2 / 5 | 7 / 0 / 5 |
| volume change | 15 / 3 / 2 | 7 / 3 / 2 |
| roughness | 4 / 4 / 12 | 5 / 1 / 6 |

- **Verdict by the bench rule: not better than today.**
- On 12 small cases and 3 bodies the ring at default size barely changes the result against ring off. The gap comes from the core.
- Worst cases: closed hand (unrelated 0.056 against 0.007), heavy biped (0.020 against 0.005), stylized female body (0.0085 against 0.0031).
- Better: moved 100 m, hand moved 8 m, floating pieces, smoother borders.
- **Time:** detailed body 157 s with ring, 50 s without, 1.7 s today. Heavy biped 98 s, 27 s, 0.27 s. This alone blocks shipping in this form. The ring pass at default size could be skipped or merged into the first solve.
- The bench notes "envelope radii changed" on every case. That is the ring being written.
- The bench ran before the last fix (short bones under wide rings). At default size that fix changes nothing on the hand, at most 1.8 % of one point's weight on the light biped, and the body's pose numbers are the same to within 0.01.

Full run, not done here:

`python bench2/run_bench.py --method methods/ring_heat.py --cases all --no-pictures --out <folder>`

### Known defects
- Far slower than today: detailed body about 90 times, heavy biped about 360 times, light biped over 1000 times.
- Narrow rings stretch coarse meshes (body elbow 3.07 at size 0.25, 1.51 at size 1).
- Rings above about 2 stop growing on real limbs, and on the hand they leak into the neighbour finger.
- The closed hand leaks without marks.
- Cut needs outward normals, whole marked faces for touching parts, and the artist's marks.
- Twist bones get rings of their own. Bendy bone segments are ignored.
- A second run overwrites dragged rings (see above).

### Not checked
- Nothing in a window. No gizmo, no undo, no operator, no menu entry.
- 31 of the 52 bench cases, including dense, tiny, huge and turned ones.
- The first bench was only run on the older wire base; its results are not used.
- The heavy biped in the character drag test. Memory on dense meshes. Plain Blender, macOS, Linux.
- Side by side bench pictures (the run used no pictures).
