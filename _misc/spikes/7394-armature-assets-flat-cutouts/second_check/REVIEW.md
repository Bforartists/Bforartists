# Second check: flat rigs, round 1 (#7394)

## 1. Verdict

**Ready for hands-on with warnings, and with the patched copy (`code_patched`), not with the first round's add-on.**

The core holds: one armature per character, parents given back exactly, 3D drops unchanged. "Nearly every drop is right without a correction" does not hold on characters the build round had not seen: **527 of 778 arm drops (68 %) and 450 of 709 leg drops (63 %)** were right straight away. With the patch it is **671 of 778 (86 %) and 663 of 709 (94 %)**, on the same characters, most of which the patch was tuned on (see 6).

An artist meets these in the first minutes:

| What happens | First round | Patched |
|---|---|---|
| A click on a small hand does not take it out, it moves the wrist joint | yes | fixed |
| Characters with many small pieces (eyes, buttons, fingers): limbs refused as "this is the body" | yes | fixed |
| Spine dropped on a character in front of a background: the background becomes the torso | yes | fixed |
| "Elbow" and "Wrist" labels overlap, at a small size they change places | yes | fixed |
| After posing, a grey bone chain stays at the old arm line | yes | **open** |
| Spine: the head, face and hair stay behind when the torso bends | yes, 8 of 10 characters | **open** |

"Right" = every joint within 5 % of the limb length and nothing left to answer. "Silently wrong" = not right, and nothing was asked.

## 2. Holds (measured again)

- **Drop counts on the build round's own characters**, same numbers: simple arm 135 → 162 of 162 after two clicks, leg 108/108, feet 54/54; hard arm 988/1090, leg 718/718; new arm 206/206, leg 185/185 of the drops that should be accepted, 72 intended refusals.
- **The 102 shoulder misses** are one kind (pivot inside the torso). On an own character, by mouse, both graphics backends: shoulder 73.2 mm off, one drag → 3.2 mm, all joints within 5 %.
- **3D untouched:** 7290 cursor rays on five 3D files. All 1556 that find a limb are identical to the previous round. 1647 differ, all of them an error before and a refusal now. The earlier 37 result files were not run again.
- **One armature per character:** 9 of 10 own characters. Arms hang from the shoulder sockets, legs from the hip sockets. Posing one limb moves other pieces 0.000 mm.
- **Parents:** none, chain, empty, bone, animated, scaled, delta: Build moves nothing, Remove Last Armature Asset gives everything back, shear 1e-6 at most.
- **Subdivided copy:** 4 → 1764 vertices, the original mesh is kept with a fake user. After removal the names, users and vertex counts are as before and no mesh is left over. Folded area at a 69 degree bend: 3.2 % (one piece), 0.8 % (two pieces).
- **Plain Blender** shows ten posed characters 0 mm apart (positions compared in single precision).
- **Adjust again** from Object, Pose and Armature Edit Mode: elbow moves, pieces stay (0.001 mm), parents stay, posing works.
- **Artist's path by mouse, both backends:** drag, Shift+click, handle drag, F, Esc, Enter, one Ctrl+Z, redo, second limb in the same armature. All pass except the click on the hand (4.1).
- **Header with the add-on off** is pixel-identical in Object, Edit and Pose Mode on both backends, also after on and off. Compared against the unchanged script loaded the same way.
- **Registering twice:** 61 classes on, 0 left after off.
- **Speed, first hover / later moves (median), no window:** 512 px 47 / 2.8 ms, 1024 px 107 / 2.8, 2048 px 382 / 2.8, **4096 px 1416 / 2.9**. In a window at 4096 px: 1420 ms OpenGL, 1734 ms Vulkan, then under 3 ms.
- **All 24 start lines of TRY_ME** (12 characters, two backends) open and report ready. Run from a copy of the folder.

## 3. Changes: claims that are wrong or overstated

| Claim | Measured |
|---|---|
| "On the test characters nearly every drop is right without a correction" | True on those characters. On 21 new ones 68 % (arm) and 63 % (leg). 239 arm and 124 leg drops were silently wrong. |
| "A flat character never falls back to the 3D guess" | Seen 75 degrees from the side it does. Patched to a refusal. |
| Attaching never moves anything at rest | A piece with a Child Of constraint whose target has moved jumps **72.8 mm** at Build, without a question. Patched: asked, 0 mm. |
| Known fault "a small piece under a handle gets the handle's click" | Worse than stated: at a character height of 430 px no place on the hand was clickable, and three clicks moved the wrist joint **123 mm**. |
| NATIVE_NEEDS 34: a script handle cannot pass a click on | It can: the patch does it. |

## 4. Defects

### Fixed in the patch
1. **Click on a small piece moves a joint.** See above.
2. **Limbs refused on detailed characters.** Many small pieces make the arm look like "the body". A character with 60 pieces refused the arm; one with a face and buttons refused the thigh.
3. **Background taken as the torso** at every size tried (3 to 60 m). Beyond 20 m limbs suffer too: at 60 m every limb is refused. Two characters in front of one background shared one armature.
4. **Round pieces at the joints** (robot, doll) counted as a segment: 0 of 138 drops right on those two characters, now 138 of 138.
5. **Feet not joined** when the shin is much thinner than the foot.
6. **Mirror modifier:** both sides were weighted to one arm, and Build raised an error on the mirrored side. Now refused with what to do.
7. **Linked characters** built as if editable; the result would be lost on reload. Now asks for a library override.
8. **Side names:** a character 5 m from the centre got Arm.L and Arm.L.001. Now Arm.L and Arm.R.
9. **New File while adjusting** left the ghost of the old character on screen.
10. **Asked-for joint looked like a proposed one.** Now an empty ring and a question mark.
11. **Fake user** of the original mesh was lost after removal.

### Open
1. **The leftover bone chain.** In `fi_opengl_12_posed.png` it is the FK control chain (`fk_upper_arm`, `fk_forearm`, `fk_hand`). The limb is built with IK on, so it moved 0.000 m while the IK hand moved 0.206 m. Visible after Build: Controls, FK, IK and the limb's own collections; hidden: Mechanism, Deform. An artist will read it as broken. It comes from the 3D rounds. Proposal: show only the chain that is in use.
2. **The spine takes the head on 2 of 10 characters.** Otherwise head, hair, face and buttons stay behind. Proposal: take what lies on the torso and head along, or say in the header what is left out.
3. **Quadruped:** the four legs are tied only to one root bone. Moving it moved all legs 0.212 m and the body and head 0, so the animal comes apart. Front and hind leg are called Leg.L and Leg.L.001.
4. **Two characters that touch** share one armature, and the second spine raises an error at Build ("this rig already has a spine").
5. **Loose things beside the arm** (hair lock, scarf) can be taken as the upper arm. Separately drawn fingers are left out. No question is asked.
6. **Keep** leaves every piece unattached: 0 mm when posed.
7. **Small pieces in one shared picture:** 15 of 30 objects of one character were not read.
8. **Reopening a file saved while adjusting** (same object names) stays in the adjust mode.
9. **Odd wording** on a bare floor: "only a short piece here, with nothing joined to it".
10. **Far shoulder socket in a side view** 21 % off; others mostly under 4 %, some 8 to 12 %.

### Labels and header, checked at 1300 x 800
- UI scale 1.0 and 1.25, character 430 px high: "Elbow" and "Wrist" overlap. At 1.25 and 250 px high **"Wrist" stands above "Elbow"**, so the names mislead. With the patch all are readable and in order.
- The adjust block in the tool settings bar was complete and readable at both scales, with the sidebar open and closed. The cut at the left did not appear here. Narrower views were not tried.

## 5. Code reading

- Licence lines and comments on why are present. `parts.blend` and the changed interface script are identical to the previous round's.
- No local paths in the add-on.
- Five older files have Windows line endings, unchanged from before. A patch has to respect them.

## 6. Patch

`code_patch/7394_second_check.diff`: six files, 150 lines added, 19 removed. It applies cleanly to the first-round add-on.

| Drops right straight away | First round | Patched |
|---|---|---|
| 16 characters used while patching, arm | 388 / 603 | 496 / 603 |
| same, leg | 366 / 565 | 531 / 565 |
| 5 characters drawn after the drop changes, arm | 139 / 175 | 175 / 175 |
| same, leg | 84 / 144 | 132 / 144 |
| Silently wrong, all 21, arm | 239 | 107 |
| same, leg | 124 | 46 |

- **Read the second set with care.** Those five were drawn by the same hand as the patch, and one of them (a doll with balls at the joints) shows exactly what the patch addresses. Without the doll: arm 139 of 139 both times, leg 84 → 99 of 111. The patch has not been tried on artists' drawings.
- What remains wrong in the arm: 36 shoulder pivots inside the torso, separate fingers, hair, scarf, touching characters.
- No loss on the build round's own sets (same counts) and none on the 7290 3D rays (same as in the first round).
- An earlier version of the patch gave a misleading sentence on a bare floor in 3D scenes; that was found and corrected before the final numbers.
- Cost: with 60 pieces a hover takes 11 ms instead of 3 ms. The 3 ms was for a refusal, so this is not a like-for-like comparison.

## The four design questions

1. **Adjust after every drop, or build at once?** Keep the adjust mode. Building at once would have built 363 of 1487 drops wrong without a word (153 with the patch).
2. **Keep or Child Of?** Keep as it is gives a limb that does nothing. Either offer Child Of, or say before Build that the pieces will not follow. Child Of itself was not built, so this is a judgement and not a measurement.
3. **Subdivided copy?** Acceptable: the original comes back exactly and bends stay clean. The visible object gets a mesh with ".001" in its name.
4. **Grease Pencil reading not ported?** Fine for this round: it is refused with one clear line. How well a port would work was not measured.

## 7. Not checked

- Characters drawn by an artist. All were made by script.
- A shoulder pivot inside the torso: whether an artist notices it. On screen the handle looks plausible.
- Adjusting a one-piece limb again after moving the elbow (whether the weights follow).
- Saving a flat limb as an armature asset, the parent question by mouse, dropping while a view is in camera or perspective.
- The start lines were run from a copy, not from the original folder.
- macOS and Linux; high-resolution displays; views narrower than 1080 px.

## 8. Files

- `code_patch/7394_second_check.diff`, `code_patched/bfa_rigging/`
- `my/`: own characters (`blend/`, `sheets/`), tests, `results/` (first round) and `results_patched/`
- `live/`: window tests, logs, results; `screens/`: pictures (names starting with `P_` are the patched copy)

