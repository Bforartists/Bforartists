# Rig description: what the test rounds of 8 December add to the format note

Research record for #7167, 8 December 2026. It adds to the format note and does not replace it. Everything here is a **proposal** except what the format note (`anim-rig-08-rig-description.md`, merged in #7241) already records. No decision in section 7 of the note is changed here; two are put back to the maintainer as questions (section 4).

## 1. Summary

Nothing in the test rounds contradicts the note's storage (custom properties `bfa_rig_*` on the armature data, bone collections as parts, bones), its stored ids or its provenance. The review tests (section 5) agree with its storage rules, run with string ids; provenance was not tested. No storage change is proposed, except two that section 3 marks: a switch path relative to the object, and an int array type as an alternative. The rounds needed 21 rig facts that have no field or rule in the note yet, and 2 more that it covers only in part (section 2); for 15 of them we propose a `bfa_rig_*` property (section 3), for 6 a rule or an open point. Two decisions are touched by new evidence and are put to the maintainer as questions, not reopened: Q1, rotation ratios (section 4a), and Q6, one general mechanism against remembered results per engine template (section 4b).

Terms. **Touch test**: a press with no mouse movement; the pose must not change. **Map**: the hand-written file the test kit used to say which control drives which joint. **Test kit**: the test scripts (not the note's Kit, the rigging add-on). Sources, short names: "findings" = puppet round findings (#7175), "design notes" = its design notes, "engine trial" (#7168), "measuring" = measuring round, second test (#7171), "characters" = the characters record. "findings 9/6" means section 9, row 6; "measuring 7/6" means section 7, item 6. "Review tests" are headless runs in the Bforartists build 5.3.

## 2. Coverage: what the tests needed, against the note

Status: **Field** = a `bfa_rig_*` name that exists in the note (checked in its sections 3.1 to 3.3). **Rule** = a rule of the note. **Partly** = a field exists but does not hold the whole fact. **NOT** = not covered.

| # | Rig fact the tests needed | Evidence | In the note |
|---|---|---|---|
| 1 | Body control that moves the whole body. A second hips control that turns pelvis and legs, not the spine (Mixamo control rig) | findings 9/6, 7.5, 4 (last row) | Field `bfa_rig_body`; the second is an ordinary control (`bfa_rig_joint`, `bfa_rig_index`) |
| 2 | Whether the body control carries rotation the animator owns | findings 9/6, 5.2 (poles jumped up to 321 mm). The fix tested was in the tool, so this informs and does not repair | Partly. The note makes the body control a referenced bone with id fields only (3.3, example 4.1), so `bfa_rig_takes` applies only if the same bone is also listed as a control of a part. Nothing says which body or world controls carry rotation the animator owns |
| 3 | Free channels of a control: rotation or location | findings 9/3, 5.1 (30 to 54 mm of location zeroed on a touch) | Field `bfa_rig_takes` (`rot`, `loc`, `both`, `none`) |
| 4 | Several controls on one joint, with shares (0.5; 1.5) | findings 9/4, 7.3; measuring 7/5 | Rule: Q1, no ratio field, warning (note 7, 3.5, 5/5). Question 4a |
| 5 | Pivot of a control (Rig Creator pelvis control, 130.1 mm from the pelvis head) | findings 9/4, 7.4 | Field `bfa_rig_pivot` |
| 6 | Controls inert in one IK/FK state | findings 9/5, 7.3, 7.5 | Field `bfa_rig_mode` |
| 7 | Switch: bone, property path, FK value, default | findings 9/8; measuring 7/2, 7/7 | Fields `bfa_rig_switch_bone`, `_path`, `_fk`, `_reset` |
| 8 | IK control the animator moves, pole control, natural pin | findings 9/9, 1 | Fields `bfa_rig_mode`, `bfa_rig_role` (`pole`), `bfa_rig_pin` |
| 9 | Follow properties and parent spaces | findings 9/10 | Fields `bfa_rig_follow_bone`, `_path` (one property). The parent switch itself: rule, note 3.5 "not described" |
| 10 | Joint limits as the rig has them | findings 9/15, 5.8 (limits copied from another rig stopped drags 43 to 89 mm short) | Rule: note 3.3 last paragraph and 3.5, read from pose bones, never copied |
| 11 | Mirror partner, side. Left/right by what a property drives, not its name (Rig Creator) | measuring 7/10; engine trial 12/10 | Fields `bfa_rig_mirror`, `bfa_rig_side` |
| 12 | A joint identity that survives rename and Rebuild; who wrote an entry | engine trial 2, 6.3, 12/1 (a wrapper needs lasting ids or a naming rule, plus a record of what the generator wrote; the Rigify rename map failed silently at 126.9 and 56.6 mm before it worked) | Partly. Rename: `bfa_rig_id` (note 2.4). Rebuild: only for the rigging add-on's own rigs, through `kit` entries plus its private `bfa_rigging_` build data, which is not part of the description (note 2.2, 2.6, 5/2). The record of what a generator wrote is that private data, not a field. A Rigify regenerate deletes the description (note 2.10), and the trial's ids were on the source (metarig) bones, which the note does not describe |
| 13 | Part kinds (arm, leg, spine, tail); reversed chains (Rigify tail, parented tip to base) | measuring 7/11 | Fields `bfa_rig_kind`, `bfa_rig_index`, `bfa_rig_pivot` (3.4). Reversed chains: untested |
| 14 | A world root apart from the body control | measuring 7/6 (five engines, five pairs); findings 9/6, 7.2 (two world-level controls) | **NOT** |
| 15 | Read bone: the bone that gives a joint its full rotation, twist included, often not the deform bone | findings 9/1, 5.10 (Auto-Rig Pro: angle error 22.37 against 0.035 degrees; CloudRig: 0.002 mm read from ORG bones, 3.0 of 30 degrees from the deform bone) | **NOT** (`bfa_rig_deform` is the deform bone) |
| 16 | Further deform bones of one joint (twist split) | findings 7.2; measuring 7 (CloudRig: each limb segment is two deform bones) | **NOT** (one `bfa_rig_deform` per control) |
| 17 | Where a part attaches. The deform chain is flat on Auto-Rig Pro and does not follow anatomy on Rig Creator | findings 9/1, 7.2; measuring 7 (parenting row) | **NOT** |
| 18 | Joint kind (ball, hinge, fixed, tip) and tip points | findings 1; 4 (Rigify map: "hands fixed to ball") | **NOT** for ball, fixed and tip. Hinges have a rule: read from the locks (3.3; example 4.1, "The elbow hinge is not stored: its locked axes show it"). 3.4 names joints, not kinds |
| 19 | Hinge axis where the rig has no locks. Rigify's FK controls have none. The map's axis, taken from the rest chain, was 5.7 degrees off the knee control's axis on Rigify, Auto-Rig Pro and CloudRig and 11.0 degrees off the elbows on Rig Creator; on Auto-Rig Pro, whose knee and elbow controls lock two axes, the locks give the axis. Locks on CloudRig and Rig Creator are not reported | findings 9/2, 4 (map effort), 5.8 (Rigify FK controls have no rotation locks), 7.1 | **NOT**: the note reads the axis from locks (3.3), which fails on Rigify |
| 20 | Scale of a control that moves a joint | findings 5.7 (Rig Creator: 19 written controls; Auto-Rig Pro pelvis control scaled 1.2: feet 17.6 mm) | **NOT** (`bfa_rig_takes` has no scale) |
| 21 | Rotation mode of a control (Euler or quaternion) | findings 9/3, 5.3 (401 to 2109 mm of spin between keys); engine trial 12/9 | **NOT**. Blender stores it on the pose bone, so no field is proposed. The engine trial (12/9) asks the description to record it because a regenerate resets it; we read that as restore data for Rebuild, which the note keeps in the rigging add-on's private build data (note 2.2), not a description field |
| 22 | Controls that move a joint only in one state of another switch | measuring 7/1; findings 7.3 (CloudRig spine controls overridden when the spine switch is 1); measuring 7 (one Rig Creator control works in one state only) | **NOT** (`bfa_rig_mode` knows IK and FK only) |
| 23 | A switch on the object, not on a bone (Rig Creator) | findings 7.4; measuring 7/7 | **NOT** (`bfa_rig_switch_bone` is a bone id) |
| 24 | A switch that blends (a value between the ends is a state) | findings 5.4 (Mixamo control rig, switch 0.5: hand drag misses 58.1 mm); design notes 8 | **NOT**; we assume the property's type says it (a float can blend), untested: no field proposed |
| 25 | State the file opens in, with and without the add-on (Rig Creator: stored constraints and stored values disagree, 0.444 mm apart at rest; a shot keyed in one state is 152 to 1108 mm off in the other) | findings 9/13, 7.4; measuring 8 | **NOT** (`bfa_rig_switch_reset` is only the state to assume) |
| 26 | Pole precondition: Rigify's pole is dead until `pole_vector` is on; another control aims the knee meanwhile | measuring 7/3, 7/9 | **NOT** |
| 27 | The IK target the constraint really uses, and what sits between it and the animator's control (foot roll stack on the Mixamo control rig and Rig Creator) | findings 9/9, 7.4, 7.5, design notes 3 | **NOT** |
| 28 | IK effector: where the limb really ends | findings 5.5 (target gap 147.3 mm, pinned foot moved 91.28 mm on the Mixamo control rig; 142.1 and 88.0 on Auto-Rig Pro) | **NOT**, probably redundant with #15 |
| 29 | IK stretch: what can change the chain's length | findings 9/9, 7.1, 7.2, 7.3, 5.14; measuring 7 (stretch row) | **NOT** |
| 30 | Rest reach of a limb and the gap to its target | findings 9/16, 5.5, 7.5 (Mixamo control rig legs at 99.9 % of reach) | **NOT**; rest data gives it (as note 1.1 does for the hips gap): no field |
| 31 | Controls that move joints but the tool does not write: tweak, face, unlisted body controls | findings 9/17, 5.14 and 7.1 (22 to 89 mm on a touch; a remembered pose missed an edit by 213 mm), 7.2 (94 selectable, 32 written, 52 of the other 62 change the mesh by over 1 mm), 7.4 (46 visible unwritten, 30 tweaks) | **NOT**: `bfa_rig_role` `tweak` is a written control |
| 32 | Which visible collections hold animator controls (one hidden on Auto-Rig Pro) | findings 9/7, 7.2, 7.4 | **NOT**. Blender stores visibility, but visibility does not answer it: an Auto-Rig Pro control sits in a hidden collection, and Rig Creator has 46 visible controls that are not written. Left open |
| 33 | Properties that change the pose or lengths (Auto-Rig Pro: 51 properties, 22 change the rest pose); length and scale inputs; aim targets on deform bones (Rig Creator eyes, 36.5 mm) | findings 9/11, 9/12, 9/14, 7.2, 5.10 | **NOT**: left open |
| 34 | A level per part, set by a test (design notes 3: full, body, FK only, none) | design notes 3, 5.4; findings 2, 6 | **NOT** |

11 rows are covered (#1, #3 to #11, #13), 2 only in part (#2, #12), 21 are not (#14 to #34). Findings 5.1, 5.2 and 5.3 are tool defects; fixes are tool rules (write the change, not the pose; keep keys continuous: design notes rules 1, 2 and 4), not fields. 5.9 and 5.11 to 5.13 name no rig fact.

## 3. Proposed additions (all proposals)

Same rules as the note: stored types `str`, `int`, `float`, `float[3]`; references by stored id, with a path relative to the bone; nothing Blender already stores (limits, locks, rotation mode, visibility, property type); every entry carries `bfa_rig_prov`. Note 2.5: an optional field needs no version bump, but a change an older reader would misread does. Three proposals are of that kind and need a version decision: the role value `watch` (an older reader may write the control), a switch owned by the object (an older reader looks for the path on a switch bone that is not there), and the `bfa_rig_when_*` condition (an older reader writes the control in every state).

| Property | Type | Level | Meaning | Evidence |
|---|---|---|---|---|
| `bfa_rig_root` | id | armature | The world root, apart from `bfa_rig_body`. Whether IK targets follow it decides which one the solver needs | #14; Auto-Rig Pro has two world-level controls, one id may not be enough (untested) |
| `bfa_rig_read` | id | control | Bone that gives the joint its position and full rotation. Default: the `bfa_rig_deform` bone. One bone may serve both, to be tested | #15 |
| `bfa_rig_deform_of` | id | referenced deform bone | The joint's main deform bone this bone belongs to (twist split). **Changes note 3.3**, where a referenced bone carries only the two id fields; such a bone would also need `bfa_rig_prov` | #16 |
| `bfa_rig_attach` | id | part | The deform bone of another part this part hangs from (arm on the spine joint) | #17 |
| `bfa_rig_joint_kind` | str | control | `ball`, `hinge`, `fixed`, `tip`. **Changes note 3.3 and example 4.1** for `hinge` ("The elbow hinge is not stored"); it could be limited to rigs whose locks do not show the kind | #18 |
| `bfa_rig_hinge_axis` | float[3] | control | Axis in the control's rest bone space, as the pivot (note 2.3). Written by measuring, only where locks do not give it; the control's `bfa_rig_prov` then has to cover a measured value on a `kit` or `hand` entry. **Changes a sentence of note 3.3** ("a hinge axis is read from the locks") | #19 |
| `bfa_rig_scale` | int | control | `1` if scaling this control moves a joint | #20 |
| `bfa_rig_when_bone`, `_path`, `_value` | id, str, float | control | The one switch value under which the control moves its joint, read like the follow fields. Also the pole precondition (a pole control valid only while `pole_vector` is on). One condition per control; two conditions are untested | #22, #26 |
| `bfa_rig_switch_owner` | str | part | `bone` (default) or `object`. For `object` there is no switch bone and the path is relative to the object: the first reference outside the armature data (note 2.1); it does not resolve when only the data is appended. Validator warning when the path does not resolve with the add-on off, or when stored constraints and stored property values disagree (#25) | #23, #25 |
| `bfa_rig_ik_target` | id | IK control | The bone the IK constraint really targets, when it is not the control. Bones between are found by following parents from the control (untested). Alternative: an int array type, a change to note 2.3 | #27 |
| `bfa_rig_ik_effector` | id | IK control | Where the chain ends, only if it is not the joint's read bone. Listed because asked; may be redundant | #28 |
| `bfa_rig_ik_stretch` | str | IK control | `never`, or a list of sources: `bone` (the IK bones' own stretch setting; on Rigify 0.1 with stretch on, and the `IK_Stretch` property does not control it), `property` (its bone id and path in two more fields, `bfa_rig_ik_stretch_bone` and `_path`, as for the switch, so that no id sits inside a string), `limit` (a Limit Distance, Rigify and CloudRig), `driven` (a driven stretch setting, Rig Creator), `twin` (a second chain, Auto-Rig Pro). Only where it is; the value is read from the rig and the tool never changes it (design notes rule 5) | findings 7.1, 7.2, 7.3; 4 (IK fit 28.29 mm with stretch on, 0.52 mm off in memory; switching it off changes an existing animation by 96.8 to 150.3 mm) |
| `bfa_rig_role` = `watch` | str value | control | Moves a joint, is not written, is read at every press and is part of the state key. Controls found by measuring that nobody described are a validator warning, not a list | #31 |
| `bfa_rig_level` | str | part | A hint: `full`, `body`, `fk_only`, `none`. Set by a touch test with starts from every free channel and a look at neighbouring keys; checked again when the rig's state differs (no add-on loaded). The round's touch test was too kind (findings 2, 6) | #34 |

Rows with no field: #21, #24, #30 (Blender stores or computes it), #25 (validator warning above), #32 and #33 (open).

## 4. Two questions for the maintainer

### 4a. Q1: rotation ratios

Question: controls that share a joint exist on healthy rigs. Is a validator warning enough?

For a stored ratio (evidence):
- CloudRig: three spine controls turn one deform bone by 0.5 each; "the 0.5 is geometry, not a constraint fraction" (findings 7.3). Rigify `chest` turns two segments by 0.5 each. Rig Creator hips and shoulders: 1.5. Rigify's tail stack, 4, 3, 2, 1, is the tester's reading, not re-checked (measuring 7, spine row, item 5).
- A warning fires on these by design, on rigs that are not faulty.

For the note's decision (evidence):
- The case the note rested on (cartoon rig, 1.4 times) was most likely a stacked constraint (note 7, Q1).
- A best CloudRig map inside the test kit's map format, gain 1 on one control, gave a 0.25 mm hand miss and 0.00 touch on spine starts (findings 5.6, 2). It carried the IK spine in a limb's IK target slot, a workaround that "stretches the format" (findings 7.3). It left spine1 to the solver's even share, not checked beyond 0.5 of height (findings 11).

Bearing on both sides: in the test map a gain of 2 on CloudRig spine controls gave an FK fit of 100.20 mm, through a defect of the test kit with gains other than 1. With the defect patched, and with the best map at gain 1 on one control, the fit was 6.33 mm (findings 5.6). A stored ratio helps only if it is right.

Open: what the tool does with a warned control (skip, or write 1:1).

### 4b. Q6: a remembered result per engine template

Question: within one template the measured scores were the same, or nearly the same, across human bodies. Does a remembered result per template count as an adapter or as a cache of the general mechanism?

Evidence for the same answer across bodies: strict scores per body, Rigify 20, 20, 20, 20; Auto-Rig Pro 22 on four; CloudRig 15, 15, 12, 15; Rig Creator 12 or 14 on all seven (six of them rescored, not re-posed); Mixamo control rig 18 on all five (measuring 4). Measuring 9/4: "This favours a description, or a template-keyed entry (the "kit" kind of entry in #7167) written once per generator, over measuring each rig." The note's `kit` means something else (see below). Measuring alone also fell short: the measurer still left 0 to 7 joint corrections per engine on the light biped (design notes 5.2).

Evidence against: equal scores hid different answers (the Rigify hips answer flips on a threshold of 1 % of height: 20.0 against 17.9 mm on the light biped, 4.4 against 16.7 mm on the male body; 1 to 2 cm of rest pose changed two of 22 answers). On the male CloudRig body, toed out 30.2 degrees, the foot missed two thresholds of the measurer by small margins (3 joints lower in all). No animal body was varied, the Mixamo control rig has one template and human files only (measuring 4). The puppet round did not test one template on several bodies (design notes 5.1).
How we read the line: if the remembered result is looked up by engine marks, carries only what the mechanism can measure, and passes the same check as a measured entry, it behaves as a cache. If it carries hand knowledge the mechanism cannot find, or is trusted unchecked, it behaves as an adapter. The note's `kit` provenance means "written by the rigging addon on build", so a remembered result would need a provenance of its own. Which side of that line is allowed is the maintainer's call.

## 5. Storage findings (review tests)

Scripts and results: `storage-tests/` next to this file.

A three-bone chain (two bones for Duplicate and Join), ids stored on `Bone` and on pose bones, string ids (not the note's random integers). Rename in Object Mode is covered by the note's own tests (section 8), not by these.

| Operation | What happens to ids | The note says (2.4) | Gap |
|---|---|---|---|
| Edit Mode in and out; rename in Edit Mode | Kept | Kept (2.1, 8) | None |
| Duplicate | The copy carries the same id | Collision rule 1 (`.001` suffix) | None. "Duplicate, then rename the original" still has to ask (note 8) |
| Symmetrize | All three `.R` bones carry the `.L` ids | Collision rule 2 (side) and the flip rules | None |
| Join (Ctrl+J) | Ids copied as they are; same ids collide; pose-level ids absent on joined bones | Random ids avoid it; Join keeps the target's armature fields | Random ids under Join: by design, never run. The test joined the armature with a copy of itself; random ids collide there too, and the `.001` naming rule (collision rule 1) has to settle it |
| Subdivide | Original keeps its id; the new segment has none | Not named (note 5/4 names X-mirror extrude only) | Name Subdivide next to Extrude; the new bone is in no list |
| Extrude | New bone has no id | Note 5/4 (X-mirror extrude) | None |
| Switch path after renaming the bone | A path that names the bone fails ("could not be resolved") | Path relative to the switch bone, found by id (3.2) | None for bones; a switch on the object has no bone (#23) |
| Second object on a copy of the armature data (seen in the Join test) | `Bone` ids present, pose-bone ids absent | Fields on `Bone`, not pose bones (2.1) | None |
| One JSON string, last character removed | Whole description unreadable | JSON rejected (2.1) | None; supports the note |

## 6. Not tested, hypotheses

- **Plain hand-built chains needing no setup.** Tested once, on a plain biped and hand-built chains, with a description generated from the bones alone; not yet in a published record. The dragged joint landed within 0.6 mm and keys survived save and reload exactly, but only with a change to the test kit's write plan (the unchanged kit missed by up to 80 mm on the biped and 580 mm on a three-bone arm). "No setup" did not hold for the biped: the foot pins were named by hand, generated pins let the feet move 3.9 to 31 mm, and with both feet pinned a hand drag moved the head 20 to 929 mm, because bones alone give no stiffness. Joint kinds, hinge axes, limits and real chain ends are not given by bones alone either. Guessing from names and hierarchy alone scored 22 of 22 joints on one plain game skeleton (note 1.1).
- **Pistons and sliding joints.** Hypothesis. The solver has no sliding joint (its joint kinds are ball, hinge, fixed and tip: findings 1; design notes 6); the test file has no machine yet (characters). A real piston aims by constraints, as in example 2 of the note, with two location-only mount controls. Parts parented to bones without weights have no deform bone to highlight.
- **Quadrupeds.** Not tried with the puppet (design notes 8; findings 11); the measuring round measured dogs and birds. Reversed tail chains: #13.
- **Blended switches.** No tested answer (design notes 8); sizes are in findings 5.4.
- **Read-back test of the task** (a hand-written description of the light biped, read by a ten line script). Not done. The note's reader ran on its own example 1. That reader ignores unknown fields (note 2.5), but it would print a `watch` control as an ordinary control, and it stops on a control without `bfa_rig_takes`. It was not run with the additions, and no addition is built.
- **Rebuild with an older version.** Version rules are in note 2.5; not tested here.
- **The proposals themselves.** None is built or tested. They come from test results on one light biped (five engines) and from the other subjects of the measuring round.
