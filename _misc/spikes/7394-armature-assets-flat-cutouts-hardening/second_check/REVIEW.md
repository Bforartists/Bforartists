# Second check: hardening of armature assets on flat cutouts (#7394)

## 1. Verdict

**Ready with warnings: ready for hands-on with the patched copy (`second_check/code_patched/`), not with the round's add-on as it stood.**

The two things the feedback asked for work. The mode dropdown looks stock, with a small button joined to it in Armature Edit Mode, and several drops followed by one Build and one Ctrl+Z work by mouse on OpenGL and Vulkan. The reported numbers reproduce exactly.

Two defects in the delivered add-on show up in the first minute of the written try-out. Both are patched here:

- Clicking a handle of another limb to select it also takes the piece under that handle out of (or into) the limb: 9 of 12 clicks went wrong, 0 of 12 after the patch.
- On character 1, the first one to try, both arms are read back to front, with the shoulder in the hand.

One first-minute gap is **not** patched. On characters 1, 2 and 5 to 8 the spine leaves the separate hips piece behind and says nothing.

On art nobody tuned for, this round reads limbs no better than before. The findings say so openly.

## 2. Holds

| Claim | Theirs | Mine |
|---|---|---|
| Real, worked on, 225 drops: right / after 2 / asked / refused / silently wrong, before | 29/83/28/4/164 | same |
| The same, now | 41/136/46/0/138 | same |
| Real, unseen, 200 drops, before and now | 64/108/20/37/79 | same; the before and after rows are identical |
| The 21 script characters: right after 2 clicks | arm 558, leg 531 | arm 558, leg 531 |
| Unseen half opened only after the freeze | yes | consistent: last add-on edit 12:01, frozen copy 12:04, first unseen log 12:07; the frozen copy equals the add-on. File times cannot prove nobody looked earlier |
| Several drops, headless | 81 of 81 | 81 of 81 |
| 3D result files | 41 identical | 41 identical, also with the patches |
| Bone matrices, 18 rigs | 927, difference 0 | 927, difference 0, also with the patches |
| Plain Blender | seven posed files, 0.00000 mm difference | one new rig, 70 bones, difference 0.0, same visibility |
| Header pixels, scale 1.0 / 1.25 / narrow, both backends | identical except the button | same, with the patches: 0 pixels differ in Object and Pose Mode and with the add-on off. In Armature Edit Mode only the button is new, and what is right of it moves along |
| H stays on a control | yes | yes, also on an old rig, a linked rig and a library override |

**Interface script:** 4 small marked places instead of about 9. The menu class, the label hook, the overlay hook and the pie hook are gone.

**Live checks with the patched add-on, both backends:** five limbs and one Build; X; Ctrl+Z for a removed limb; a held piece refused; Shift+click moving a piece; one undo and redo; Esc. Also:

- The second limb asks while the first waits: the bar names the limb, Build waits, one click answers it.
- The question about old parents comes once for two limbs, and one undo restores everything.
- A drop on a 3D body while a flat limb waits is refused with "Build or Cancel the flat limbs first", and the limb stays.
- Saving in the middle of a session: the session goes on, and the saved file holds nothing of it.
- Quadruped with spine and four legs in one Build: one armature, 94 bones, legs hang from the spine.
- Characters 1 and 2 with five limbs: 78 bones, nothing moved, one undo. The bar fits a 1300 px window. A drag step takes 0.3 ms (median), 63 ms at worst.

**Start lines:** the 12 lines of the try-out text were run as self-checks from a copy holding the patched add-on. All 12 reported ready, with no errors in the logs.

## 3. Changes: claims that are wrong, too strong or unproven

1. **"Right = every joint within 5 % of the limb length and exactly the limb's pieces."** The script-ten row (470 to 639 of 730) counts joints only for arms and legs. By the stated definition it is **427 to 615**.
2. **"Counting only certain joints (plus pieces): 57 → 104 and 75 → 75."** Drops with no certain joint at all are counted as good: 39 of the 57, 51 of the 104, 27 of the 75. On drops that have a certain joint it is **18 → 53 of 94** (worked on) and **48 → 48 of 85** (unseen).
3. **Character 1: "shoulder, hand tip and hip handles off; pieces right."** The arms are turned round, not "off". This is new in this round. The version before did not reverse them, though it often missed the hands.
4. **"Each limb's collection has FK and IK child collections with one driver each."** Incomplete for legs. The FK toe, foot roll and IK toe stayed in the shared collections and no longer swapped: one FK control showed in IK, and one IK control showed in FK. The version before showed none. Patched.
5. **"Register twice clean."** The log kept as evidence is an import error. The claim itself is true: the add-on's own register test passes.
6. **Spine "right"** does not require the hips piece. If it does, spine drops right are **0 of 34** instead of 24 (worked on) and **10 of 30** instead of 22 (unseen).
7. **"The button is the way out."** Done and Cancel in the bar also leave, and so do Edit Mode and Pose Mode in the dropdown. Object Mode in the dropdown does nothing.
8. **The known regression (34 leg drops, long-armed character) costs an artist nothing.** The proposals are identical before and after, with the knee 6.0 % off. Only a lucky two-click route disappeared, and that measure does not allow handle drags. One drag of the knee fixes it. I left it alone.

## 4. Defects

### Seen in the first minute

| Defect | State |
|---|---|
| Clicking another limb's handle selects it and also takes a piece out or in. The try-out text asks for exactly this click | patched |
| Character 1: both arms back to front | patched |
| Characters 1, 2, 5, 6, 7, 8: the spine leaves the separate hips piece behind, uncoloured and unmentioned. The belt on 11 too | **open**. It can be clicked in; it then went to the chest bone and now goes to the hips bone (patched) |
| The Asset Edit Mode button, pressed while limbs wait, throws them all away without a word | patched: greyed out, with the reason as its tooltip |

### Seen later

| Defect | State |
|---|---|
| Leg foot controls do not swap with the IK switch | patched |
| In Asset Edit Mode the dropdown reads "Object Mode", and choosing Object Mode does nothing. On the first page of the guided steps it is greyed out | open. Suggestion: write "Asset Edit Mode" on the lit button |
| With five limbs on screen all lines and handles have the same yellow. Only the joint names and the bar show which limb is active | open, a design choice |
| A left leg can be called "Leg.R 2" in the bar until the spine exists (it is built as left). Two arms of a side view are "Arm.L" and "Arm.L 2" | open, small |
| Making another object active in Asset Edit Mode hides the button while Done and Cancel stay | open, small |
| Quadruped: a head drawn apart from the body stays behind | open |

### Unseen characters: what an artist sees

The proposals are the same before and after this round (`screens/proposal_character_07.png` to `_12.png`).

- **7, wooden mannequin, side view:** limbs right, joint balls come along, handles sit on them.
- **8, paper skeleton:** arms good. Left leg usable, with the ankle about 11 % off. A leg drop on the right thigh finds one bone only and asks.
- **9, paper dinosaur:** the near leg is read as thigh plus one straight shin and foot, with the ankle at the toes, and nothing asks. Far leg pieces are right, but the hip is well off. Small arms are approximate.
- **10, chunky man:** arms look right. Legs are refused with "this is the body" although the drop was on a leg. A leg drop high on the thigh, where the hand hangs, takes the arm.
- **11, woman with skirt:** arms plausible, elbow at the drawn bend. Legs are refused. A drop on the shoe takes only the shoe and asks.
- **12, tiny imp:** nothing to rig. It refuses, or asks on a lone foot.

### Is the measure fair?

Only partly, because many true joints were judged by eye. My second count uses none of those. It asks whether the pieces are right and whether elbow, wrist, knee and ankle lie inside the drawn overlap of their two pieces.

| Set, arm and leg drops | Second count: pieces and inner joints right |
|---|---|
| Unseen (by the 5 % measure: 42 of 170) | 88 of 117 scorable |
| Worked on | 122 of 156 scorable |

- On the unseen half, 70 drops had the right pieces but missed on joints. 27 of them were at most 10 % off, 28 were 10 to 20 % off and 15 were further off.
- Characters 10 and 11 look better than their score, character 9 does not (0 of 15).
- Shoulder, hip and tip handles really are the weak spot. The root lies inside the torso overlap in 63 of 131 unseen drops.
- The second count means "plausible to an artist", not "exact".

## 5. Code reading

- Every changed place in the interface script carries its reason. License headers are present, and there are no absolute paths in the add-on.
- Several files had Windows line ends (`contract.py`, `drop.py`, `entry.py`, `partedit_ui.py`, `wizard.py`, the recipes, one test). They are plain in the patched copy.
- A header hook that fails now prints its error on every redraw; before, it printed once. Small.
- The older live chain test looks only at the shared FK and IK collections, which an arm no longer uses. It fails on the new layout without a real fault. Corrected in my copy, it passes.
- The collection list is tidy: one collection per limb with an FK and an IK child. With the patch the leftover shared FK and IK collections are gone as well.

## 6. Patch

`code_patch/second_check_fixes.diff`, relative to the delivered add-on, line ends ignored. The interface script is unchanged.

| Change | Before | After |
|---|---|---|
| `adjust.py`: a click that selects a limb no longer goes on to the piece | 9 of 12 clicks wrong | 0 of 12 |
| `flat_chain.py`: a much shorter, lower end piece is the hand | character 1 arms right after 2 corrections: 9 of 16 | 16 of 16 |
| | worked-on set after 2: 136 | 143 (right at once stays 41) |
| | unseen, script ten and the 21 | identical |
| `entry.py`: button disabled while limbs wait | limbs lost | limbs kept |
| `flat_ui.py`: a clicked-in piece joins the nearest part of the spine | hips on the chest bone | hips on the hips bone, 5 of 5 characters |
| `build.py`: all leg controls join the limb's FK / IK collections | wrong controls shown: 1 in IK, 1 in FK | 0 and 0, as in the version before |

The arm rule was written after looking at character 1, so its gain there is a fix, not evidence that it carries over. On the unseen half it changes nothing.

Re-run on the final patched copy: both real sets, the headless tests, 3D files, bone matrices, the register test, and the live checks listed in section 2 on both backends. The script ten and the 21 were run with the arm rule, but not again after the `flat_ui.py` and `build.py` changes, which do not touch how arms and legs are read.

## 7. Not checked

- macOS, Linux, other graphics cards, a tablet pen, and real hands: all mouse work was simulated.
- The 7290-drop 3D ray grid was not repeated. The seven posed files were replaced by one new rig.
- The hover speed table was not repeated.
- Two of the round's live cases were not repeated: the mesh version of the simple figure and the hard side view.
- Whether taking the hips along automatically would harm other characters. That is a rule change and needs its own round.

## 8. Files

- `code_patch/second_check_fixes.diff`
- `code_patched/bfa_rigging/`, `code_patched/intree/`
- `screens/`: proposals per character, five limbs, the question for a second limb, the refused 3D drop, the header at 1.25, the dropdown in Asset Edit Mode, character 1 adjusted and posed
- `my/`: scripts, logs, screenshots and result files of this review
