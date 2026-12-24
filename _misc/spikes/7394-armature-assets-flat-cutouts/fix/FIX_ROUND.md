# Flat rigs, fix round (#7394)

## 📌 Overview

The second check's patch is applied and six problems it and the hands-on list named are fixed, so that a flat character built from pieces behaves like one rig: only the chain in use is shown, the head goes with the spine, a quadruped gets named front and hind legs, two touching characters stay two, and a save in the middle of adjusting does no harm. On ten new characters, drawn after the code was frozen, about half of the arm drops and two thirds of the leg drops are right straight away, and many of the rest are **wrong without a question**. The reading of flat limbs is not ready for real artwork.

## 🎨 Artist level

### Why
A posed arm showed a grey second chain, the head stayed behind when the chest bent, quadruped legs had names that said nothing, and a saved file could open in a half-finished state.

### What changed
- 🦾 A posed limb shows the hand or foot control and the pole, or the FK chain, following its IK switch. Half-way shows both.
- 🙂 Spine takes the head and what sits on it. A click takes a piece out or puts it in.
- 🐎 A horizontal body is read as a four-legged one: Leg.Front.L/R and Leg.Hind.L/R, hanging from the spine's ends.
- 👥 Two characters that touch get one armature each.
- ❓ The parent question says what Keep does: "Kept pieces will not follow".
- 💾 A file saved while adjusting opens without the adjust mode, as it was before the drop.
- ℹ️ Building a limb before a spine says to drop a Spine.

### What is still wrong, seen on the new characters
- Short thick limbs: joints off, and a beard taken into an arm.
- Winter clothes: a drop on one upper arm takes the other arm's sleeve and upper arm; the scarf goes with the arm and the glove stays.
- Wooden figure: the round joint pieces and often the hand stay behind.
- A whole bent leg drawn as one piece: the knee is put about 31 % of the leg away from where it is, with no question.
- A figure with many small pieces (49): fingers stay behind, and a drop on a thigh says "this is the body".
- Horse: the far hind leg takes the near hind foot instead of its thigh; the mane stays when the spine is built.
- One mesh with the head 4 cm above the body: the spine does not take the head.
- Not fixed on purpose in this round: a hair lock or scarf taken as an upper arm, separate fingers left out, small pieces unread in one shared picture, drops in perspective and camera view.

## 🔧 Technical

### 📊 Ten new characters, both add-ons, same drops
Characters: `fix/holdout/gen10.py` (short and thick; wooden with round joint pieces; layers of clothes; long hair, hat, skirt; one mesh with ears and a tail; side view running; horse; six pieces; tilted, leaning, scaled by 1.6; 49 pieces 340 m from the origin). Method: `fix/holdout/measure.py`. Arm and leg drops at 30, 50 and 70 % of each segment, on the pivot line and 2 cm aside, where the limb's own piece is in front. Right: every joint within 5 % of the limb length and nothing left to answer. Corrections: at most 2, each a click or one handle drag, the one that helps most first. Spine drops at six points of the torso; right: the whole head taken, no limb piece, joints running from hips to the head. The first-round add-on is `baseline_r1/`. The code was not changed after the characters were drawn.

| Kind (drops) | Add-on | Right straight | Right after ≤2 | Asked | Refused | Silently wrong |
|---|---|---|---|---|---|---|
| Arm (305) | first round | 161 (53 %) | 229 (75 %) | 2 | 32 | 110 (36 %) |
| Arm (305) | final | 171 (56 %) | 261 (86 %) | 2 | 0 | 132 (43 %) |
| Leg (367) | first round | 236 (64 %) | 265 (72 %) | 17 | 36 | 78 (21 %) |
| Leg (367) | final | 253 (69 %) | 288 (78 %) | 23 | 13 | 78 (21 %) |
| Spine (58) | first round | 0 | 36 (62 %) | 0 | 0 | 58 |
| Spine (58) | final | 46 (79 %) | 52 (90 %) | 0 | 0 | 12 (21 %) |

- Arm silently wrong is higher in the final add-on because the 32 drops on the 49-piece figure that were refused before are now accepted, with the fingers left behind.
- The first-round add-on never took the head, so its spine count is by design of that version.
- "Right" in the table above judges joints only. Counted with exactly the right pieces too, the picture is weaker, and this is the count to go by:

| Add-on | Arm straight (305) | Arm after ≤2 | Leg straight (367) | Leg after ≤2 | Silently wrong arm / leg |
|---|---|---|---|---|---|
| first round | 161 (53 %) | 195 (64 %) | 203 (55 %) | 232 (63 %) | not counted |
| final | 161 (53 %) | 195 (64 %) | 220 (60 %) | 255 (69 %) | 142 / 111 |

- **By joints and pieces, arm drops did not improve in this round.** The 86 % of arms after corrections in the first table is 64 % when the pieces count. The wooden figure's legs have right joints but leave the hip and knee balls behind.
- Per character, final, straight (arm; leg): dwarf 0/36; 0/32. Wooden 10/34; 33/33. Winter 10/34; 35/35. Witch 34/34; 23/23. Cat mesh 18/34; 35/35. Runner 29/29; 35/35. Horse (legs only) 57/70. Six pieces 36/36; 0/34. Tilted 34/34; 35/35. Busy 0/34; 0/35.
- Whole characters, Spine then every limb, one drop each (`fix/holdout/build_all.py`): 9 of 10 give one armature with all five assets, pieces moved at most 0.0006 mm. The 49-piece figure gets arms and spine only (both thighs refused), largest movement 0.037 mm.

### 📊 Earlier sets on the final code
| Set | Arm straight / after | Leg straight / after |
|---|---|---|
| First round, simple | 135 of 162 / 162 | 162 of 162 (feet included) / 162 |
| First round, hard | 988 of 1090 / 988 | 1090 of 1090 / 1090 |
| First round, new | 206 of 206 / 206 | 281 of 281 / 281 |
| Second check's 21 characters | 671 of 778 / 689 | 663 of 709 / 697 |

The first round's sets give the same counts as before the fixes (72 refused, all on the one-picture figure). The second check's 21 characters give the same counts as with its patch alone: silently wrong 107 arm and 46 leg (first-round, as it measured: 239 and 124).

### ✅ Re-run on the final code
- Real windows with simulated events, OpenGL and Vulkan: the first round's scenarios 74 of 74 and the new ones with the header check 50 of 50 on each. All 24 start lines of `TRY_ME.md` open and report ready. The test window logs show no error or traceback (the 3D comparison logs list the errors of the previous add-on).
- Headless: build of 23 characters (other pieces moved 0.000 mm), parents, guards (register twice: 60 classes, 24 properties, nothing left), planes, timing.
- 3D: 37 result files and 4 references identical to the previous add-on's, 0 missing. 7290 cursor rays on five 3D files: every drop that found a limb before is identical; 1647 differ, each an error before and a refusal now.
- Plain Blender 5.4 shows 7 posed files at the same points (0.00000 mm).
- Bone visibility: bones, constraints, collections and posed matrices equal to the build before the fix; the only difference is the hide drivers. They travel into a saved armature asset without errors.
- Header with the add-on never on, on and off, and on and off twice more: pixel identical in Object, Edit and Pose Mode, OpenGL and Vulkan.

### 🧩 How the fixes work
- `build.py`: a driver on each control bone's hide flag reads the limb's IK property (26 drivers for two arms and two legs). The shared FK and IK collections cannot hide one limb's chain, because a bone shows when any of its collections does. An FK and an IK collection inside each limb's own collection, with one driver each, would also do it and was tried in the third check: it works, but changes the collection layout, so it is left for a later round. Side effect of the drivers: hiding one of those controls with H comes undone at the next update; hiding by collection still works. Rigs built earlier are not changed.
- `flat_chain.py`: a horizontal torso (width to height 1.45 or more) is four-legged, unless a piece that touches it sits above its middle (a head: a broad upright body, added after the third check); `head_of` takes what reaches past the neck end and what lies on it; touching characters are split at their torsos.
- `flat_ui.py`, `drop.py`: a second character gets its own armature; Front and Hind decide the leg names.
- `adjust_ui.py`: handlers leave the adjust mode before a file loads and restore header menus before a save.

### 🔁 Third check, after the fix round (no window, `second_check/RECHECK.md`)
- The hold-out table: 6 of the 10 characters (447 drops) run again with both add-ons, 0 rows differ. The add-on files are older than the hold-out characters.
- Four further characters (knight, dog, child, broad monster): arms 36 of 101 right straight, legs 12 of 163, the same in both add-ons; after corrections all are right. No limb piece was wrong after a drop: in most misses only the shoulder or hip is 5 to 8 % off, and at a 10 % limit every drop passes. Spine 0 of 24 before, 18 of 24 now.
- **Found and fixed after the freeze:** a broad upright body (1.45 times as wide as high, or more) was read as four-legged: head left behind on 6 of 6 spine drops, legs named Front and Hind. With four added lines in `flat_chain.py` it is 6 of 6 right and the legs are Leg.L and Leg.R on the hip sockets; the dog, the hold-out horse and 35 earlier drawings are unchanged. This one change was made after the hold-out characters were drawn; the hold-out table is from before it and was not run again. Live windows were not run again after it either.
- Still open from that check: the broad monster's arms hang from the root, not the chest; a leg hover on the 49-piece figure takes 91 to 99 ms per mouse move; on a library override an unkeyed IK switch goes back to 1 after save and open; trying to open an unreadable file ends the adjust mode.
- 3D: 41 of 41 result files identical on the final add-on (`second_check/recheck/reg3d_final_results/`). Bone matrices with the hide drivers equal the first-round add-on's over 9 random poses.

### ⚠️ Not checked
- Real artwork. All characters are drawn by script.
- A raised hand beside the head could be taken by the spine; an upright torso at least 1.45 times as wide as high would be read as four-legged. Both inferred from the rules.
- Why the thighs of the 49-piece figure count as body and why the mesh head is not taken (the many small pieces and the 4 cm gap are the likely reasons).
- Buttons and other details lying on the torso are not taken by the spine; no measure of how they look when posed.
- Grease Pencil, translations, the manual.

