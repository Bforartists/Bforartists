# Puppet skeleton: can it be derived from any rig?

7 December 2026. Part of the full body solver spike (#7175). It follows `../puppet-mode/PUPPET_MODE_NOTES.md`,
which proposes posing a plain skeleton of the character's main joints and fitting the rig's
controls afterwards.

This is the reviewed summary. A method was developed on three rigs and frozen. It was then run on
eleven rigs it had never seen, one tester per rig, and each result was checked by an independent
reviewer who reran it and tested the tester's explanations by experiment. A twelfth reviewer
checked the method itself. Where a tester and a reviewer disagree, this summary follows the
reviewer.

## Short answer

- **A puppet skeleton can carry real rigs.** On every rig with controls where a corrected
  skeleton was fitted, it follows the rig closely as long as the rig's limbs do not stretch,
  including a production character's own walk and run.
- **Deriving that skeleton automatically does not work yet.** The frozen method gives a usable
  tree only on the cat, a plain tree of deform bones, where copying the bone hierarchy does just
  as well. On the dragon, also a plain tree, it does worse than that copy. On every rig with
  controls it needs many corrections by hand.
- **The failures have few causes, and most are not about thresholds.** They come from what the
  method poses, where it reads the mesh from, and how it chooses between several possible parents.
- **Three things are missing from the skeleton itself:** segments that change length, joints that
  slide or only roll, and a root above the body.

## What was tested

The method poses the rig and watches which deform bones move together. Bones that stay together
are one joint. A joint's parent is the joint that its pivot stays fixed relative to; this is
called a measured parent below. A joint with no measured parent is placed by fallback rules: the
rig's own parent chain, then the nearest joint. The rig is posed in three stages: only the bones
the animator can see, then the bones nothing drives, then every bone. The method uses no bone
names and no code for a specific rig generator. `METHOD_REPORT.md` describes it; the frozen
scripts are in `code/`.

Rigs it was developed on: sky (hand built), Body Mechanics Jack (Rigify) and a bird (CloudRig).

Rigs it had never seen: two production bipeds (Sprite and Rain, CloudRig), a hand-built biped with
a tail, a spider, a small robot, a snail and a ball with legs, a cat and a dragon imported from
glTF, and a Rigify human and an Auto-Rig Pro human generated for the test.

Each tester wrote down the joint tree a rigger would draw for the character before running the
method, and recorded a hash of that file.

## Results of the frozen method

"Expected" is the number of joints in the tester's hand-drawn tree, written before the run.
"Matched" is how many of them the method found. Where the reviewer corrected the tree, the
reviewer's figures follow in brackets. "Corrections" counts the edits by hand (re-parent, merge,
split, add) that would make the derived tree right, as counted by the reviewer.

| Rig | Expected | Matched | Extra | Corrections | Usable as derived |
|---|---|---|---|---|---|
| Cat (glTF) | 19 | 19 | 2 | 1 to 2 | Yes, but see below |
| Dragon (glTF) | 77 | 75 | 3 | 8 | No: five wrong parents and a wrong root |
| Ball with legs | 9 | 9 | 7 | 9, of which 7 needed | No |
| Snail | 16 (14) | 16 (14) | 24 (26) | about 28 (30) | No |
| Spider | 28 | 28 | 22 | about 30 | No |
| Biped with tail | 59 (65) | 36 (42) | 20 (14) | 43, or 20 without fingers (37, or 14) | Trunk, limbs and tail only |
| Rigify human | 52 | 30 | 66 | 41, or 19 without fingers | Spine, arms and legs only |
| Auto-Rig Pro human | 51 | 25 (23) | 12 | 19 and 28 finger joints; 5 give a sensible body | Upper body only |
| Rain | 61 (53) | 47 (39) | 131 (139) | about 156, or 50 to 60 for the body | Trunk, legs and feet only |
| Sprite | 43 (44) | 17 (18) | 49 (48) | about 90 | No |
| Small robot | 37 (41) | 8 (8) | 1 (1) | about 37, a rebuild | No |

- **The cat and the dragon prove nothing about the method.** Both are plain trees of deform bones
  with no controls. The derived tree is the rig's own bone hierarchy. On the dragon, copying the
  hierarchy scores better than the method.
- **On the robot the method returned a skeleton built from 2.5 % of the character, with no
  warning.** Its parts are attached to bones by a constraint on each mesh object, not by weights,
  and the method only reads meshes with an Armature modifier.
- **The scores on the three development rigs say little about new rigs.** More than 20 thresholds
  were tuned on them, and two of their three truth tables had errors.

## A correct skeleton does carry the rigs

Reviewers fitted corrected trees and compared them with the derived tree on the same poses.
Errors are the worst joint position error as a share of the character's size, unless stated. The
rows are not comparable with each other: the poses differ, as the second column says.

| Rig | Poses | Derived tree | Corrected tree | What is left |
|---|---|---|---|---|
| Auto-Rig Pro human | random | 12.8 % | 1.5 % with four leg re-parents, 2.7 % with the full hand-drawn tree | The hip sliding in the pelvis |
| Sprite | her walk | 15.9 % | 5.7 % (0.5 % median) | Leg stretch |
| Sprite | a run | 22.3 % | 6.2 % (0.9 % median) | Leg stretch |
| Rain, arms | random, arms switched to FK | 29.7 % | 0.6 % | Almost nothing |
| Rain, arms | random, IK with stretch off | 8.1 % | 2.5 % | |
| Ball with legs | random | 43.5 % | 7.6 % (0.6 % median) | Squash of the ball, stretchy shins |
| Small robot, wheels | random | up to 69 % on a tester's variant; the frozen tree has no wheels | 2.5 % | A sliding arm part at 4.2 % |
| Rigify human | random, stretch off | 4.5 % | 2.9 % | Folding the face into the head |
| Dragon | its own animations | 13.7 to 43 % (9 to 10 % with the root fixed) | under 0.3 % | Almost nothing |
| Body Mechanics Jack | random, hands within reach | 0.7 % | about the same | |

The dragon's percentages are of its wingspan, which is 4.3 times its body height. The robot's
figures come from a copy of the fit test that also reads parts bound by constraints.

- **The largest errors first blamed on the rigs were errors of the tree.** That holds for the
  Auto-Rig Pro legs, the robot's wheels and legs, the snail's body chain and most of the spider's
  error.
- **Where the rig's limbs stretch, no rigid tree follows.** With stretchy IK on, even the
  hand-drawn trees miss by 12.8 % on Rain's arms and 9.9 % on the Rigify human's.
- **Stretch in the test poses was real but partly self-inflicted.** The test turned the chest
  while IK hands stayed in place, which stretched arms to 1.4 to 2 times their length. With hands
  kept within reach, Jack has no pose over 3 %.

## What a rigid skeleton cannot carry

- **Limbs that change length.** Stretchy IK is on in production rigs. On Sprite's walk the thigh
  lengthens by about 2 % of her height and the feet end up 8 to 12 mm off.
- **Soft bodies under real squash and stretch.** On the snail, the correct tree fits ordinary
  poses, but with the body stretched or squashed it misses the surface by 2 % on average and up
  to 9 %.
- **Machines.** A telescoping arm slides. Shoulder pitch, head roll, wrist roll and wheel spin
  turn about one axis only. Wheels belong to the ground, with the legs closing a loop onto them.
- **A body with no single root bone.** The snail's body and shell hang from a helper bone at two
  different points. The skeleton needs its own root joint above them.
- **Faces.** Folding a face into the head costs about 3 % at the head on Rain and the Rigify
  human, and up to 16 % on Sprite when her face controls are turned at random.

So the puppet skeleton needs a length per segment that can change, a joint type per joint (ball,
hinge with its axis, roll, slide), and a root of its own. Rotation locks on the rig already state
much of the joint type; the method ignores them.

## Why the derivation fails

### 1. What gets posed decides the answer

- **One posing stage uses the bones the animator can see, which is how the file was last saved.**
  Sprite and Rain were saved with their finger controls hidden, so the fingers were never moved
  through their controls, and the stages that do move them tear them off the hand. The
  bird's result changes from 30 to 43 joints when its hidden FK controls are shown.
- **Another stage turns every bone directly, which tears the rig apart.** Bones must stay
  together in every stage to count as one body, so this stage blocks all grouping. The grouping
  step merged nothing on any rig. It also splits parts no animator can separate, such as the two
  glute bones of a Rigify human.
- **The result depends on the IK or FK switch at the time.** On Rain, deriving in FK puts the hand
  right and the collarbone wrong.
- **Visible controls that have no deform bone of their own move a child's root against its
  parent,** and no parent is found: a hip shift on Auto-Rig Pro (1 to 2 cm), a shoulder root and
  head squash on Sprite, a squash control on the ball.

### 2. The mesh is read from the wrong place

- **Weights are read before modifiers.** The bird's "unweighted" right leg is weighted: its mesh
  has a Mirror modifier before the armature. Reading after it recovers 7 joints.
- **Hidden meshes count.** Hidden props on the snail's shell made the shell 56 % of the surface
  and the root. Hidden floor and path helpers set the robot's size to 21.8 units where the robot
  is 0.93.
- **Parts bound by a constraint and parts parented to other parts are not read.** A mesh bound by
  Mesh Deform is read only through its cage.
- **Leftover vertex groups on helper bones are taken as skin.**
- **Size is the largest extent:** a wingspan, a tail, a hidden bundle. Every tolerance scales
  with it.

### 3. Surface share cannot say what a joint is

- **The outer finger segments are lost on all five new bipeds.** A finger segment covers 0.01 to
  0.15 % of the surface and the cutoff for small tips is 0.15 %. Three reviewers confirmed this on
  three rigs: one with a modelled production hand, and two by binding a denser mesh with every
  finger bone weighted. The loss is the rule, not the mesh.
- **Helpers stay as joints.** Twist halves carry 3.7 to 7.4 % of the surface against a 3 % limit.
- **The thresholds sit at real anatomical sizes,** so they decide anatomy. Lowering the cutoff
  brings the fingers back only by switching the rule off. On a synthetic centipede with 700 deform bones all 200 leg tips are dropped, because every
  share shrinks as bones are added.
- **Surface is dominated by things that are not body:** a tail built from 268 layered strips
  (81 % of the surface), a cap, hidden props.

### 4. The choice between possible parents is fragile

- **Several bones often pass as the parent of the same child,** and the method takes the nearest.
  On Rain the hand hangs off a mechanism bone because two distances differ by a tenth of a
  nanometre. On the tailed biped the tail sits under one buttock because both are exactly as near.
- **Near-ties around a fixed tolerance flip whole structures.** One hand differs from the other
  because a measurement is 0.196 % on one side and 0.203 % on the other, against 0.2 %.
- **Two halves of one limb segment, each pinned to the other, are ordered by how many joints hang
  below each and then by weight.** That turns limb segments upside down on Auto-Rig Pro and
  Sprite, and makes eight identical spider legs come out in three patterns, depending on how each
  was weight-painted.
- **Bones that follow the curve of a bendy bone have no fixed pivot in that bone's frame.** The
  spider's hips drift about 3 % against the body bone and 0 % against the segment they sit on.
- **Only bone ends are tested as pivots.** On the ball, the ankle is perfectly fixed to the shin
  but lies past its tip.

### 5. The fallbacks turn a small miss into an absurd tree

- **A part with no measured parent may only attach to the tree that existed at the start.** A
  spider's foot hangs on a mouth part 46 mm away, not on its own shin at 0 mm. All 16 loose face
  and sole pieces of the snail hang on the shell. On the ball, one missed measurement at the hips
  sends the feet to the root.
- **Once the tree has fallen into pieces, the largest piece becomes the root.**
- **An empty bone above the body is always kept as the root,** as on both glTF imports.

### 6. What only the rig's animation shows

The dragon comes from a game pipeline. Its thighs and tail are parented to the first spine bone
and its clavicles to the neck, and its animations use location keys to keep them on the pelvis
and chest. The true joints show only in how the rig is animated. The method never looks at a
rig's actions. Where a rig has animation, it is a record of how the rig is meant to move, made by
an animator, and should be used as poses.

## Faults of the test itself

- **The fit test is not independent.** It poses the rig the way the derivation does.
- **Its median error hides a wrong tree.** With one parent wrong on the cat, the worst joint
  error is 7.7 to 11.8 % and the median stays 0.
- **It cannot penalise extra joints.**
- **It does not see bendy bone curves, lattices or shrinkwrap,** and it never stretches anything.
- **It inflates one error along a long chain,** five to six times on a wing.
- **Random poses taken after action frames keep the switches the last frame set,** such as IK or
  FK and stretch.
- **The result depends on the random seed.** The Rigify human gives 93 to 99 joints over four
  seeds. Every rig was otherwise run with one seed.
- **The scoring hides broken structure.** It counts wrong parents only for matched joints, and it
  matched the head to a face bone on several rigs.
- **Several flags are artefacts:** "not rigid" fires on any bone with bendy segments, and some
  stretch figures divide by a near-zero distance.
- **Joint orientations are copied from bone axes,** which are 90 degrees off on the glTF cat, and
  the body-part labels are unreliable.

## Defects in the script

- **Object selection is not always restored.** On four rigs, meshes or other objects ended up
  deselected. Pose, properties, constraints, drivers, visibility, mode and frame were restored
  exactly on every rig, with up to 10,000 state items compared.
- **Cost grows with the square of the deform bone count:** about 3 s at 56 deform bones, about 2.5
  minutes on Rain, nearly 6 minutes at 700. That suits a step done once per rig, not an interactive one.

## What to change, in order

1. **Count what was measured, and stop or warn below a share.** "N of M parts that move with the
   rig were measured."
2. **Read the mesh as it reaches the armature:** after Mirror and similar modifiers, including
   parts bound by object constraints, by parenting to another part and by Mesh Deform. Leave out
   hidden helper meshes, but not everything hidden: an animator may hide a real part, so "visible
   or renderable" is the safer test. Skip vertex groups of bones that deform nothing.
3. **Pose what an animator can pose.** Show all control collections, set IK or FK and other
   switches to a known state first, move IK targets through their controls and keep them within
   reach, respect rotation locks, and do not turn deform bones directly. Detect tearing: bones
   that touch at rest must stay touching.
4. **Use the rig's own animation as poses when it has any.**
5. **Do not take the scale from the largest extent.** A wingspan or a tail is not the body. Simply
   scaling to the body height did slightly worse on the tailed biped, so this needs more than a
   swap of numbers.
6. **Choose between possible parents by evidence, not distance:** test pivots relative to the
   bendy segment a bone sits on, solve for the fixed point instead of testing bone ends, allow a
   joint that slides slightly, test for twist before treating two pinned halves as siblings,
   order them by which half starts at the joint nearer the body, and let left and right decide
   together.
7. **Let unparented parts attach to any joint,** including ones attached a moment before, and to
   the joint whose volume contains them before the nearest one. Tried alone on the snail, the
   first half of this puts the mouth under the tongue.
8. **Judge small parts against their neighbours,** so a finger is compared with other fingers.
9. **Fold a face by containment:** a subtree that lies entirely inside its parent's volume is
   carried by the parent. On the Rigify human only the head passes this test, and the hands do
   not.
10. **Drop empty bones above the first weighted one,** and give the skeleton its own root.
11. **Build joint orientations from a joint to its child,** not from bone axes.
12. **Test with poses the derivation did not use:** animation frames, stretched poses, and the
    worst error, not the median.

Suggestions from single rigs that did not hold elsewhere or were not tried elsewhere: reading the
parent from a constraint target (argued to fit one rig family only), a lower twist limit (adds 8
twist joints on Jack), taking the heaviest nearby candidate (wrong on sky and Jack), and taking
the heaviest among the bones that pass the pivot test (repairs Rain's hand, skull, eyes and ears;
not tried elsewhere).

## What this means for the plan

- **Puppet mode as proposed stands.** A plain skeleton of main joints carries real rigs and real
  animation, provided segments can change length.
- **Automatic derivation is a proposal to correct, not a result to trust.** Even after the changes
  above, the tree needs a quick way to be fixed by hand and saved with the rig. That is the same
  conclusion the measuring experiment reached for controls (#7171, #7200).
- **Rigs built in Bforartists should carry their puppet skeleton from the start.** The builder
  knows every joint, its type and its parent, so nothing has to be derived.
- **Mechanical characters need joint types** before a solver can pose them sensibly.
- **Picking a part by its surface has to follow the modifier chain.** A click on a mesh bound by
  Mesh Deform or by an object constraint cannot be mapped to a joint from vertex groups alone.

## Not checked

- No solver was run on any derived or corrected skeleton, and nothing was written back to a rig's
  controls. This test is about the skeleton only.
- None of the proposed changes was run as a new frozen method on all rigs. Items 2, 3, 7 and
  parts of 6 were tried on one to three rigs. Items 1, 4, 8, 10, 11 and 12 were never run in a
  derivation. Item 9 is one calculation on one rig. The bendy segment test in item 6 was measured
  on the spider only.
- In the second table, the dragon's "root fixed" figure and the robot's rows come from trees and
  a fit test changed by a reviewer or tester, not from the frozen scripts.
- The cause of the spider's last leg error was not found.
- The Rigify and Auto-Rig Pro humans used stand-in meshes. Reviewers rebound denser meshes in
  memory for the finger question; no production mesh was used on those two.
- Only one rig had production walk and run clips. The foot-hold test proposed in the notes was not
  run.
- Timings were taken on a loaded machine and are rough.
- A second set of Rigify test rigs with real meshes (bipeds, single legs, four-legged and winged
  bodies) is being built and has not been used. It is the intended held-out set for the next
  version, and it is not part of this record.

## Files

- `METHOD_REPORT.md`: the method as its author describes it, and `review_method/REVIEW.md`.
- `code/`: the frozen scripts and their hashes.
- `per_rig/<rig>/RIG_REPORT.md`, `truth.json`, `skeleton.txt` and `review/REVIEW.md`. The tailed
  biped has its two reports only.
- `dev/`: truth tables and results on the three development rigs.
- `rig_manifest.json`: the test set.

## Rigs and credits

- Sprite, Rain, the bird, the spider, the snail and the small robot (Pack Bot): Blender Studio,
  CC-BY 4.0, rigged with CloudRig.
- sky and the ball with legs: Blender Studio (Animation Fundamentals), CC-BY-SA 4.0.
- Body Mechanics rigs: CC0 according to the file they came in.
- Dragon: "D&D Heroes (2003) - Red Dragon" by Ziggertron, CC-BY 4.0. Cat: "Cat by Sumpitueslag"
  by photon (that one larry), CC-BY 4.0.
- Rigify human: generated with Rigify. Auto-Rig Pro human: generated with Auto-Rig Pro by
  Artell.
- One hand-built biped with a tail was used for local tests only and is not named.
