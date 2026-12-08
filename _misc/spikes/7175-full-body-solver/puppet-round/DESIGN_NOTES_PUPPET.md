# Puppet mode: design notes after the test round (#7175)

8 December 2026. These notes are proposals. The evidence behind them is in `FINDINGS_PUPPET_ROUND.md` in this folder; section numbers below refer to it. Nothing here is decided.

The question these notes answer: how can dragging a character by its body work on rigs built in Bforartists, on existing rigs from other engines, and on new chains a user adds, which rules does that put on a rig, and how does the user find out what works?

## 1. Where the round leaves us

- The fit is exact where the map describes the rig correctly: FK fit 0.00 to 0.004 mm on Rigify, Mixamo and Auto-Rig Pro, 0.015 mm on Rig Creator with `spine1` mapped (findings 2, 4). No rig was free of failures with a right map: three write defects (5.1 to 5.3) and the pin gap (5.5) remain, CloudRig's best map is a workaround of the format, Rig Creator's IK state needed a wrapper outside it, and the solver still drifts and stops short beyond reach (5.12, 5.13).
- What failed is of two kinds. First, the hand-written map: in three of four engine runs a map choice of the tester was part of a failure, and the reviews corrected it (findings 2). Second, the rules by which the tool writes back to the rig: the four engine reviews found the body-control rotation reset and the Euler or quaternion continuity defect on every rig they ran, and location zeroing on the three rigs where they looked (CloudRig was not tested for it). The Rig Creator review set out to probe the Mixamo review's list, so its repeats were not found independently.
- Four problems of the solver and the format are still open: drift over repeated drags, targets beyond a limb's reach, a straight leg the solver does not bend after a clamped read (findings 5.9), and a format that only knows a biped.

## 2. Rules for the tool

Each rule comes from a measured failure (findings, section 5).

1. **Write the change, not the pose.** Store every control as the rig has it at the press. Apply only the puppet's change on top.
2. **Touch nothing the drag does not mean to change.** This covers the location of FK controls and the rotation of the body control (5.1, 5.2) and every control the description does not list (5.14). Scale is already kept; its failure is that the puppet does not model it (5.7, rule 6).
3. **Pin a foot where it is, not where its control is.** When an IK target is out of reach, the foot is not at the target. Show that, and offer to bring the target to the foot. Do not do it silently, because it changes what the animator set. In the tests only a full placement (position and orientation) held the foot, and with foot roll in use it was worse than leaving the target (findings 5.5).
4. **Keys must be continuous with their neighbours,** for Euler angles and for quaternions.
5. **Never change a rig setting to make the fit better.** IK stretch and switches stay as the animator left them. Changing between IK and FK is an explicit choice of the user.
6. **Read the rig at every press:** segment lengths, scale, limits, switch values. The pose itself is re-read only when the state key changes: re-reading it at every press added drift (Rigify hand 94.5 against 83.5 mm, Auto-Rig Pro 91.5 against 73.9; findings 4, 5.13). Take joint limits from the rig. A puppet with no limits was run only as a diagnosis on single starts (5.8); the Mixamo review proposes the puppet's own limits as a tool setting.
7. **Read each joint from the right bone.** This is often not the deform bone.
8. **Treat an IK/FK switch as a blend.** A value between 0 and 1 is a state the tool must either handle or decline with a message. A switch owned by an add-on also ties keyed shots to that add-on: on Rig Creator a shot keyed in one state is 152 to 1108 mm off when opened in the other (findings 7.4).
9. **Check for edits made outside the tool before trusting a remembered pose.**
10. **On dense meshes, draw a preview while dragging and write to the rig on release.** The skinned preview differs from the rig's mesh by 18 to 23 mm on Rigify and Auto-Rig Pro with right maps, and aimed eyes are not shown (Rig Creator 36.5 mm) (findings 4). Bone count costs too: one step is 12 to 15 ms on the 962-bone Rig Creator rig (8.3).
11. **Do not let a clamped read move the rig.** A knee or elbow read beyond the puppet's range is clamped, and the relative write then moves pinned feet or stops the hips (8.8 to 89 mm; findings 5.9).
12. **Predict a gained control from what is really written,** or refuse a gain on a control that a constraint can override (5.6).
13. **Flip a limb's mode with the same relative write as a drag.** The flip path still uses the absolute write and loses 28.5 to 272.5 mm (5.11).

## 3. What a rig has to offer, as levels

A rig is not simply supported or not. The level is shown per part: a rig can be Full on the arms and FK only on the legs.

| Level | The part offers | The user gets |
|---|---|---|
| Full | One control per joint in FK. IK with a target and a pole, where the control the animator moves is the IK target (Mixamo and Rig Creator put a foot roll stack between them, which the format cannot say; findings 7.4, 7.5). A switch the tool can read and write. IK that does not stretch, or stretch the description states. | Drag anything, pins, IK and FK writing |
| Body | The above for limbs, and a spine the description expresses only in part | Limbs and hips in full. The spine through its own controls |
| FK only | Controls found, but the switch cannot be read or belongs to an add-on that is not loaded | Dragging in FK. IK limbs are left alone, with a notice |
| Not supported | Controls that do not move their joints in the state the rig is in, or no controls found. Unresolved drivers alone do not make a part unusable: Rig Creator without its add-on works in FK (findings 7.4) | A message that says what is missing |

## 4. Rigs built in Bforartists

The recipe writes the description, so nothing has to be mapped or guessed. The trial suggests these rules for our own parts:

- One control per joint, with a gain of 1.
- A body control that is separate from the hips control.
- Switches as custom properties on bones.
- IK that does not stretch by default. The cost was measured: without stretch an IK target out of reach makes a pinned foot slide by the gap (findings 5.5); with Rigify's stretch on, the IK fit is 28.29 mm (7.1).
- A bend at knee and elbow in the rest pose large enough that limbs are not at full reach. The 5.5 deg rest bend of the Mixamo leg left it at 99.9 % of its reach (findings 7.5); the bend needed was not tested.
- IK limbs that do not depend on each other. (No finding of this round shows a failure caused by dependent limbs; this is a design choice, not a result.)
- A "read from" bone per joint that carries the joint's full rotation, twist included.

## 5. Existing rigs: guided setup, not a map file

In three of four engine runs the tester's hand-written map had a wrong choice, although the testers worked from the measuring round's reviewed truth tables (findings 2). A user should never see one.

1. **Detect the engine.** Known engines leave recognisable marks. For a known template the tool ships a description, and setup is one click. In the measuring round the joint score followed the template, not the body: within one engine the human bodies scored the same, except one CloudRig body 3 joints lower, and equal scores hid different answers (on Rigify, 1 to 2 cm of rest-pose difference changed two of 22 answers). Whether one shipped description per template serves every character built from it is a proposal to test on several bodies per template.
2. **Otherwise measure and propose.** On the light biped the measurer gets 12 to 21 of 22 body joints right, depending on the engine (strict count; Rig Creator 14 against its reviewer's table). Joints to correct by hand were 0 to 7 per engine as stored, IK targets were found on 0 to 4 of 4, and no rig met the earlier pass mark once IK targets, poles and the body control are counted (measuring round, sections 1 and 3).
3. **Check by moving, not by reading.** The tool poses each proposed control in the viewport and shows what moves. The user confirms, or clicks the right control. In the round the wrong maps were found by the reviewers, who posed controls, measured what each bone carries (twist included) and compared map variants. The kit's own check, which moves each control alone but compares positions only, passed the Auto-Rig Pro map with the twist-less joint bones and refused the better maps with non-deform joint bones (findings 5.10, 6).
4. **Run the touch test as the gate.** Before a part is marked ready, the tool tests a press with no movement from several poses, on a copy in memory. If the pose moves, the part drops a level and the user is told why. In the round the touch test passed rigs that the tool then damaged: its starts never moved a control's location, turned the body control, used scale, an in-between switch or keys past 180 degrees, and it looks at one frame only (findings 2, 6). A gate needs starts from every free channel of the rig and a look at the neighbouring keys.
5. **Store the description on the armature.** Setup is done once per rig and travels with the file.

## 6. New chains and parts

- **The chain is the unit.** The user selects its bones or controls and adds it as a puppet chain. The tool measures it and proposes one of: FK chain, IK limb with a pole, hinge.
- **Three-joint IK limbs with one pole are the only IK shape the solver knows today.** Tails, tentacles and long spines are offered as FK chains with an even bend, which the solver already does for the spine.
- **Everything else stays on its own controls,** and is shown as outside the puppet.

## 7. Making it clear to the user

- **Colour the mesh by what the puppet can do** while the tool is active: draggable, FK only, not controlled.
- **Pins as markers on the mesh,** with a different look when a pin cannot hold.
- **One sentence in the status bar whenever the tool declines something.** Example: "Left leg is in IK and the tool keeps modes."
- **A reach cue while dragging,** so a hand that stops short reads as a straight arm and not as a fault.
- **No silent mode changes. One drag is one undo step.**
- **A "Check this rig" button** that runs the touch test and lists what would move, so a user can trust the tool on their own character before a shot depends on it.

## 8. Open research

- **Drift over repeated drags.** After 200 out-and-back drags without the magnet the puppet's hand is 64 to 453 mm off, depending on map and start (the puppet alone, on each map's skeleton; findings 2, 4). The return magnet tested in this round is a cache of stored poses, not a fix.
- **Targets beyond reach.** The body should follow with a fade, with a guard against large steps. Not built. The fade alone, tried as a diagnosis in the version 2 review, halved the largest step (76.4 to 36.8 mm) but did not remove it, and freeing the pelvis raised drift (crouch start, hand 8.7 to 74.9 mm) (findings 5.12).
- **Beyond the biped.** The format has one root and three-joint limbs. Whether a quadruped can be mapped was not tried; the version 2 review judged it possible in FK only.
- **Blended switches** have no tested answer yet.
