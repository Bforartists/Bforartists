# Second look at the fix round (#7394)

## 1. Verdict

**Publish as a research record after three named fixes.**

1. Take `recheck/code_patch/recheck_fixes.diff`. The round's new side rule builds **both legs of character 2 as right legs**. Before the round, with a spine in the same Build, they came out left and right.
2. Correct five sentences in `../FINDINGS.md` (section 4).
3. Leave out or clean the files that name the real characters (section 7).

Everything else that was re-run holds. The numbers match drop for drop.

## 2. Numbers

Each cell: right at once / right after ≤ 2 corrections / asked / refused / silently wrong. All drops were run again with the round's own judging code and counted by a separate script. No drop differs from the stored results, apart from the timing field.

| set (drops) | first hands-on | hardening round | final | final with the patch |
|---|---|---|---|---|
| real, first half (225) | 17/83/28/4/176 | 17/136/46/0/162 | 41/143/46/0/138 | same |
| real, second half (200) | 48/108/20/37/95 | 48/108/20/37/95 | 64/117/80/37/19 | same |
| script ten (730) | 427/502/25/13/265 | 615/655/0/1/114 | 545/655/70/1/114 | same |
| 16 of the 21 (1168) | not run again | 1015/1089/16/0/137 | 1015/1089/16/0/137 | same |

The first round's patch is fully contained in the final add-on. The seven files that differ hold only this round's additions.

## 3. The asking rule

**Keep it. A threshold would not help. Change the words.**

Drops asked by one rule alone, and what they would have been without it:

| rule | second real half | script ten |
|---|---|---|
| bend inside one drawing | 37: all wrong | 70: all right |
| ankle with the foot along the shin | 18: all wrong, the ankle itself each time | 0 |
| covered joint of a mostly hidden limb | 0 | 0 |

The other 5 of the 60 new questions on the second half come from more than one rule. The first half gets no new question.

- **The cost is smaller than "70 of 730" sounds.** All 70 drops are one character, whose four limbs are one piece each. An artist gets four questions, one per limb.
- **One click answers it.** A click on the ring keeps the joint where it was read (moved 0.00000 of the limb, 4 of 4 limbs). The bar does not say so: it reads "click where it bends".
- **The gain is smaller than "95 → 19 silently wrong" sounds.** Answering the question alone makes 9 of the 60 drops right. After two corrections it is 41, against 32 before. In 18 of the 37 bend questions the asked elbow or knee was already good, and a shoulder, hip or tip was wrong, which nothing asks about.
- **No threshold on the bend separates good from bad.** Bends read right measure 26 to 27 and 45 degrees. Bends read wrong measure 26, 28, 32, 46 and 54 degrees.
- **Tiresome?** Not on characters cut at the joints: they get no question. On a figure with four one-piece limbs it is four clicks, which is acceptable if the bar says that the ring can be clicked.

Suggested words: "Click the ring to keep the elbow, or click where it bends". Not patched, because the bar's width can only be checked in a window.

The hidden-limb rule changed no asked joint in any of the 1155 drops of the first three sets. It is untested in practice: drop it, or say so.

## 4. Sentences to correct in FINDINGS.md

1. "Left and right are named by the character's middle, so a left leg is 'Leg.L' before any spine exists." Not on character 2 (section 5). For single drops the right side is named in 265 of 322 cases, against 256 before the round.
2. "joints of a limb that is mostly hidden" are asked: this never happened in the measured sets.
3. "turns 70 proposals that were right into questions": add that this is one character with four one-piece limbs.
4. "turns 60 silent arm and leg readings into questions": add that all 60 were wrong, and that answering alone makes 9 right.
5. The interface script: "it is greyed out while the guided steps hide the rig". Not reproduced without a window: there the stock operator ran while the rig was hidden, and its source checks a different hide flag. The other reason given is enough.

## 5. The fixes, each by a separate script

| Fix | Result |
|---|---|
| Spine takes hips, pelvis, belt | 7 of 7 characters that have such a piece, checked after a real Build: hips and pelvis on the hips bone, the belt on the next one. No limb piece taken, nothing moved (at most 0.0000002) |
| A hanging hand stays out | 6 of 6 places over the lower torso |
| Leaving Asset Edit Mode | our operator and the stock one, to every mode, from the guided steps and from the mode itself; another active object; another file; add-on turned off inside the mode: all correct |
| Armature deleted during the guided steps | **the mode stayed on**, with the dropdown and keys still swapped. Patched |
| Mode keys | exactly three are mirrored (1, 2, Shift+2), never doubled. None are left after leaving, after a file load (at the next check, up to 0.2 s) or after turning the add-on off |
| Side names, script characters | 6 of 6 cases, also moved away from the middle and in side view |
| Side names, real characters | **character 2: both legs right; character 3: both arms left, both legs right.** Patched |
| Both legs in one piece | said on 26 of 30 and 22 of 30 leg drops of the two characters that have it, never on the other ten |
| Head drawn apart | offered facing either way, up to a gap of about a third of the body length. Further away nothing is said, and a left-facing animal is then read as facing right |

**The interface script.** Four hunks, each with its reason, no line ends changed. A message-bus subscription cannot replace the new attribute: when "Object Mode" is picked in Object Mode, the stock operator skips the mode change, sends no message and leaves no undo step. A subscription could only replace the 0.2 s timer for Edit and Pose Mode. The attribute is the smallest way found. One weakness: if an add-on fails without turning off, its operator name stays behind the dropdown until restart.

## 6. Patch

`recheck/code_patch/recheck_fixes.diff`, about 35 lines, relative to the final add-on. `recheck/code_patched/` holds the patched copy.

| Change | Before | After |
|---|---|---|
| `flat_ui.py`: two limbs of one kind that read as the same side become a left and a right | character 2 legs: thigh.R and thigh.R.001 | thigh.L and thigh.R, with and without a spine, in either drop order |
| | character 3: two left arms, two right legs | one of each. In this side view the arms are the other way round from the truth file |
| `flat_ui.py`, `flat_chain.py`: a side known only from the draw order no longer sends a limb past a clearly nearer socket | not measured alone | not measured alone |
| `entry.py`: the mode ends when its armature is gone | mode, dropdown and keys stay | all back |

All four sets, the several-drops test (81 of 81), the round's own tests, 927 bone matrices and the register test give the same results with the patch. The first leg dropped on character 2 still reads "Leg.R" until the second one arrives. Two legs of the side-view dinosaur still read "Leg.Front.L" and "Leg.Front.L 2" in the bar, but are built left and right.


## 8. Regressions and code

- Register twice clean. Several drops 81 of 81. The round's new tests 7 of 7.
- 3D: 8 of the 41 result files run again, all identical.
- Bone matrices: 18 rigs, 927 matrices, largest difference 0.
- Plain Blender: one figure rigged in single drops (84 matrices) and one real character with five limbs in one Build (100 matrices), both posed: difference 0, also with the patch.
- Add-on files: license header in every script, plain line ends, no absolute paths, reasons on the additions. Three older test scripts have Windows line ends.
- Small: `question()` has a line for joint 0, which is never asked.
- The mirrored keys are copied once. A keymap changed while the mode is on is not followed.

## 9. Not checked

- Anything in a window: how the lit button, faint limbs and texts look, real key presses, the header drawing, the status line. The patch has had no window run either.
- The first hands-on add-on on the 21; 33 of the 41 3D files; the 7290-drop ray grid; the speed table; the screenshots.
- macOS, Linux, other graphics cards.
- Whether the pair rule suits characters nobody has seen yet. It was written after looking at characters 2 and 3.

## 10. Files

- `recheck/code_patch/recheck_fixes.diff`, `recheck/code_patched/bfa_rigging/`
- `recheck/scan_hits.txt`
- `recheck/scripts/`: `measure.py`, `c21.py`, `table.py`, `why.py`, `r_bend.py`, `r_ring.py`, `r_fix.py`, `r_side.py`, `r_pair.py`, `r_mode.py`, `plain_make.py`, `plain_read.py`, `scan.py`
- `recheck/logs/`, `recheck/out/`, `recheck/addons/`, `recheck/reg3d/`: working data that can be made again. It names real characters; do not publish.

## Afterwards

The patch of section 6 is in the add-on and the sentences of section 4 are corrected in `FINDINGS.md`. With the patch: the headless tests of this round (7 of 7), several drops (81 of 81) and register twice pass, and two start lines open and report ready (OpenGL and Vulkan). The full live sets were not run again after the patch.
