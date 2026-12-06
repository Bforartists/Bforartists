# Full body solver, part 4: settling the solver settings (#7175)

Reviewed findings, 6 December 2026. Parts 2 and 3 found that some of the measured error came from
the test's own solver settings: the ankle limit, the soft drag weight, pins at full reach, and the
write order. This part settles them. A first pass proposed defaults; a review reran its numbers,
which reproduce almost to the digit, and overturned several of its conclusions. Where the two
disagree, this file follows the review. There is no first-pass report file; its tables are in
`results/`.

The drags are the same as before: D1 hips sideways, D2 over-reach, D3 deep crouch, D4 no motion,
D5 chest forward with pinned hands. D3s is new: a 22 cm crouch.

## Recommended defaults

| Setting | Default | Why |
|---|---|---|
| Units | All lengths relative to the character's size (for example leg length) | The weights depend on size. Without this the same weights give 0.3 mm on a 1.75 m rig and 272 mm on the same rig at 0.01 scale. |
| Weights | Pins 3000, drag 30, at the normalised size | Ten times the spike's. The drag lands within 0.5 mm instead of 8.4 mm on the deep crouch, feet slip ten times less, same iterations. |
| Joint limits | Solved with an active set, never a bare clamp | A bare clamp stalls the solver on the limit. Most of the "limit" misses were this stall. |
| Ankle | A soft comfort limit: penalty from 35 to 40 degrees of dorsiflexion, steep by 50, plantar flexion 50, with a message past it | A hard 45 degree limit together with a held foot fails even the shallow crouch on three rigs. |
| Other joints | No anatomical rule yet | The rule measured the rest pose wrongly on 7 of 10 rigs and froze the solve. |
| A planted foot | Position and orientation, with a pivot option (ball or heel) for heel lift | A point pin lets the foot turn 4 to 20 degrees under the character. |
| A pinned hand | A point | An orientation pin on hands makes reachable drags miss. |
| Out of reach | Report from the solver's own remaining error, and name the straight limb as the cause | The geometric detector alone was wrong in 57 % of its alarms. |
| Writing to the rig | Dependency order. One update per step during a drag, converge on release (4 to 6 updates), then read back and report what is left | Exact on the generated rigs. Four updates on every step would miss the speed target. |

## What each setting showed

### Size

The pin and drag weights act on squared lengths; the posture term and the damping are in radians.
So only the ratio to the character's size matters.

| Rig, drag | 0.01 scale | 0.1 | 1 | 10 |
|---|---|---|---|---|
| Rigify, D3 | 272 | 152 | 0.31 | 0.00 |
| Mixamo, D5 | 86 | 47 | 16 | 88 |
| MrBHead, D5 | 68 | 48 | 3.7 | 59 |

Mean drag miss in mm, normalised to 1.75 m. The test harness only rescaled rigs outside 1.0 to
2.6 m, so even the lab compared rigs at different effective weights.

### Weights

| Pins / drag | D3 drag miss, mean (worst rig) | D5 drag miss | D3 foot slip | Largest joint step |
|---|---|---|---|---|
| 300 / 3 (spike) | 8.40 (12.1) mm | 9.97 mm | 0.26 mm | 4.5° |
| 3000 / 30 | 0.49 (0.9) mm | 5.30 mm | 0.03 mm | 6.6° |

- Stable under fast drags (the same path in 10 steps ends within 0.07 mm of the slow drag) and
  over a long drag (6,000 steps there and back, no drift).
- 30000 / 300 is unstable. Drag stronger than pins lets the feet slip 9 mm.
- A strict priority scheme (drag first, pins in what is left) reaches 0.02 mm on two rigs but
  stalls on others. Both versions tried were incomplete, so this is open, not rejected.

### Ankle and limits

- The deep crouch D3 needs 46 to 61 degrees of ankle bend on every rig, found by an independent
  search. The reason is the test, not the body: it drags the hips straight down with the heels
  planted, where a person moves the hips back. With the hips free to move back, three rigs need no
  ankle bend at all.
- The shallow crouch D3s needs 35 to 41 degrees (47 on MrBHead). It becomes the standard crouch;
  D3 stays as a stress test that should produce the ankle message.
- With a bare clamp the ankle sits on its limit and absorbs every step. With an active set:

| Case | Bare clamp | Active set |
|---|---|---|
| D3s, point pins: Mixamo / MrBHead / sky | 5.1 / 38.9 / 2.5 mm | 1.1 / 2.7 / 1.5 mm |
| D3s, held feet: Mixamo / sky / MrBHead | 56.7 / 35.2 / 65.7 mm | 4.2 / 7.6 / 8.0 mm |
| D3, point pins: Rigify / sky / Mixamo / MrBHead | 28 / 72 / 116 / 129 mm | 9 / 11 / 9 / 23 mm |

- Under point pins the solver avoids the ankle limit by rolling the feet 30 to 130 degrees onto
  their edges. The solver has no foot roll limit.
- The joint ranges used are from memory and were not checked against a reference. They are
  starting values for a person to confirm.
- Measuring the rest offset from the shin tilt works on these rigs (2 to 9 degrees). It would fail
  for heels, turned-out feet and digitigrade legs, none of which are in the set.

### Holding the foot

Measured on the rig's own deform bones and foot vertices, D1 / D3s / D5:

| Rig | Foot rotation, point pin | With orientation | Foot vertices move, point pin | With orientation |
|---|---|---|---|---|
| Rigify human | 7.6 / 14.6 / 5.7° | under 0.07° | 5.6 / 10.8 / 4.2 mm | 0.00 mm |
| Body Mechanics Jack | 7.6 / 19.5 / 8.2° | 0.0° | 10.6 / 27.2 / 11.4 mm | 0.2 / 1.4 / 0.9 mm |
| Mixamo | 7.3 / 16.2 / 9.3° | 0.04° | 11.2 / 24.8 / 14.3 mm | under 0.01 mm |
| sky | 4.4 / 16.8 / 7.6° | 0.0° | 6.1 / 23.1 / 10.5 mm | under 0.04 mm |

The joint itself slipped under 0.1 mm in every case. So a pin has to hold the part, not a point.
Earlier parts measured pins at the joint and missed this.

It does not hold on every rig: MrBHead keeps 15 to 18 mm from its spine coupling, cartoon and Rain
keep 2 to 20 mm, and on the wooden doll it gets worse because of a writer fault (below).

### Pins at full reach

- D5 misses on four rigs with straight arms at rest: wooden doll 22.8, Mixamo 16.2, sky 8.0,
  MrBHead 3.7 mm. A fully converged solve reaches the same numbers, so the pose asked for cannot
  be reached.
- The clavicle is in the solve and helps: locking it makes the miss worse (sky 8.0 to 22.3 mm).
  Widening its range changes nothing because it never reaches its limit.
- Relaxing the pin near full reach trades the miss for slipping hands and feet. Off by default.
- The detector "limb 99.5 % extended and nearly straight" caught every real miss, but 57 % of its
  alarms were false. The solver's own remaining error has no false alarms.

### Writing to the rig

| Rig | Spike's write, D1 / D3 / D5 | Dependency order, repeated until stable |
|---|---|---|
| Rigify human | 1.5 / 7.2 / 4.7 mm | 0.00 mm, 4 updates |
| Body Mechanics Jack, Jill | 0.006 mm, 3 updates | 0.006 / 0.001 mm, 4 updates |

- Cost on the Rigify human: 19.5 to 25 ms per step, against 11 to 12 ms before and a target of
  16.7 ms. Hence one update per step while dragging and convergence on release.
- The stop test only checks that the parent frames it assumed match. It never checks the result:
  on MrBHead it stops with 15 to 96 mm of joint error and says nothing. A read-back of the deform
  bones after the last update is needed.

## Causes found for the errors left open

- **Spine on the Rigify human (34 mm on the mesh, joints exact).** The deform spine bones follow
  the tweak bones, and one tweak bone hangs on a pivot bone outside the FK chain. The twist of the
  middle spine segments is therefore decided by the rig, not by the controls the solver writes.
  No pin or drag fixes how twist is spread along a spine, so the rig is free to choose. The test
  should report orientation error per joint and count twist that nothing constrains separately.
- **MrBHead gets worse with the stronger drag.** Its upper spine copies the lower spine's local
  rotation, and that local rotation includes the compensation for the pelvis turn. The more the
  pelvis moves, the larger the error. It is a coupling the solver has to know.
- **The wooden doll differs between two builds.** The Lite build has no IK solver. The doll's feet
  are held by the rig's own IK; without it they are 38 degrees off, because the foot bones do not
  inherit rotation and the writer assumed they do. So the IK was hiding a writer fault. Numbers
  for the doll from the Lite build are not valid and are left out of the tables here.
- **The doll's knees bend backwards in the solver.** Its legs are perfectly straight at rest, so
  the bend direction is undefined, and it came out wrong. Mixamo and the doll have straight elbows
  too.

## What the rig description (#7167) has to carry

- The character's size, for the normalising.
- The bend direction of knees and elbows that are straight at rest.
- Ankle: the sole's angle at rest, the foot's own bend axis, the range, or "off" for stylised and
  creature legs.
- Couplings between controls: source, space and amount.
- Hierarchy that changes local frames, such as a spine that is a sibling of the hips.
- Which controls carry spine twist.
- Deform bones held by the rig's own IK, with the IK/FK switch.

Inherit rotation and inherit scale are read from the armature and need no entry.

## After the changes, the reviewer's reruns

First-pass settings, D1 / D3s / D5, main build.

| Rig | Worst joint, mm | Worst mesh vertex, mm | Cause of what is left |
|---|---|---|---|
| Rigify human | 0.00 | 33.9 / 2.2 / 6.5 | spine twist |
| Body Mechanics Jack | 0.006 | 15.4 / 0.3 / 3.1 | spine twist and bendy bones |
| Mixamo | 0.00 | 0.00 | D5 drag misses 16 mm, out of reach |
| sky | under 0.04 | under 0.05 | |
| MrBHead | 14.4 / 60.6 / 95.8 | 74 / 157 / 186 | spine coupling |
| Wooden doll | 0.00 / 0.02 / 0.01 | 5.6 / 9.0 / 3.1 | feet; knees solved backwards |
| Rain v2 | 0.15 / 3.5 / 2.6 | 49 / 37 / 72 | head and spine orientation 6 to 15° |

## Not checked

- Tiptoe and heel lift drags, and the pivot option.
- The joint ranges against a reference.
- Rigs with heels, turned-out feet or digitigrade legs.
- A complete priority solver.
- A rig with a real dependency cycle.
- A fix for the spine twist.
- Timings on an idle machine; a real drag in the viewport.

## Files

- `code/`: the changed solver and harness. `scripts/`, `results/`: first pass, with its tables in
  `results/tables_*.md`.
- `review/`: the review's solver variants (active set, priority), probes and results.
