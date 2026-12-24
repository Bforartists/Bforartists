# Third check of the flat rigs fix round (#7394)

## 1. Verdict

**Publish as a research record after the fixes in section 6.** The recorded numbers are real: every row measured again is the same, and the fixes do what they say, with one exception: a broad upright character is read as four-legged (a new fault, patch in `recheck/code_patch/`). The numbers also need one more plain sentence: **counted with the right pieces and not only the right joints, arm drops did not improve at all on the ten new characters** (161 of 305 straight and 195 of 305 after two corrections, with the first-round add-on and with the final one).

## 2. Holds (measured again)

| Claim | Here |
|---|---|
| Code not changed after the characters were drawn | Add-on equal to the frozen copy. Last code change 22:16, frozen 22:27, characters drawn from 22:28 |
| The second check's patch is contained | Yes. Beyond it, only the fix round's own changes in seven files |
| Hold-out table | Six of ten characters, 447 drops, both add-ons: **0 rows differ** |
| Bones and posed matrices unchanged by the chain display | Two arms and two legs, 9 random poses at IK 1, 0 and 0.4: rest, constraints, collections, other drivers and matrices identical, unrounded |
| 3D results unchanged | All tests run again on the final add-on: 41 of 41 files identical (37 results and 4 references) |
| Head goes with the spine, pieces can be taken out | Three of four own characters. A piece clicked out stays unattached, clicked in again it is attached |
| Four-legged body | Own dog facing right: Leg.Front.L/R on the shoulder sockets, Leg.Hind.L/R on the hip sockets, also when legs are built before the spine |
| Two touching characters | Two children hand in hand, limbs built in turns: two armatures, no piece on the wrong one |
| Keep | "Replace 3 parents? Kept pieces will not follow" before anything is built; Keep leaves the three parents |
| Saved while adjusting | Opens without the adjust mode; objects, parents, places, modifiers and data counts as before the drop |
| On and off twice | Nothing left, handlers included |
| Plain Blender | Four own characters posed (limbs and chest): bones and points identical |

The kept 3D comparison log is from 20:56, before the code was frozen, and `reg3d/new/` holds the first round's add-on. The results of the final run were not kept. Those made here are in `recheck/reg3d_final_results/`.

## 3. What the hold-out table does not say

The measure is fair on corrections (a click, a key or one handle drag, all possible for an artist) and on questions (a drop that still asks is never "right"). It judges joints only.

| Ten characters | Add-on | Right joints | Joints and pieces | After ≤2, joints | After ≤2, joints and pieces | Within 10 % |
|---|---|---|---|---|---|---|
| Arm (305) | first round | 161 | **161** | 229 | **195** | 187 |
| Arm (305) | final | 171 | **161** | 261 | **195** | 229 |
| Leg (367) | first round | 236 | 203 | 265 | 232 | 268 |
| Leg (367) | final | 253 | 220 | 288 | 255 | 285 |

- 66 of the 261 arm drops counted "right after two corrections" still have a wrong or missing piece. "86 %" is 64 % with the pieces.
- Counting wrong pieces as wrong, the final add-on is silently wrong on 142 arm and 111 leg drops, not 132 and 78.
- The straight figures with pieces are in the text under the table; the figures after corrections are not.

## 4. Four own characters

Angular knight with a raised arm and a shield; dog facing right; child with a big head, straight arms and a dress (mesh pieces); broad upright monster. Drawn after reading the ten, for this check (`recheck/mychars/`). Same measure.

| Kind (drops) | Add-on | Right straight | After ≤2 | Asked | Refused | Silently wrong |
|---|---|---|---|---|---|---|
| Arm (101) | both the same | 36 | 101 | 0 | 0 | 65 |
| Leg (163) | both the same | 12 | 163 | 0 | 0 | 151 |
| Spine (24) | first round | 0 | 6 | 0 | 0 | 24 |
| Spine (24) | final | 18 | 18 | 0 | 0 | 6 |

**Read the low arm and leg counts with care.** No limb piece was wrong or missing straight after any drop. In most misses only the shoulder or hip is off, by 5 to 8 % of the limb: on square-ended pieces it is put too far in. At 6 % the counts are 65 and 60, at 10 % all 101 and 163. The 5 % line decides more than the reading does here. After corrections the pieces are right too on 101 arm and 146 leg drops.

## 5. Defects

| # | Defect | First minute? |
|---|---|---|
| 1 | **Broad upright body read as four-legged** (monster, 1.7 times as wide as high). Head and horn stay behind on 6 of 6 drops, the legs become Leg.Front.L and Leg.Hind.L and hang from the chest and the belly instead of the hips. New in the fix round; before it the legs were right. The record named this as a possible risk; it is real | Yes, with such a character |
| 2 | **H no longer hides an IK or FK control.** It disappears and comes back when the rig is next evaluated. Alt+H shows both chains until then. Hiding by collection still works | Yes, for an artist who hides controls |
| 3 | **On a library override the IK switch goes back to 1 after save and open** unless keyed (the property cannot be overridden). Same in the first-round add-on, so from an earlier round | No, in production |
| 4 | Hover over a leg of the 49-piece figure: 91 to 99 ms for every mouse move (arm 13 ms). "1.6 to 2 ms" is for 14 pieces. Already there with the second check's patch alone; the fix round doubles only the spine hover (12 to 26 ms) | Yes, with a detailed character |
| 5 | On the broad monster both arms hang from the root and not from the shoulder sockets. Same in the first-round add-on | Yes, with such a character |
| 6 | Opening a file that cannot be read ends the adjust mode, although the old file stays | No |

### Is the hide driver the right way?
- **How:** 26 drivers for two arms and two legs, one on the Hide of each FK and IK control. The expression is simple and runs without script permission.
- **Survives:** plain Blender without the add-on, keyed switch, duplicate, linked instance, library override, save and open.
- **Cost:** defect 2.
- **Least invasive? No.** The record says collection visibility cannot do it. That is true only while limbs share the FK and IK collections. Tried on the same rig: an FK and an IK collection inside the limb's own collection, each with one driver on its visibility. One limb's chain switches alone, a control hidden by hand stays hidden, and two drivers per limb are enough. It changes the collection layout, which the rig description and other code may read, and the drivers sit on the armature data, so two objects sharing it would switch together (inferred). A good choice for the native tool; for this record a corrected sentence is enough.

## 6. Changes asked for

Apply the patch below, add the "joints and pieces" count and the sentence that arm drops did not improve by that count to the records, and correct the note on collection visibility in `NATIVE_NEEDS.md` entry 35.

### Patch, before and after
A piece that sits over the middle of the torso and above its top means an upright body.

| | Before | After |
|---|---|---|
| Monster, spine right straight | 0 of 6 | 6 of 6 |
| Monster, legs | Front.L, Hind.L, on chest and belly | Leg.L, Leg.R, on the hip sockets |
| Dog and hold-out horse | | same counts |
| Spine on 35 earlier drawings; clothes and quadruped files | | same output |

A rider drawn over the middle of a horse would now make it upright (inferred). The arms of the monster stay on the root.

## 7. Code reading

- New hooks into older files carry `# BFA #7394` and a reason. The licence line is in every add-on file. No absolute paths in the add-on.
- No new operator buttons or panel titles. The parent question has a question icon in the header, as the other questions do.
- Line endings: the five older files with Windows endings keep them, all others are LF.
- Without a licence line: 27 small test scripts (`fix/edit1` to `edit4`, `probe_hide`, `sum_f`, `holdout/montage`, 14 in `fix/check21/`, 6 in `tests/`), `run_bfa.sh` and the two `.ps1` files.

## 9. Not checked

- Anything in a window: the look of the hidden chain, mouse, header, both graphics backends, the start lines.
- Four hold-out characters (witch, cat, runner, tilted), the first round's three sets and the second check's 21 on the final code.
- The 7290 cursor rays. Real artwork.
- The patch against the 3D tests (it changes only the flat reading).
- Dropping on the second character while editing the first one's armature.

## 10. Files

In `recheck/`: `run.sh`, `reg3d.sh`; `holdout/` (measure and results); `mychars/` (generator and characters); `my/` (`hide_build`, `hide_use`, `hide_alt`, `ov_old`, `fixes`, `plain`, `cost`, `mkpatch`); `results/`; `reg3d_final_results/`; `code_patch/7394_recheck.diff`.

## Afterwards

All three changes were made: the patch is in the add-on, the records carry the "joints and pieces" count, and entry 35 is corrected. After the patch the headless build test (23 characters) and the guard test pass, and two start lines open and report ready (OpenGL and Vulkan). The hold-out table and the full live sets were not run again after the patch.
