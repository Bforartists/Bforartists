# Part 3: three more rig files

Run on 6 December 2026 with the same pipeline as part 2 (`RIGS_RESULTS.md`): inventory, guess a 22 joint
skeleton, solve the drags D1, D3 and D5, write the pose back on the rig's own controls, measure.
Each file was run by one agent and then rerun and probed by an independent reviewer. The figures
below are the reviewed ones. Where the reviewer changed a conclusion, it says so.

Scripts are in `p2\bodymech`, `p2\mixamo` and `p2\woodendoll`, the reviews in `p2\review3`, the raw
numbers in `p2\results`. Timings were taken while other runs were loading the machine, so read
them as plus or minus 30%.

## Results

Rig update is one evaluation of the rig in ms, armature only / with its meshes. Guess is the number
of the 22 joints where the deform bone and the control were both right with no help. Write-back is
the worst joint, in mm, for D1 / D3 / D5 after the corrections named.

| Rig | Bones | Rig update | Guess | Write-back | Updates per step, step time |
|---|---|---|---|---|---|
| Mixamo X Bot (plain skeleton, FBX) | 67 | 0.1 / 0.3 | 18 | 0.00 / 0.00 / 0.00 | 1, 3.7 ms |
| Body Mechanics, metarig (plain skeleton) | 65 | 0.3 / no mesh | 22 | 0.00 / 0.01 / 0.00 | 1, 3.8 ms |
| Body Mechanics, Jack (Rigify, Blender 2.81) | 346 | 1.4 to 1.8 / 1.6 to 1.9 | 5 | 0.01 / 0.01 / 0.01 | 3, about 12 ms |
| Body Mechanics, Jill (same rig, other proportions) | 346 | 1.3 to 1.8 / 1.6 to 2.0 | 5 | 0.00 / 0.00 / 0.00 | 3, about 12 to 15 ms |
| Wooden doll (hand-built, deform bones are the controls) | 92 | 0.2 / 1.0 to 1.9 | 4 | joints 0.02 / 0.18 / 0.05, mesh 6.1 / 11.2 / 2.9 at the feet | 1, 4.7 ms |

## Mixamo X Bot

- 67 bones, all deform, no constraints, no drivers, two meshes (24746 vertices). The mesh is 1.81 m tall.
- The file is FBX version 6100. The Python importer refuses it, the native importer reads it. The
  armature arrives with object scale 0.01 and a 90 degree rotation, and every bone tail points
  straight up, so bone tails say nothing about the anatomy.
- Guess: 18 of 22. Mixamo names the thigh `UpLeg` and the shin `Leg`. The guesser reads `Leg` as the
  thigh and finds no shin. Four name corrections fix it. Switching the rules added in part 2 on or
  off changes nothing here.
- Write-back is exact, one update per step.
- **Corrected by the reviewer:** the solver followed the hips drags badly (D3 49 mm mean, D5 20 mm
  mean, against 7.5 and 5.0 on the plain skeleton of part 2). The first report blamed the straight
  T-pose limbs. The real causes:
  - D3: the solver's ankle limit, 46 degrees from the rest pose. The shins are vertical at rest, so
    a crouch hits the limit in 199 of 300 steps. With the ankle at about 69 degrees the error is
    7.7 mm mean / 13.7 max, the same as in part 2. Checked in Bforartists.
  - D5: in a T-pose the arms are at full reach, so pinned hands leave the shoulders no room. With
    20 degrees of elbow bend in the rest skeleton the error is 6.2 mm mean. Checked offline only.
- **This also corrects part 2:** on the `sky` rig the same ankle limit is hit in most steps of D3.
  Widening it takes the solver's own miss from 30 mm to 12 mm mean (offline, on the stored skeleton).

## Body Mechanics (two Rigify characters and their metarigs)

- The file holds four armatures: two generated Rigify rigs from Blender 2.81 (Jack and Jill, 346
  bones, 71 deform, 385 constraints, 114 drivers each) and their two metarigs. It opens normally.
- 50 of the 114 drivers are scripted, all simple expressions that work with script execution off.
  The rig's panel script (`rig_ui.py`) was not run.
- **Guess: 5 of 22.** The deform bone is right for all 22 joints, but the walk to the first bone with
  a custom shape stops at Rigify's tweak controls, not at the FK controls. Tweak controls do not
  pose the limb and have two of three rotation axes locked. With that one rule off the score is 20.
  The four IK/FK switches were found, with the right polarity.
- With the guessed controls the error is 296 / 367 / 181 mm. With the FK controls named by hand it
  is 109 / 8 / 28 mm. The rest is the trunk.
- **The trunk.** This generation of Rigify has no FK spine. The controls are `torso`, `hips`,
  `chest`, `neck`, `head` and the spine tweaks. `hips` and `chest` each turn two spine bones at fixed
  weights (1.0 and 0.5), both pivot 234 mm above the hips joint, and one spine joint is fixed to the
  torso. Rotations alone cannot match a solver with four free spine joints.
- **Corrected by the reviewer:** the first run reached 7.1 / 8.0 / 1.95 mm with small location
  offsets on four controls. The reviewer's write is exact (0.01 mm on Jack, 0.00 on Jill) at the same
  cost: the neck on its own `neck` control, body translation on `torso`, small offsets on
  `tweak_spine.002` (7 mm at most) and `chest` (14 mm), and the limbs written again after the offsets.
  No deform bone changes length.
- The 8 mm left on hands and toes in the first run came from the write order, not from the rig.
- A one update version, with the offsets applied one step late, gives 4.9 / 17.9 / 5.1 mm at 5.5 to
  7 ms per step.
- The cleaner fix is a solver that knows the spine coupling, so it never asks for a pose the rig
  cannot take. Not tested.
- The metarig behaves like any plain skeleton: 22 of 22, exact, one update.

## Wooden doll

- One armature, 92 bones (69 with the deform flag, 52 used by the mesh), 39 constraints, 6 drivers,
  one skinned mesh of 20032 vertices with a Geometry Nodes modifier, which is most of the mesh cost.
- The doll is 1.28 m tall and its figures are real millimetres at that size.
- The file does not open in the test build ("Corrupt .blend file, unexpected data size"), the same
  build problem as five files in part 2. It was read through `bpy.data.libraries.load`.
- **Guess: 4 of 22.** The deform bones are the controls and have no custom shape, so the walk to a
  shaped bone ends at the root for 12 joints. Names are shifted (`lap` is the thigh, `leg` the
  shin) and `palm` is the hand. With the rules added in part 2 switched off the score is 11: those
  rules make this rig worse.
- With the guessed controls the error is about 100 mm. With the joints described by hand the joint
  positions land within 0.2 mm, one update per step.
- **Corrected by the reviewer:** joint positions hide the feet. The foot and toe bones are held by
  the rig's own IK at full influence, so they do not take the solver's rotation. Measured on the
  mesh, the feet are 5 to 19 degrees off, up to 11 mm. Every other vertex is within 0.001 mm. The
  feet only turn through the foot roll controls, which were not tried.
- **Corrected by the reviewer:** the dragged joint missing its target (10 mm in D3, 26 mm in D5) is
  the solver's soft drag weight, not an unreachable target. With a stronger weight D3 lands within
  0.6 mm. In D5 the drag and the pinned hands do conflict: one of them has to give.
- The IK/FK switch is a bone's position (local X, 0 to 1), not a custom property. One bone switches
  both legs, another switches the left arm only. The right arm has no switch. Two IK pole targets
  name bones that do not exist.

## What this adds to the findings

1. **Measure on the mesh.** Joint positions can read 0.02 mm while the feet are 19 degrees off.
2. **The guesser does not travel.** 18, 5 and 4 of 22 on rigs it was not written against, and 22 only
   on a plain skeleton with Rigify names. The rules added in part 2 help one rig and hurt the next.
   Naming conventions alone break a plain skeleton (Mixamo). This supports measuring the rig over
   guessing from names.
3. **Some of the solver error in parts 2 and 3 is the test's own settings:** the ankle limit, the
   soft drag weight, and pins set at full reach in a T-pose. These are solver choices to settle
   before the errors are compared between rigs.
4. **Write order matters on generated rigs.** Parents driven by constraints need the children
   written again after the parents are evaluated.
5. **New things the rig description has to hold:**
   - the control is the deform bone itself;
   - a control that turns several bones at fixed weights, and its pivot;
   - a joint with no FK control, with the control that does move it;
   - a switch that is a bone transform, and a limb with no switch;
   - which armature in the file is the animation rig;
   - a hinge direction for limbs that are straight at rest;
   - the object's own scale and rotation, which come from the importer.

## Not checked

- IK mode on all three files.
- The foot roll controls on the wooden doll.
- A solver that knows the spine coupling.
- The elbow slack fix inside Bforartists, and `sky` rerun with the wider ankle limit.
- Whether a 69 degree ankle limit is right for posing. That is a design choice.
- Whether animators accept small offsets on `chest` and a spine tweak as keys.
- A real drag in the viewport, and timings on an idle machine.
