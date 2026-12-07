# Measuring a rig to find its controls: findings (#7171)

Spike for "Rig Description - Guess it for rigs we did not build" (#7171). Dates: 6 and 7 December 2026.
This file is the reviewed summary. The first report, the eight per-rig reports and the eight
independent reviews are in this folder and say more.

## The question

The first animation tools have to work on rigs we did not build. Guessing the controls from bone
names carried plain skeletons and little else (#7175). The untested idea was to **measure** the rig:
nudge every control a little, record how each deform bone moves, put everything back, and read the
description from that. Is measuring good enough to carry "any rig"?

## Short answer

- **Measuring is a reliable source of facts about a rig. It is not a description on its own.**
- The control that really turns a joint passes the measured test on 189 of 198 joints. Picking
  *which* of the passing controls the animator uses is the hard part, and no rule we found settles it.
- On a rig nobody tuned for, expect about **17 to 19 of 22** body joints right. The untuned measurer
  already gives 17. The ranking rules found here add 0 to 2 joints once tested fairly.
- The "done when" of #7171 (arms, legs and spine found on four of five test rigs with no hand
  correction) is **not met**. Only the plain Mixamo skeleton needs no correction.
- Where a solver was actually run on the measured description, the pose did not land: up to 30 mm
  off on the Rigify human, feet up to 62 degrees off on the wooden doll.
- The bigger finding is about the model, not the measurer: **"one deform bone and one control per
  joint" does not fit real rigs.** Spines share controls, controls have gains other than one, feet
  hang on world-space targets. A description has to carry that, and a hand correction step is
  required, not optional.

## What was done

1. One generic measurer was written (`code/measure_frozen.py`): no rig names, no bone names. For each
   candidate control and each open channel it nudges (rotation 0.05 rad, location 1 % of the height),
   evaluates, records the change of every deform bone, and restores.
2. It was developed on three rigs only (Rigify human, sky, Mixamo), then **frozen** (checksum and time
   in `results/FREEZE.txt`) and run on six held-out rigs: Rain, the cartoon character, MrBHead, the
   wooden doll and the two Body Mechanics rigs.
3. Each rig then got its own investigator and, after that, its own independent reviewer. Every
   reviewer reran the numbers with their own code and tried to break the claims.

Scores are joints right out of 22: hips, three spine joints, neck, head, and clavicle, upper arm,
forearm, hand, thigh, shin, foot, toe on both sides. The two Body Mechanics rigs are one rig type, so
there are eight independent rigs, not nine.

Not in the test set: base rigs from Auto-Rig Pro and CloudRig. Rain is of the CloudRig family but is
a heavy production rig, not a base rig.

## Scores of the frozen measurer

| Rig | Measuring finds the control | True control passes the test | Whole chain, no hand input | Name guesser alone |
|---|---|---|---|---|
| *developed on:* sky | 21 | 22 | 21 | 21 |
| Rigify human | 18 | 20 | 18 | 5 |
| Mixamo | 22 | 22 | 18 | 18 |
| *held out:* cartoon character | 5 | 22 | 4 | 14 |
| Body Mechanics Jack | 20 | 21 | 20 | 5 |
| Body Mechanics Jill | 18 | 21 | 18 | 5 |
| MrBHead | 18 | 20 | 16 | 18 |
| wooden doll | 17 | 22 | 8 | 4 |
| Rain | 14 | 19 | 14 | 13 |
| **all nine** | **153 of 198** | **189** | **137** | **103** |

- "Whole chain" means the name guesser picks the deform bones and measuring picks the controls.
- The name guesser carries rules fitted to four of these rigs in the earlier spike, so its column
  flatters it.
- All eight reviewers reproduced these numbers, most of them bit for bit.

**These scores are against a truth table that turned out to be partly wrong.** See the next section.

## The truth table was wrong in three places

The table came from the solver spike (#7175). The reviews checked it in the live rigs.

| Rig | What was wrong | Effect |
|---|---|---|
| Rigify human | The table expects `hips` and `chest` for the spine. The solver spike itself overrode that by hand and posed through the four `spine_fk` controls, which turn their bones 1:1. The table as written was never posed. | Frozen measurer 18 becomes 20 |
| wooden doll | Foot and toe bones are always held by IK and can only twist. The controls the measurer picked are the ones that bend them. | The toe "misses" were right |
| Rain | Many controls come as twins. The rig's own layer names and operators show the visible `_Parent` twin is the animator's control, for upper arms, thighs, hips and the body control. The table names the inner twin. | Frozen measurer 14 becomes 12 |

The truth held on sky, the cartoon character, MrBHead, Mixamo and Body Mechanics.

## What measuring gives reliably

- **A valid control per joint**, on 189 of 198 joints: one that turns the joint 1:1 about its own head.
- **IK/FK switches with polarity and default state**, when they are custom properties or slider bones
  that drive a constraint's influence. Names would get these wrong: on sky 1 means IK, on Rigify 0
  means IK, and `hinge` means opposite things on two bones of the same rig.
- **Which controls are dead as the rig ships.** Five of the eight rigs ship with some or all limbs in IK,
  so those FK controls do nothing until a switch is flipped.
- **Couplings as numbers.** MrBHead: one control turns two spine joints by the same angle, and the
  head turns half a degree per degree of its control. Rain: each spine control turns its own bone
  about half and everything above it fully.
- **Locks and dead channels.** About half of all candidate channels move nothing.
- **Robust on plain skeletons.** Mixamo scored 22 of 22 in 52 runs: other characters, clips applied,
  scaled, rotated, posed, other rotation modes, a second armature in the scene.
- **The rig is left as it was**, with one exception (see "Defects").

## What measuring cannot settle

- **Which valid control the animator uses.** Helper bones, parents, twins and the deform bones
  themselves pass the same test. Median 6 to 8 controls pass per joint.
- **Joints with no control of their own.** On a Rigify spine without FK spine controls (Body
  Mechanics), `hips` and `chest` each carry half of the two middle joints. With every visible control
  an even bend over the three spine joints still misses by a third.
- **Anything that goes through bendy bones.** On Rain a spine twist turned the bone matrices by 1 to
  11 % while the mesh turned 59 to 100 %. Bone matrices do not show it.
- **Targets fixed in world space.** The wooden doll's feet aim at a target with no parent, so they do
  not follow the leg. The measurer skips one-bone IK chains and never reports it.
- **Where the body control is anchored.** On the Rigify human the right spine controls with the
  wrong anchor joint still miss by 52 to 156 mm.
- **Limits.** Clavicles that stop at 20 degrees, hinge axes, joint ranges: not measured.

## Ranking rules: what was tried and what survives

Six ways to pick among the passing controls were tested on the saved data of all nine rigs.

| Rule | Chosen and scored on the same nine rigs | Leave one rig out |
|---|---|---|
| Frozen order (untuned) | 153 | 153 |
| Custom shape first | 158 | 158 |
| Exact pivot and all axes before shape (doll) | 169 | about 156 |
| "Presented" first: custom shape or visible (cartoon) | 169 | about 163 |
| Parent rule on top of shape first (Rigify) | 172 | about 172 |
| Parent-relative test with a searched order (MrBHead) | 178 | about 162 |

- **Leave one rig out** means the rule and its thresholds are chosen on the other rigs and scored on
  the one left out. It is the number to trust. The reviewers searched different sets of rules, so the
  right-hand column is a range (156 to 172), not a ranking.
- Each tuned rule could only be learned with its own rig in the data. Without the doll, the doll
  falls to 6. Without the cartoon character, the cartoon falls to 13 to 16.
- **The parent rule is the one with a reason behind it and the one that held up:** a joint's own
  control turns the joint and not the bone above it. Its threshold must be 0.75, not 0.5: true limb
  controls turn their upper twist segment by 0.4956 to 0.4998, right on the first threshold.
- **Custom shape is the strongest single signal and the most fragile.** A rig with shapes on
  mechanism bones, or with no shapes on its controls (the doll), breaks every shape-based rule.
- **Visibility is session state, not rig design.** One "show all bone collections" click takes the
  cartoon character from 21 to 5 under the "presented" rule. Do not rank by it.
- **"Keyed in an action" and selection sets fail as a ranking signal.** Actions are often made in IK,
  so FK controls are never keyed (cartoon 21 to 10). They are useful for something else: they show
  which mode the rig is animated in.

## Tested with a solver

Only two reviewers ran a solver or a write-back test. Both "it would work" claims failed.

| Rig | Description used | Worst joint error |
|---|---|---|
| Rigify human | Measured, with or without the parent rule | up to 30 mm |
| Rigify human | Old truth table | 74 to 201 mm |
| Rigify human | Corrected spine controls, body anchored at spine2 | 0.00 mm |
| wooden doll | Best rule, or the truth table | 18 joints exact, feet and toes up to 62 degrees and 72 mm |
| wooden doll | Same, plus the world-space foot target | lands |

The hand-correction counts in the per-rig reports (0 to 4 per rig) were inferred from the scores, not
tested. The reviewers' counts are higher: about 15 on the cartoon character with the code as written,
6 to 10 on Rain.

## Defects found in the measurer

To fix before any of this is built on:

1. **Wrong switch state reported.** It reports "all switches flipped" for a joint where one limb
   switch would do. Applied as written, that puts sky's arms in IK and kills nine controls. The right
   state is the union of the smallest per-joint flips, measured once more to confirm. The scorer
   compares names only and cannot see this.
2. **Switches it cannot see.** Parent, hinge and follow switches drive constraint target weights, not
   influence, and make no control live or dead. Missed: 13 of 19 effective switches on Body
   Mechanics, 18 properties on Rain. Following every driver to what it writes finds them.
3. **A bug:** drivers that mute a constraint are collected but only influence is read, so Rigify's
   pole switch is never flipped.
4. **False IK controls from the rest pose.** A spine or neck whose bones lean to opposite sides reads
   as an IK chain. This is the whole difference between Jack (20) and Jill (18): turning one control
   flips it either way. A stretched arm hides its real hand IK control.
5. **IK controls not found on four rigs** (cartoon, MrBHead, doll, Rain). Reading the IK constraints
   (owner, target, pole) gives exactly 4 ends and 4 poles on six rigs.
6. **Selection is dropped.** Hiding the meshes for speed deselects them. The "unchanged" hash does
   not cover selection.
7. **Dependency cycles.** MrBHead loads with 7. One evaluation is then not enough: responses lag a
   step, and one leg nudge leaked into the next control's record. Evaluate twice on such rigs.
8. **Silent failures:** height is taken along world z (a y-up rig gets thresholds ten times too
   small); under a 3:1 object scale the body control wins only by list order.
9. **One constraint breaks the plain-skeleton case:** a spine bone that copies the rotation of the
   one below gives 21 of 22 on Mixamo.
10. **Mirror pairs** assume the world x plane and skip controls near the midline. Fixes exist, but
    the first one proposed added about 20 false pairs on Rain; check every added pair, not only the
    eight limb pairs.

## Cost

| Rig | Evaluations | Time |
|---|---|---|
| Mixamo | 496 | 0.2 s |
| sky | 4786 | about 14 s |
| Rigify human | 4752 | about 15 s |
| Rain, as first written | 45 575 | 606 s |
| Rain, pruned by dependencies, same result on all 22 joints | 14 344 | 252 s |

Timings are from a machine in use by others, so they are rough. Three to four minutes fits a
one-time "analyse rig" step whose result is saved, not something that runs on every use.

## What this means for the plan

1. **Keep measuring, change what it is for.** It should fill the description with measured facts
   (which controls move which joints, by how much, in which switch state) and propose a control per
   joint. It should not be expected to finish the job.
2. **The description (#7167) needs more than one control per joint.** At least:
   - a gain per control and joint, in the joint's own frame;
   - joints that share one control, and joints with no control of their own, solved as a group;
   - the switch state in which an entry holds, as the smallest set of flips;
   - follow, hinge and parent switches as their own kind, left at default when posing;
   - both routes for a limb, IK and FK, since most rigs ship in IK;
   - the joint the body control is anchored at;
   - world-space targets a part depends on;
   - "pelvis only" next to "whole torso" where a rig has both.
3. **The hand correction is part of the first version.** With 17 to 19 of 22 expected, most rigs need
   three to five corrections. The gesture is #7200. It should start from the measured shortlist: the
   right control is on it 95 % of the time.
4. **The solver should read the measured response, not a name per joint.** Rain's and MrBHead's
   spines can be solved from the full response. They cannot from "one control per joint at 1:1".
5. **Set the pass mark on what a user has to fix,** counted with a solver run, not on joints matched
   against a table. The table was wrong on three of eight rigs.
6. **Generated rigs are the easier case.** A fresh Rigify rig hides only its mechanism collections,
   its controls all have shapes, and its switches follow one scheme. An entry written by the
   generator's own data (the `kit` kind of entry in #7167) would beat measuring there.

## Not checked

- Base rigs from Auto-Rig Pro and CloudRig, and any rig outside these nine.
- A solver run on six of the eight rigs.
- The interactive side: undo, the modified flag of the file, measuring in Edit or Pose Mode.
- Rigs with scripted drivers (scripts were off in these runs).
- Whether the measured switch finder (flip each property alone) scales: estimated at 10 s on Rain,
  not run.
- The spine rule found on Rain ("lever"): it fires on no other rig here, so nothing validates it.
- The body control rule that reached 9 of 9: it was built after seeing all nine rigs.
- Joint ranges and hinge axes.

## Files

- `FIRST_REPORT.md`, `README.md`: the first pass, how to run it.
- `code/`: the measurer (`measure_frozen.py`, `measure_v2.py`), loader, scorer, truth, step study,
  library override test, hash test.
- `results/`: score tables (`TABLES.md`), freeze record, small result files. The raw response arrays
  are not committed (91 MB); `scripts/` regenerates them.
- `per_rig/<rig>/RIG_REPORT.md`: the investigation for each rig.
- `per_rig/<rig>/review/REVIEW.md`: the independent review, with its own scripts and results.

Rigs used: Animation Fundamentals "sky", a Rigify human generated here, Mixamo characters, the
Fantasy Cartoon Character by Shadosk (CC-BY), the Body Mechanics rigs (CC0), MrBHead (CC0), the
wooden doll by DUDEgram (CC-BY) and Rain v2 by Blender Studio. No rig file is part of this folder.
