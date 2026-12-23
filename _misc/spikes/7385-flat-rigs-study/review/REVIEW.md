# 🔎 Flat rigs study: review

## 1. Verdict

**Ready with warnings: a sound basis for planning, not ready for an artist's own files.** The study's numbers reproduce and its direction holds: read the visible picture, chain the pieces, attach them by chain order. The good numbers depend on the friendly test characters. On 44 harder ones the trial gets the arm right (every joint within 5 % of the limb) in 328 of 558 image drops and 150 of 234 Grease Pencil drops; the leg in 261 of 558 and 124 of 234. A side view, stray pixels, a large overlap, a tilted character or an ordinary ink-and-fill drawing is enough to break it. Small changes, tried here, bring this to 425 / 179 (arm) and 494 / 196 (leg).

These totals count my cases, not real artwork. They say which assumption breaks, not how often artists will meet it.

## 2. ✅ Holds

Method: the study's own tests on a copy of the final code, all exit 0.

| Claim | Study | Here |
|---|---|---|
| 390 finder drops | table C | 0 differences from the stored rows |
| Arm plain / bent / across / one-piece / gap, worst mm | 1.8 / 4.1 / 5.3 / 33.0 / 61 | 1.8 / 4.1 / 5.3 / 33.0 / 61.3 |
| Leg, worst mm; thigh under the hand | 6.1; 741 | 6.1; 741.0 |
| Median drop state | 1.3 ms | 1.4 ms |
| Wrong pick by a plain ray | 11.0 / 14.7 % | 11.0 / 14.7 % |
| Pieces follow their bone; Grease Pencil | 0.003 mm; 0.0 | 0.003 mm; 0.0 |
| Visible stretch, one-piece | 1.27 to 2.06 | 1.27 to 2.06 |
| Posed files in plain Blender | 8 files, 0.0 mm | 8 files, 0.0 mm; my own posed files (27 trial, 28 patched) also 0.0 |
| Before the study: no limb, wrong guesses, Grease Pencil not seen | table B | same (977, 588 to 1758, 98 to 765 mm) |
| Hose, twice as large, before | 2.65 % rest, 2.04 % posed, elbow 14.0° | same, run on `baseline` |
| Hose after | 0.01 / 0.0, elbow 33.4° | same |

**3D drops do not change.** 37 stored result files from the 3D tests are identical. Through the drop's own entry, 7290 cursor rays on 5 characters in 3 views: all 1556 limb finds identical. The 1098 differences are rays on a bare wall, where the old code raised an error and the trial answers "no limb".

**Also passes:** Cancel in adjust changes nothing and leaves no handler. IK keeps pieces in the plane (0.0 mm). A second arm and a leg do not move the first arm. The view may turn up to 44° (2 mm).

## 3. ⚠️ Changes to the findings

### Harder characters
Drop points: three per limb, each also 2 cm aside, left and right (18 per limb). Errors scaled to a 1.7 m character. Arm length about 748 mm. "Good" = every joint within 5 %.

| Assumption broken | Trial arm: good, median mm (% of limb) | With my patch |
|---|---|---|
| None (base) | 18/18, 1.7 (0.2) | same |
| Square ends | 18/18, 1.9 (0.3) | same |
| Irregular ends | 16/18, 4.5 (0.6), 2 not found | same |
| Pivot off-centre at the wrist | 18/18, 22.9 (3.1) | same |
| Pivot off-centre at the shoulder | **0/18, 54.5 (7.3)** | same |
| Overlap barely | 18/18, 1.6 | same |
| **Overlap a lot** | **0/18, 305 (41), worst 701 (94)** | same |
| Soft edge / textured alpha | 18/18, 1.7 / 1.8 | same |
| **Faint wash (45 % alpha)** | **0/18, nothing found** | same |
| **Stray pixels** | **0/18, 752 (100)** | 18/18, 1.7 |
| Scaled, rotated, under empties | 18/18, 1.4 to 1.7 | same |
| **Side view, near arm over the torso** | **0/18, 655 (88)** | 9/18, 217 |
| **Tilted 20° / 30°** | **0/18, no flat reading** | 18/18, 1.7 |
| XY ground plane, YZ plane | 18/18, 1.7 | same |
| 17 cm tall | 18/18, 5.4 | 18/18, 1.6 |
| **5 cm tall** | **0/18, 370 (50)** | 18/18, 1.6 |
| 17 m, 170 m tall | 18/18, 1.3 | same |
| Backdrop, existing rig | 18/18, 1.9 / 1.7 | same |
| **Separate sleeve and cuff** | 6/18, 278 (37) | **0/18**, 278 |
| Stout | arm 18/18; **leg 0/18, 918** | leg 0/18, 1047 |
| Hard image (side view, irregular, dry brush, specks, rotated, empties) | 0/18, 716 (96) | 13/18, 4.9 |
| Harder image (adds pivots, sleeve, feathering) | 0/18, 514 | 0/18, 272 |

| Grease Pencil | Trial arm | With my patch |
|---|---|---|
| Closed, no fill; layer transform; several frames | 18/18, 1.5 to 1.7 | same |
| **Open outline / two contour lines** | **0/18, not seen** | same |
| **Open stroke with a fill** | **0/18, not seen** | 18/18, 1.7 |
| Ink, fill and fold lines | 18/18, 19.6 (2.6) | 17/18, one drop now 614 |
| Lines and fills on two layers | 18/18, 19.6 (2.6) | same |
| **Strokes crossing pieces** | **0/18, 143 (19)** | same |
| Layer already under an empty | 9/18 | 18/18, 1.8 |
| All together | 15/18, 26 (3.5) | 18/18, 30 (4.0) |

**What costs the most:** wrong chaining, not joint placement. When the right pieces are chained, the error is mostly 1 to 6 mm. When they are not, it is half a limb or more. Side view matters most, because it is common and affects arms and legs together: the near and far arm are read as one chain, hand to hand.

### Sentences to correct
- **"All produced a state; leg 6.1 mm."** The test never dropped on a foot. On the study's own 13 files, **36 of 78 foot drops are 408 mm off** (seen from the foot, the thigh counts as the body). Patched: 6.1 mm.
- **"Closed strokes are read as shapes … attached."** Only for one stroke per piece. With ink, fill and folds, only the ink follows and the coloured shape stays behind (seen in a window). With lines and fills on two layers, only the lines follow. Built at a later frame, nothing follows, because the weights go to the first frame.
- **The study's Grease Pencil characters show no fill on screen.** This build stores fills per stroke; the files set only the material's switch. They tested outlines.
- **"The highlight is an area fill … no wire."** True for image and mesh pieces found by the flat finder. On ink-and-fill drawings it is a thin band along the ink. When the flat reading fails (tilt, or a view past 45°), the old highlight draws picture rectangles **with a wire grid** over all 14 pieces.
- **"Depth order stays."** Pieces keep their depth (0.0 mm). I did not measure draw order pixel by pixel.
- **Hose, "not measured" before:** 3.42 % (mesh) and 3.43 % (Grease Pencil) before, 3.15 % after. The fix hardly matters on those targets; its value is on longer limbs.
- **First hover "up to about 200 ms":** 270 ms here. A 3D scene also pays: up to 175 ms on one file (7 ms before), since every mesh is read.
- **Reading alpha:** 1.5 / 6.8 / 28 ms here, against 0.8 / 3.9 / 25 ms.

## 4. 🐞 Defects

### In a window
Five characters in 14 finished runs (8 OpenGL, 6 Vulkan): drag, highlight, Build, Ctrl+Z, redo, pose. No draw handler errors. **One Ctrl+Z restores the scene and redo rebuilds it, in all 14.**

| Character | Trial code | Patched |
|---|---|---|
| Irregular pieces | works | not run |
| Hard image, side view | arm upside down, shoulder at the hand (760 mm) | right arm, 5 mm |
| Ink and fill | outline moves, colour stays | all moves (OpenGL) |
| Hard Grease Pencil, frame 10 | nothing moves (OpenGL) | all moves |
| Tilted 20° | a chain down the body; **the whole character falls apart** when posed | not run in a window |

One more run stopped because the simulated drag did not start; the test now retries. For a few minutes one OpenGL and one Vulkan window were open together.

### Trial code, by weight
1. Near and far limbs chained together in side view.
2. A failed flat reading falls back to the 3D guess, targets all pieces and parents them. It should refuse with a reason.
3. Grease Pencil build leaves strokes behind, and weights the wrong frame.
4. Foot drops, stray pixels, tilted and very small characters (section 3).
5. Build silently replaces an old parent (control empty, old rig bone).
6. **Remove Last Part** does not give old parents back, and leaves the modifier and vertex groups. A one-piece picture stays cut (4 to 1764 vertices). Ctrl+Z is fine.
7. A piece switched off in adjust is attached anyway. With one piece selected, the other pieces are attached too.
8. `F: flip root` is offered and does nothing on flat targets.
9. Each part makes its own armature: two arms and a leg give three rigs. Dropping again on a built arm makes another with nothing attached.
10. Old readings are reused: a moved drawing or posed Grease Pencil arm is not found; an erased picture still is.
11. A Grease Pencil object with an old armature modifier follows both rigs.
12. On the YZ plane both arms are named left. A one-piece arm sharing mesh data with the other arm cuts both.
13. Spine has no flat reading.

### Older, not from this study
Hovering a plain vertical wall raises an error in the limb finder. The trial avoids it for Arm and Leg in straight views. It remains for Spine and in the three-quarter view (822 of my rays).

## 5. 📖 Code reading

- Changes are marked and the reasons given. The part file is untouched, as claimed.
- New operator buttons: none. Panel titles: none changed.
- The attach option rests on chain order, which is right, but takes the pieces from the guess and never asks which are switched on.
- `CELL_MIN` is an absolute 2.5 mm, so small characters are a few cells wide.
- `FINDINGS.md` contains no absolute paths. It is honest about its friendly files and lists most of what broke here as not checked.

## 6. 🩹 Patch

Diff: `code_patch/review.patch`. Full copy: `code_patched/bfa_rigging`. A trial to show what is cheap, not final code.

**Changes:** drop specks under 5 % of the picture; cell size relative to the pieces; the drawing's own plane; near and far limb kept apart when the body lies between them; body width judged from the neighbouring piece; filled open strokes; layer parents; all strokes on a piece follow its bone; the current frame; flip; switched-off pieces; Remove Last Part gives parents, modifiers and groups back.

| | Before | After |
|---|---|---|
| Good drops, image arm / leg (of 558) | 328 / 261 | 425 / 494 |
| Good drops, Grease Pencil arm / leg (of 234) | 150 / 124 | 179 / 196 |
| Foot drops off by 408 mm (study's files) | 36 of 78 | 0 of 78 |
| Study's finder, attach and hose results | | no value changed |
| 3D limb finds | 1556 | same 1556 |

Of the 28 characters built headless, only the sleeve still falls apart after the patch.

**Costs and gaps:** sleeve arms went from 6 to 0 good. One ink-and-fill arm drop got worse. On the hard Grease Pencil character the highlight changed from an area to the ink contour. The median 3D hover rose on two files (0.6 to 1.1 ms, 0.2 to 0.4 ms). Not patched: items 2, 9, 10, 12, 13, the unselected pieces in 7, and restoring a one-piece cut or an old Grease Pencil layer parent.

## 🧭 Recommendation for the round

**Keep the three slices and their order.** Image and mesh share one path and attach is solid. Grease Pencil needs its own work on strokes, fills and frames. Hose and one-piece can wait; the small `refit.py` fix can go in any time.

**Slice 1 must include:**
1. Side view: near and far limbs apart. My depth rule fixes only half the arm drops, so also item 2.
2. **Click pieces in and out of the chain** before Build. Sleeves, stout legs and big overlaps will not be solved by guessing.
3. Movable joints as a normal step. An off-centre pivot cannot be read from the picture.
4. Refuse with a reason instead of the 3D guess when the target is flat.
5. Specks, foot drops, tilted planes, small characters, flip.
6. An alpha threshold that adapts, so faint paint is seen.
7. Respect the selection and switched-off pieces; ask before replacing an old parent; Remove Last Part puts it back.
8. One armature per character.
9. Highlight as an area only, also in the fallback.
10. My harder characters as its test set, plus files drawn by artists.

**Slice 2 must include:** a piece is its fill, ink and details together; fills per stroke; every frame; existing layer parents and armature modifiers; area highlight. Open line art needs a decision: support it, or say clearly that it is not read.

**C++:** nothing in slice 1 needs it. Everything patched here is Python. It would help with picking by alpha or fill, first-hover time in heavy scenes, and real 2D locks on bones.

## 7. ❔ Not checked

- Artwork by an artist, brush textures, animated image sequences.
- Leg, Spine, IK, mesh cutouts and one-piece pictures in a window. Mesh cutouts were tested only with the study's friendly files.
- A tilted character in a window with the patch.
- Draw order after posing, by pixel. In the window pictures it looks right.
- Posing with free rotation from an angled view. The trial has no plane lock, so pieces should leave the plane (inferred).
- A hose dropped on the right arm: whether the curve mirrors.
- Large scenes, macOS and Linux.

## 8. 📁 Files

- `hard/make_hard.py`: the 44 characters, in `hard/blend`. `hard/t_*.py`: finder, build, defects, feet, 3D comparison, plain Blender. `hard/live_hard.py`: window test.
- `results/hard_*.json`, `results/defects.json`: trial code. `*_patched.json`: patched. `logs/compare_finder.txt`: all cases side by side.
- `screens/live/sheet_trial_gl.png`, `sheet_patched_gl.png`, `sheet_vk.png`: drag above, posed below. `screens/sheet`: all characters.
- `code_patch`, `code_patched`: the patch.
- `posed`, `posed_patched`: built and posed files.
