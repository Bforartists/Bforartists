# Flat rigs, round 1: armature assets on image cutouts and mesh cutouts (#7394)

## Overview

Drag an Arm, Leg or Spine onto a flat cutout character and it is now read by what the artist sees (the visible pixels and outlines of the pieces), not by thickness. The pieces of the limb are shown as coloured areas, a click puts a piece in or out, and Build attaches them to one armature per character. Parents are replaced only after asking, and one Ctrl+Z gives everything back. On the test characters nearly every drop is right without a correction; the misses are mostly a shoulder whose pivot lies inside the body, which only a handle drag can place. All test characters were made by script, and the reading rules were tuned while looking at them, so these numbers say how well the rules fit these drawings, not real artwork.

**After a second check and a fix round:** that is what happened. The first numbers showed fit to the first round's own drawings. On 21 new characters the same add-on got 68 % of arm drops and 63 % of leg drops right straight away. With the second check's patch and the fix round, and on ten further characters drawn after the code was frozen, it is 56 % of arm drops and 69 % of leg drops, and many of the others are wrong without a question. See [the numbers side by side](#numbers-side-by-side) and `fix/FIX_ROUND.md`.

## Artist level

### 🖱️ What you do
Drag from the shelf, see coloured areas, release, check, Build. In the adjust mode: click a piece (in or out), Shift+click (next segment), drag a handle (move a joint), F (swap the root end).

### ✅ What works
- Limbs in several pieces, with sleeve, cuff, glove and shoe; feet and hands are the end segment.
- Side views: near and far limbs are told apart by depth and are not joined to each other; a hand over a thigh does not start a leg.
- One mesh whose loose parts are the pieces; soft edges and a faint wash; tilted, scaled, parented characters.
- Posing a limb moves only its pieces.

### ❓ When it asks or refuses
- One drawing for a whole limb with no clear bend: **Only one piece here: click where it bends** (or where the hand starts). Build waits.
- The whole character in one picture: refused, cut the limb into pieces.
- Drop on the body or beside the character: one line says what to do. There is no 3D guess on a flat character.
- Grease Pencil: refused with one line (a later round).

### ⚠️ What does not work yet
- A shoulder pivot drawn inside the torso, with the arm picture starting further out, is placed at the start of the picture (about 54 mm off on a 1.7 m character). A click on a piece does not fix it; drag the handle.
- A small piece can lie under a joint handle: the click then goes to the handle. Click another part of the piece.
- The handle of a joint that is still asked for looks like a proposed one.
- When a piece is moved to another segment the header counts can name one piece in two segments.
- With **Keep**, the pieces that keep their parent do not follow the new bones at all (the question now says so).
- On new characters: thick short limbs, a bent leg drawn as one piece, winter sleeves and scarf, round joint pieces, many small pieces (see below).

### 🧭 To decide
1. Every flat drop opens the adjust mode, also a clean one. Should a clean case build at once?
2. **Keep** leaves those pieces unattached, and the question says so. No Child Of constraint is added.
3. A limb drawn as one piece is subdivided on a copy of its mesh when built, so it can bend (the original mesh is kept). Acceptable?
4. The Grease Pencil reading of the earlier trial was not carried into the add-on. Carry it in the next round?

## Technical

### Numbers side by side
Good drops straight after the drop. "Silent" is wrong with no question.

| Characters | Add-on | Arm | Leg | Silent arm / leg |
|---|---|---|---|---|
| First round's own sets, simple + hard + new | first round | 1329 of 1458 (91 %) | 1533 of 1533 | not counted |
| First round's own sets | after the fix round | the same counts | the same counts | not counted |
| Second check's 21 characters | first round | 527 of 778 (68 %) | 450 of 709 (63 %) | 239 / 124 |
| Second check's 21 characters | its patch | 671 of 778 (86 %) | 663 of 709 (94 %) | 107 / 46 |
| Second check's 21 characters | after the fix round | 671 of 778 (86 %) | 663 of 709 (94 %) | 107 / 46 |
| Ten hold-out characters | first round | 161 of 305 (53 %) | 236 of 367 (64 %) | 110 / 78 |
| Ten hold-out characters | after the fix round | 171 of 305 (56 %) | 253 of 367 (69 %) | 132 / 78 |

The first numbers showed fit to the first round's own drawings. These counts judge joints only: counted with exactly the right pieces too, the ten hold-out characters give arm 161 of 305 before and after the fix round (no gain), and leg 203 then 220 of 367. A third check ran 6 of the 10 hold-out characters again (0 rows differ) and found one more fault, fixed afterwards: a broad upright body was read as four-legged. The second check's patch was made while looking at its 21 characters, so its 86 % and 94 % are fit to those drawings; the ten hold-out characters are the figure to go by. The full table with corrections, questions, refusals and the spine is in `fix/FIX_ROUND.md`. The sections from F1 on are the first round's measurements unless they say otherwise.

### Method
Bforartists build, headless (`--factory-startup`, no GPU) and real windows with simulated mouse events (OpenGL and Vulkan, one window at a time). Errors are joint distances in the character's plane, in mm on a 1.7 m character. A drop is **good** when every joint is within 5 % of the limb length and nothing is still asked for. The "ideal user" tries every single click (piece in or out, next segment, flip, place an asked joint) and takes the one that helps most, at most 2; it does not drag handles.

Sets: **simple** (11 files of the study: image and mesh, bent, one piece, margin, hand over thigh, gap; drops at the middle of each segment, also 2 cm aside), **hard** (31 image cases; drops at 30, 50 and 70 % of each segment, also 2 cm aside), **new** (8 files: clothing layers, side walk cycle, three-quarter view, one mesh, one picture, quadruped, watercolour, tilted and parented). The study's 13 Grease Pencil cases are left out. Points covered by another limb or the body are left out.

### F1, F2: good drops (measured)

| Set | Arm straight | Arm after clicks | Leg straight | Leg after | Feet straight | Feet after |
|---|---|---|---|---|---|---|
| simple | 135 of 162 | 162 | 108 of 108 | 108 | 54 of 54 | 54 |
| hard | 988 of 1090 | 988 | 718 of 718 | 718 | 372 of 372 | 372 |
| new (one picture left out of the count of 7 files) | 206 of 206 | 206 | 185 of 185 | 185 | 96 of 96 | 96 |

- Refused: 72 drops, all on the one-picture character (36 arm, 36 leg), which is the intended answer.
- Clicks used: hard set 2168 drops none, 12 one click. The 27 simple arm drops that needed help are the one-piece arm (asks for the wrist, 9 + 9 drops) and the forearm with a 3 cm gap (9).
- The 102 hard arm drops that stay wrong are the shoulder pivot cases (`pivot_shoulder`, `pivot_both`, `image_harder`), 50 to 54 mm.
- Feet (dropped on the foot): median worst joint error 6.3 to 6.5 mm. The earlier study had 36 of 78 foot drops wrong at 408 mm; its drop points are not the same as here, so the two counts are not directly comparable.
- Side views (side, image_hard, image_harder, side_walk, quadruped): all leg drops good; the only misses are the arm shoulder pivot of `image_harder`.

Worst joint error per file against the earlier trial (simple set, straight after the drop, mm): equal within 0.5 mm except: hand over thigh, leg 741 → 6.6; one-piece arm 33 → 100 (image) and 29.5 → 99 (mesh), where the trial placed the wrist by proportion and this round asks instead (the 100 mm is the handle shown while it waits; after one click about 13 mm).

### F3: nothing else is pulled along
23 characters, every arm and leg built and posed (FK bones of the limb turned 35 degrees): largest movement of anything outside the limb 0.000 mm, every piece of the limb moved. Building moves nothing at rest (under 0.001 mm; a one-piece limb gets more vertices and was compared by its outline box in the parent test).

### F4: parents
7 characters, spine and four limbs (quadruped: four legs), Replace and Keep: asked where pieces had a parent (12 limb pieces each on the three parented characters); Keep kept all 12. Remove Last Armature Asset: 0.0 mm and no change of parent, parent type, parent bone, inverse, mesh data, groups or modifiers. One Ctrl+Z after Build restores parents and places (live, Replace and Keep).

### F5: one armature
Spine plus four limbs give one armature; arms hang from the shoulder sockets and legs from the hip sockets. The 7 posed files opened in plain Blender 5.4 without the add-on show the same points (0.00000 mm). In the first round the quadruped had no spine. After the fix round a Spine on a horizontal body gives it one, with front legs on its shoulder end and hind legs on its hip end.

### Planes
5 characters, arms and legs (10 limbs): deform joints off one plane 0.000 mm, bend axis off the plane normal 0.000 degrees, IK pole off the plane at most 0.001 mm, moving the IK control in the plane moves nothing out of it (at most 0.001 mm).

### F6: 3D unchanged
- Earlier 3D test cases run on the previous add-on and on this one: 37 result files identical, 0 different.
- A grid of 7290 cursor rays on five 3D files: without a floor or backdrop, 0 different. With them, no drop that found a limb before is different. 1647 rays over a bare floor or wall differ: the previous round **raises an error there** (`ValueError: zero-size array`, in the mesh reading); now the plane is read as a flat piece and refused with one line. The line can be odd for a wall ("only a short piece here…").

### F7: live windows
74 of 74 checks on OpenGL and 74 of 74 on Vulkan, run again after the fix round; the fix round's own scenarios and the header check add 50 of 50 on each. Covered: Add menu and shelf by clicks; drop arm and leg on image, mesh and side view characters; clicks, Shift+click, Ctrl+Z in the adjust mode; dragging a joint and F to swap the root end; Build, one Ctrl+Z, redo; posing; the parent question; refusal on the body and on one picture; the one-piece question.

### Hover cost
| Picture size (longer side) | First move, headless | First move, window (GL / VK) | Each further move |
|---|---|---|---|
| 512 px | 64 to 81 ms | about 53 ms | 1.6 to 2 ms |
| 1024 px | 178 to 276 ms | about 120 to 130 ms | 1.6 to 2 ms |
| 2048 px | 632 to 782 ms | about 430 to 475 ms | 1.6 to 2 ms |

The character has 14 pictures. The first move is spent again at every new drag. Drawing the areas takes under 0.5 ms (median). In the window every simulated move was redrawn (about 41 to 45 moves per second were sent; that is the test's rate, not a ceiling).

### F8
Register and unregister twice: 60 classes and 24 window properties come and go, nothing left. The interface script hunks are those of the previous round, unchanged. No errors or tracebacks in the final live logs.

### Changes to behaviour
- A drop on a flat character opens the adjust mode (a 3D drop is as before).
- A flat character never falls back to the 3D guess or the default shape.
- A bare plane under the cursor no longer raises an error.
- New keys while adjusting a flat limb: click, Shift+click, F.

### Code
Four new files in the add-on (`flat.py`, `flat_chain.py`, `flat_attach.py`, `flat_ui.py`, about 1800 lines); hooks in the existing files are marked `# BFA #7394` (`drop.py` +35 −3, `adjust.py` +41 −1, `adjust_ui.py` +101 −8, `__init__.py` +2 −1). No change to the part contract version, no C++, no new interface script hunk.

### Not checked
- Real artwork: all characters are generated, and the rules were adjusted against the hard set.
- Grease Pencil and line art (not this round); textured meshes with painted outlines.
- Re-opening the adjust mode on a built flat limb, and Save Armature Asset from one.
- The spine on a flat character was built by mouse in the fix round; its joints have no measured error.
- Perspective views and views far from the front of the character.
- Large characters (more than 120 loose parts, or meshes over 20,000 vertices).
- Ctrl+Z after posing. (Save and reload in the middle of the adjust mode was checked in the fix round.)
- Translations of the new texts; the manual.
