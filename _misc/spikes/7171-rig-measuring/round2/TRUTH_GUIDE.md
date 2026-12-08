# Truth tables for the rig measurer: what to write, in which format, and how to check it

Second test of the measurer (tracker task #7171). Worked example: `truth/rigify__biped_light.json`
(written by reading the rig, its constraints and its Rigify UI text block, then checked by posing, see section 5).
A second, smaller example: `truth/rigify__leg_single.json`.

## 1. What the earlier experiment used (read from `truth.py` and `score.py`, frozen copies in `code/frozen/`)

- **22 body joints:** `hips, spine1, spine2, spine3, neck, head` and, for L and R, `clav, uarm, farm, hand, thigh, shin, foot, toe`.
- **Per joint two things:** `bone` (the deform bone whose motion is scored) and `ctrl` (the one FK control that rotates it).
  `ctrl = None` means "this joint has no control of its own".
- **One more item per rig:** the body control (the control that translates the whole body), with the source of the choice.
- The tables were files from an even earlier spike (`skel_<rig>_after.json`: `names`, `org`, `ctrl`) plus a Python dictionary for the body control.
- **Not in the old truth:** IK end controls, pole controls, IK/FK switches and their states. The measurer reports all of these,
  but nobody scored them against a table (the first report judged switches by reading property names).
- **How `score.py` scores one rig (22 joints):**
  - **A strict:** the measurer's best control for the joint equals `ctrl`. If `ctrl` is `None`, strict is right when the measurer returns no control that carries the joint's children.
  - **A in qualifying list:** `ctrl` is among the (at most 12) controls that pass the measured 1:1 test, in any switch state.
  - **Bone mapping:** a truth bone that is not a weighted deform bone is mapped to the deform bone with the same head and tail. A Rigify `ORG-x` name is scored as `DEF-x`.
  - **Virtual joints:** a joint whose bone is the same as an earlier joint's bone (no bone of its own) counts as right when the measurer says "none".
  - **Body control:** best of `body_ranking` equals the truth body control.
  - **Mirror pairs:** left and right controls of the 8 limb joints recognised as a pair.
- **Known fault of that approach:** the hand-written tables were wrong on 3 of 8 rigs (Rigify human spine, the feet and toes of a wooden-doll rig, twin controls of the first test's 2216-bone production rig). The tables named the control a person expects, nobody posed it.

## 2. What a truth table must contain now

One JSON file per rig file: `truth/<engine>__<subject>.json` (same id as the split file). Plain JSON, UTF-8.

```
{
 "schema": 1,
 "engine": "rigify", "subject": "biped_light",
 "file": "rigs/rigify__biped_light.blend",
 "rig_object": "RIG BIPED Light",            # the generated armature (not the metarig)
 "joint_list": "human22",                    # which joint list (section 4); "human22" runs the frozen scorer, anything else the generic path
 "joints": {  "<joint id>": { "bone": "DEF-upper_arm.L", "note": "...",
                 "fk": { "primary": "upper_arm_fk.L",          # the one control the animator uses to turn this joint in FK; null = no control of its own
                         "valid":   [ ... ],                   # other controls that pass the posing check on all or most axes
                         "partial": [ ... ],                   # pass on some axes only (for example twist only)
                         "reject":  [ ... ],                   # controls a person or the measurer might name that FAIL the check (these are the negative tests)
                         "switches": { "upper_arm_parent.L[IK_FK]": 1 } },    # the state in which the claim holds: "<bone>[<property>]": value
                 "ik": { same fields, for the IK route; null when the joint has no IK route, primary null when the IK route has no control for it } },
              ... },
 "body": { "primary": "torso", "also": ["root"], "note": "..." },       # translates the whole body; primary null for parts with no torso
 "ik_limbs": { "arm_L": { "end": "hand_ik.L", "pole": "upper_arm_ik_target.L", "root": "upper_arm_ik.L",
                          "end_bone": "DEF-hand.L", "chain": ["DEF-upper_arm.L", "DEF-forearm.L"],
                          "switches": { "upper_arm_parent.L[IK_FK]": 0, "upper_arm_parent.L[pole_vector]": 1 } } },
 "switches": [ { "limb": "arm_L", "kind": "ik_fk", "bone": "upper_arm_parent.L", "prop": "IK_FK", "ik_value": 0, "fk_value": 1, "default": 0, "source": "..." },
               { "kind": "pole_on" | "follow" | "parent", ... } ]
}
```

Rules for filling it in:

1. **`bone` is a weighted deform bone** (the bone the mesh follows), not a helper. A limb with twist or tweak split segments (`DEF-upper_arm.L`, `.001`) is one joint: take the segment whose head is the joint. The split-off segments get no joint.
2. **"Own control" has a definition, so two people get the same answer.** A control is the own control of joint J when posing it (a) turns J's bone by 0.8 to 1.25 of the applied angle, (b) about J's own head (the head stays within 8 % of the character height of the rotation axis), and (c) turns none of J's deform ancestors (by more than 0.1 of the angle). It may carry everything below J. Controls that carry the whole body (`torso`, `root`) can pass (a) and (b) for the hips and fail (c) for everything above the hips: they belong in `body`, and for the `hips` joint only when no lower-reaching control passes.
3. **`primary` is one name.** Where several controls pass, `primary` is the one the engine designed for that joint (its UI text block, bone-collection name, or documentation), and the others go to `valid`. Never leave two controls in `primary`. Scoring has a strict column (equals `primary`) and a lenient column (primary or valid).
4. **Write both routes.** Most rigs ship in IK. A joint has an `fk` entry (state: IK/FK switch at FK) and an `ik` entry (switch at IK). In IK, a middle joint (forearm, shin) usually has no control of its own: write `"primary": null` and put the tempting controls in `reject`. The IK ends and poles go in `ik_limbs`, because they move a chain, not one joint. Remember that the pole is often off by default: the state that turns it on goes in that limb's `switches` (`pole_vector` on the Rigify biped).
5. **Switches:** list every property the engine's UI exposes for the limb (IK/FK, follow, parent, pole on/off, stretch) with its default and what each value does. Mark the IK/FK property with `"kind": "ik_fk"`. The measurer's switch output is scored against the `ik_fk` entries only; the rest are recorded so the reviewer can see what the measurer missed.
6. **No names from the measurer.** The table is written from the rig file (bones, parents, constraints, drivers, locks, custom properties, collections) and the engine's own UI text or notes (`texts/RIG_NOTES.txt` lists the control names per engine). Do not open a measurer result before the table is final.
7. **Say what you did not know.** `note` fields hold doubt, for example "animator would probably use X, check".

## 3. Worked example: Rigify biped (`truth/rigify__biped_light.json`)

How the table was written, in order:
1. Listed the rig's 35 deform bones with parent and constraints. Spine chain `DEF-spine` to `DEF-spine.006`, limbs with `.001` twist segments, `DEF-shoulder`, `DEF-breast`, `DEF-pelvis` (helpers, no joint).
2. Listed the controls by bone collection (`Torso`, `Torso (Tweak)`, `Arm.L (FK)`, `(IK)`, `Leg.L ...`) and read the Rigify UI text block: it names the IK/FK property `IK_FK` on `upper_arm_parent.L` (0 = IK) and `thigh_parent.L`, and the IK controls: end `hand_ik`, pole `upper_arm_ik_target`, root `upper_arm_ik`.
3. Wrote a draft: 22 joints, FK control per joint from the naming and from the spine constraint chain, IK control per joint from the UI text.
4. Posed every claim (section 5). The check overturned 5 of the 31 primary claims in the draft: `hips` for the hips joint (`hips` turns the pelvis about its own head only in twist; `torso` does it on all three axes), and `upper_arm_ik` / `thigh_ik` as IK controls of the upper arm and thigh on both sides (they turn the bone by 0.05 only). It also rejected `chest` as a control of spine2 (0.5) and spine3 (it also turns spine2 by half).
5. Result: 27 primary claims, 13 rejected controls recorded as negative tests, 0 disagreements between table and check. The spine joint `spine1` has no own control (every control that turns it also turns the pelvis bone `DEF-spine`): the same finding the earlier experiment's reviewer made on its Rigify human.

Differences to the earlier table for the Rigify human, which said hips = `hips`, spine1 and spine2 = none, spine3 = `chest`: the posing check supports none of `hips`, none-for-spine2 or `chest`. Both versions are in `truth/` (`rigify__biped_light__oldstyle.json` is the earlier convention, rebuilt from the earlier report text; the original file was not available). Scores for both are in PREP_REPORT.md.

## 4. Beyond bipeds: joint lists per subject type

The 22-joint list is human. The scoring code needs only this: **every joint is a (joint id, deform bone, FK control, IK control) row**, so a different subject is a different list of rows. `joint_list` names the list; for anything other than `human22`, `code/score_master.py` uses a generic path (same frozen helper functions for bone mapping and "in qualifying list"; the biped scores equal the frozen scorer's, asserted in the code). Proposed lists (a joint is a rotating segment of the deform skeleton; twist and tweak splits fold into their parent segment; helpers such as pelvis and breast bones are not joints):

| Subject type (files) | Joint list | Joints | Notes |
|---|---|---|---|
| Human biped (`biped_light`, `biped_heavy`, `biped_tail`, `body_*`) | `human22` | 22 | `biped_tail` adds `tail_1..n`; heavy and bodies have fingers, add `finger_<digit>_<1..3>_<side>` (30) as an extension list scored separately; face rigs add `jaw`, `eye_L`, `eye_R` only |
| Leg alone (`leg_single`) | `leg_single` | 4: thigh, shin, foot, toe | body control null (no torso); the world `root` is not a body control |
| Leg pair (`leg_pair`) | `leg_pair` | 9: hips + 2 x 4 | ARP and CloudRig may have extra spine bones; list what is deformed |
| Digitigrade leg (`leg_digitigrade`) | `leg_digi` | 4 to 5: thigh, shin, metatarsal (hock) if deformed, foot, toe | one more bend than the human leg; list every deformed segment root to tip |
| Quadruped (`quad_dog`, `quad_horse`) | `quad` | about 30 (dog, Rigify: 46 deform bones minus 12 twist splits minus 4 helpers) | spine chain `spine_1..n` including neck and head, `shoulder_L/R`, front leg x2 (4 joints each), hind leg x2 (4 each), `tail_1..n` where present |
| Winged (`wing_bird`, `wing_dragon`) | `wing` | bird about 25, dragon about 45 (rough, from 36 and 68 deform bones; fix when the table is written) | the `quad` list (bird: no front legs) plus per wing a chain `wing_<side>_1..n` and finger chains. Wings are FK chains in all engines, so the IK column is empty and the score is the chain score |
| Hand (`hand_realistic`) | `hand` | about 17: forearm stub, hand, 5 digits x 3 | palms (metacarpals) optional, list if deformed |
| Foot (`foot_realistic`) | `foot` | about 12: shin stub, foot, toes | |
| Head (`head_stylized`, `head_animation_realistic`) | `head` | 2 to 5: neck, head, jaw, eye_L, eye_R | face rigs have 91 to 167 deform bones; only these are scored, face controls (lips, lids, brows) are out of scope for the first round |

How the scoring extends:
- **Same rows, same columns** per file: A strict, A valid, A any route (FK or IK control of the joint), A in qualifying list, IK ends found, poles found, IK/FK switches found, body control. Report each against its own denominator (4, 9, 22, about 30 joints). **Never add scores of different subject types into one number.** Report per subject type and per engine.
- **Chains** (tail, fingers, wings) are scored per joint like limb joints; also report "whole chain right" (all joints of the chain) because a chain is useless when one link is wrong.
- **IK per limb, not per joint:** end control found (`ik_limbs.end`), pole control found. Quadrupeds have four limbs.
- **Mirror pairs** apply to any subject with two sides; the frozen scorer only does them for the 8 human limb joints, the generic path does not score mirror at all (not extended, see PREP_REPORT.md).
- **Body control:** only where the part has a torso. For leg alone, hand, foot and head write `"primary": null`; the frozen measurer still names one (on `leg_single` it names `thigh_fk.L`), which is scored wrong. That is a property of the measurer, not of the table.
- **Counts that must be stated with every score:** joints in the list, joints with truth `null`, joints that share a bone.

What happens when the frozen measurer meets these subjects (run, not tuned; details in PREP_REPORT.md): it ran without error on `leg_single` and `quad_dog` and left the rig unchanged. On `leg_single` it picks `thigh_fk.L` as body control and finds the foot IK end. On `quad_dog` it names `torso` as body control and finds IK ends on all four feet. Its mirror finder found 24 pairs on the dog.

## 5. How to verify a truth table: pose it

The earlier hand-written tables failed because nobody posed the claimed control. The posing check is code that does not use the measurer: `code/verify_truth.py`.

```
bforartists.exe -b --factory-startup <split file> --python code/verify_truth.py --python-exit-code 1 -- verify "<rig object>" truth/<id>.json <out>.json
```
(use a fresh `BLENDER_USER_RESOURCES`; `code/finalize_truth.py <draft> <verify result> <final>` merges the result into the table and prints every claim the check disagrees with.)

For each claim it sets the switches of that claim, rotates the control by 0.2 rad about each free local axis, evaluates and reads every deform bone, then restores:
- **turns:** the joint bone turns by 0.8 to 1.25 x 0.2 rad;
- **about its own head:** the bone's head stays within 8 % of the character height of the rotation axis;
- **nothing upstream:** every deform ancestor of the joint turns by less than 0.1 x 0.2 rad.
For each `ik_limbs` entry it translates the end control by 0.05 m (end bone follows by at least 0.8, chain root moves by less than 0.2) and the pole (end bone moves by less than 0.15 while the chain bends). The table is accepted when no `primary` or `valid` claim fails and every `reject` fails. A joint with `primary: null` is only trusted if the controls in `reject` were tried and failed.

Limits of the check, to be handled by the reviewer:
- The twist axis of a bone with twist segments always fails "nothing upstream" (the upper segment turns by half). Passing on the two bend axes only is normal, so `axes_ok` is recorded and `all_free_axes_ok` is not required. Passing on twist alone (the `hips` and `spine_fk` entries on the biped) is recorded as `partial`.
- It proves a control is valid. It does not prove it is the one an animator uses. That is the `primary` choice, which rests on the engine's UI text, collection names or documentation. A reviewer should challenge exactly these choices.
- It tests one pose size (0.2 rad), at the default state of everything except the switches written in the claim.
- It does not test world-space targets, bendy-bone effects, or limits.
- Scripts in the files do not run. Drivers that call Python functions will not evaluate. A tester must confirm that the IK/FK switch of the engine changes the response of the limb under these conditions (checked on the Rigify biped by probe: `upper_arm_fk.L` turns no deform bone in the file's default IK state and 5 deform bones with `IK_FK` set to 1). Not checked for ARP, CloudRig, Rig Creator, Mixamo.
- Truth tables written by one person should be re-posed by a second person with a different step (for example 0.1 and 0.4 rad) and a different state for all non-claimed switches.

## 6. Where the truth is likely to be uncertain

- Spines (Rigify, CloudRig): controls named like the joint but pivoting a segment away. Pose first.
- The hips joint: the body control and the hips control compete.
- IK-route middle joints: the control that bends them is the pole or the end, not a joint control.
- Rigs with twin controls (a parent and a child with the same shape and pivot, as in the first test's production rig): decide `primary` by the engine's visible/selectable collection, put the twin in `valid` only if it passes.
- Rig Creator generator chains and Mixamo skeletons: few helpers, but every control name must still be read from the file.
