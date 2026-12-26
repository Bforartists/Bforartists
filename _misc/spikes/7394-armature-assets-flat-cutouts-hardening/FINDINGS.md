# Armature assets on flat cutouts: hardening after the first hands-on (#7394)

## 🟢 Overview

The four asked changes work: the mode dropdown keeps its stock look with a small Asset Edit Mode button beside it, several drops can be built with one Build, hiding a control with H stays, and the piece reading is better. A second check then found defects, and this round fixes them: the spine takes the hips piece, picking a mode leaves Asset Edit Mode, the active limb is clearly shown, and doubtful readings are asked instead of guessed. **Arm and leg handles on real characters are no more exact than before this round** (the same 17 and 42 drops right at once); what changed there is that fewer wrong ones pass without a question, and more drops need a click.

All twelve real characters have now been seen while working on the rules. Numbers on them are **no longer hold-out numbers**.

Each cell: right at once / right after ≤ 2 corrections / asked / refused / silently wrong. "Right" counts joints **and** pieces (the spine includes the hips piece).

| set (drops) | first hands-on | hardening round | now |
|---|---|---|---|
| real, worked on (225) | 17/83/28/4/176 | 17/136/46/0/162 | **41/143/46/0/138** |
| real, unseen at that round's freeze (200) | 48/108/20/37/95 | 48/108/20/37/95 | **64/117/80/37/19** |
| drawn by script, ten characters (730) | 427/502/25/13/265 | 615/655/0/1/114 | 545/655/70/1/114 |
| drawn by script, 16 of the 21, arms and legs (1168) | 1015/1079/0/0/153 | 1015/1089/16/0/137 | 1015/1089/16/0/137 |

- ⚠️ On the ten script characters the rule "a bend inside one drawing is always asked" turns 70 proposals that were right into questions and catches no wrong one there. All 70 are one character with four one-piece limbs, so for an artist that is four questions; clicking the ring keeps the joint where it was read.
- ⚠️ On the real unseen half it turns 60 silent arm and leg readings into questions; the number right at once stays 42 of 170. A third check found that all 60 were wrong before; answering the question alone makes 9 of them right, and after two corrections 41 are right, against 32 before.

## 🎨 For the artist

**What changed since the hardening round**
- 🦴 **Spine**: takes the separate hips or pelvis piece (on the hips bone), belly and belt. A hand hanging over the hips stays out. All of it shows in the adjust mode before Build.
- 🔘 **Asset Edit Mode**: the lit button reads "Asset Edit". Picking Object, Edit or Pose Mode (dropdown, pie, keys 1 / 2 / Shift+2) leaves it and goes there. Making another object active leaves it with one line saying why. The draft is kept.
- ✨ **Several limbs**: the active one has large handles and a strong line, the others are faint and still clickable.
- 🏷️ **Left and right** are named by the character's middle, so a single dropped limb is named by its side before any spine exists (right in 265 of 322 single drops, 256 before; on one real character the first leg still reads "Leg.R" until the second is dropped). After a third check, two limbs of the same kind in one Build are paired as left and right; before that fix one real character got two right legs.
- ❓ **Asked instead of guessed**: the elbow or knee of a one-piece limb, a foot that seems to end at the ankle, joints of a limb that is mostly hidden (this last rule changed no question in the 1155 measured drops: untested).
- 👖 **Both legs in one piece** (trousers, skirt with legs): the status bar says to cut them into two pieces and drop a Leg on each.
- 🐎 **A quadruped head drawn apart**: the bar says so; click it to add it to the spine.
- 👆 Clicking a handle of another limb only selects it; a puppet's arms are no longer read back to front.

**From the hardening round** (unchanged): several drops and one Build with one Ctrl+Z, H stays on a control, beards, joint blocks, fingers and clothing layers read better.

**What you will still meet**
- Shoulder, hip, hand tip and toe handles are often a little off on real art, and nothing asks. Drag them.
- Both legs in one piece still cannot be rigged without cutting the picture.
- A spine on the side-view dinosaur misses head, jaw and mouth; on the lamb head and ears; on the stick figure it takes one upper arm.
- A figure with hands and feet but no arm or leg pieces cannot be rigged.

## 🔧 Technical

### Method
- Drops at 30 / 50 / 70 % of each true segment where the limb's own piece is in front; spine drops over the torso. Headless, through the same entry as a mouse drop. Corrections by an ideal user, chosen greedily: at most two clicks or one handle drag (the real and script-ten sets; the 21 use clicks only).
- Right = every joint within 5 % of the limb length and exactly the limb's pieces.
- Real characters: 12, in two halves of 6. Truth is partly judged by eye: first half 30 certain joints and 64 by eye, second half 19 and 68. No limb has only certain joints. Spine truth is pieces and direction only.
- "Hardening round" is the add-on as that round froze it (`baseline_r2/`), measured again with the spine rows asking for the hips piece.

### Corrections to the earlier record (from the second check)
- The script-ten row counted joints only for arms and legs. Counted with pieces it is **427 → 615** of 730 for that round, not 470 → 639.
- "Certain joints only, 57 → 104" counted drops without any certain joint as good. On drops that have one it is **18 → 53 of 94** (worked on) and **48 → 48 of 85** (unseen).
- Character 1's arms were read turned round (shoulder in the hand), not merely "off". Fixed.
- Spine "right" did not require the hips piece. Requiring it, the hardening round had 0 of 34 (worked on) and 6 of 30 (unseen) right. Now 24 and 22.
- Legs: the FK toe, foot roll and IK toe did not swap with the IK switch. Fixed.
- The register test log kept as evidence was an import error. The test now runs and passes.
- "The button is the way out" was wrong: Done, Cancel, Edit Mode and Pose Mode also left; Object Mode did nothing. All ways lead out now.
- The listed regression (34 leg drops of one long-armed character) costs an artist nothing: the proposal is the same before and after, one drag of the knee fixes it.

### Second count (by the second check, on the hardening round with its patch; not repeated on the final code)
It asks only whether the pieces are right and elbow, wrist, knee and ankle lie inside the drawn overlap of their two pieces, so it uses no joint judged by eye: **88 of 117** scorable drops (unseen), **122 of 156** (worked on). It means "plausible to an artist", not "exact".

### Real characters, per character, now

| # | character | drops | now | main cause of what is left |
|---|---|---|---|---|
| 1 | jointed puppet, bent arms, long hair | 40 | 6/40/0/0/34 | shoulder, hand tip and hip handles off |
| 2 | flat robot, separate fingers and joint blocks | 42 | 6/41/0/0/36 | hand tip on the thumb side; toe |
| 3 | running stick figure, side view | 32 | 17/32/11/0/4 | no hand piece: asks; spine takes an upper arm |
| 4 | woolly lamb, short one-piece legs | 41 | 0/0/35/0/6 | knees not drawn: asks; spine misses head and ears |
| 5 | short thick creature, clothes over skin | 38 | 6/24/0/0/32 | root and tip handles off |
| 6 | cartoon man, clothes over skin | 32 | 6/6/0/0/26 | open hand: tip off; root off |
| 7 | wooden mannequin, side view | 39 | 39/39/0/0/0 | |
| 8 | paper skeleton, splayed | 41 | 15/41/17/0/9 | arm handles off; bends asked |
| 9 | paper dinosaur, side view | 33 | 0/9/23/0/10 | digitigrade legs, tiny arms; spine misses head |
| 10 | chunky man, one-piece arms, legs in one piece | 39 | 6/24/18/15/0 | legs: said to be one piece |
| 11 | woman, one-piece arms, skirt and legs in one piece | 32 | 4/4/16/12/0 | legs: said to be one piece |
| 12 | tiny imp, floating hands and feet | 16 | 0/0/6/10/0 | no limbs to rig |

Characters 1 to 6 are the first half, 7 to 12 the second.

### The changes of this round
- From the second check: a click that selects a limb no longer also toggles the piece; a much shorter lower end piece is the hand; the button is greyed while limbs wait; a clicked-in piece joins the nearest part of the spine; leg controls join the limb's FK / IK collections; Unix line ends.
- `flat_chain.py`: `trunk_of` (further trunk pieces; a thin small piece over the hips stays out), `apart_head`, `side_of`, `two_legs` with its message, and three asking rules (bend inside one drawing always; ankle with the foot pointing along the shin; covered joints of a mostly hidden limb).
- Side names: a limb root within 0.1 of the torso's half width from its middle (a side view) goes by draw order, over the body "L", behind it "R".
- `adjust.py`: the active limb drawn last and strong, the others faint.
- `entry.py`: lit label; leaving the mode by any mode choice; mode keys mirrored from the artist's keymap while the mode is on; watch for another active object.
- Interface script (`intree/space_view3d.diff`): beyond the button hook and `hidden_tags`, one class attribute `VIEW3D_HT_header.mode_operator`, used by the dropdown and the mode pie. The add-on alone could not do this: stock `object.mode_set` does nothing, and tells nobody, when "Object Mode" is picked in Object Mode. The fix round also noted the stock entry greyed out while the guided steps hide the rig; a third check could not reproduce that without a window.

### Checks on the final code
- Live windows with simulated mouse and keys, OpenGL and Vulkan, one at a time: 25 scenarios per backend all pass (13 earlier ones including five limbs and one Build, 5 from the hardening round, 3 header checks at UI scale 1.0, 1.25 and a narrow window, 4 new: leaving the mode, legs message, spine with hips, head drawn apart).
- Header pixels: add-on off identical to the stock script; add-on on, only the button is added.
- Headless: several drops 81 of 81; build on 23 flat characters, 4 of 4 limbs each, nothing moved; parents and plane tests; register twice clean; the new tests 7 of 7.
- 3D: 41 result files identical; 7290 drops of a ray grid identical (1556 with a limb); bone rest and posed matrices of 18 rigs identical (927 matrices, largest difference 0); plain Blender shows seven posed files at 0.00000 mm difference.
- Try-out start lines: 16 self-checks ready, no traceback.
- Speed, headless, first hover / later moves (median): 512 px 84 / 2.4 ms, 1024 px 204 / 2.5, 2048 px 697 / 2.4. The hardening round's add-on measured in the same session: 69 / 2.1, 182 / 2.2, 711 / 2.4; repeated runs of either differ by up to 50 ms on the first hover.

### Not checked
- No hands-on by a person yet: feel of the button, the faint limbs, the questions.
- macOS, Linux, a tablet pen, other graphics cards.
- The second count on the final code.
- Ctrl+Tab mode pie while the guided steps hide the rig; a user keymap that changes the mode keys while Asset Edit Mode is on.
- Hover speed on the real characters.
- Whether the hips rule and the side rule carry over to characters not yet seen.
