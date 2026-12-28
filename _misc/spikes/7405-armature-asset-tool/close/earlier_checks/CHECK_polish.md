# 🔎 Second check: the polish of the two rig tools (#7405)

## ✅ Verdict

**Ready with the patch** (`code_patch/7405d_review2.diff`). The polish does what was asked in most points, and nothing older broke. The most serious fault was found by hand while this check ran: **a built leg whose bend is changed came out twisted**. It is reproduced, understood and patched (next section). Three more things were not right and are patched: the guide's buttons moved with the words, they did not look like the header's buttons, and a mirrored limb on a model beside the middle was thrown out of its limb by the first handle move. One thing to settle before anything is published: the 3D body in the pictures is an in-house base mesh, not a script-made one.

## 🦵 Changing the bend of a built leg (found by hand during this check)

**What you saw.** Build a leg, bend it to look, go back, change the bend, Build again: the leg came out twisted, the skin too. It was reproduced, had three causes and a fourth fault beside them, and all are patched. Changing the bend now gives the same bones as a leg built that way at once.

| | Cause | Patch |
|---|---|---|
| 1 | **The old pose was still on the leg while Build looked for the knee's direction.** Build turns the knee until the leg lies on its rest bones. With a lifted foot it found a wrong angle and kept it, so clearing the pose did not help either. Flat pieces also kept the pose for good | Build works on the armature at rest (`restore.at_rest`): poses, action and outside constraints are set aside, then put back |
| 2 | **Flip Bend moved the ankle too.** It mirrored knee and ankle across the line from the hip to the *toe*: the knee went 105 mm, the ankle 272 mm, out of the foot. This hit waiting assets as well | Only the knee or elbow changes sides, across the line to the ankle or wrist, as the pink arrow shows |
| 3 | **With X-Axis Mirror on, the two sides turned each other over.** Writing the right leg's bones also rolled the left ones, after the left knee was set | X-Axis Mirror is off while Build writes bones |
| 4 | **The skin was a mix** of the old weights and the new: some vertices added up to 1.45. And a waiting leg with a moved knee left the sole of its foot on the floor | The leg keeps its share of each vertex and spreads it again over its bones; the limb that was read at the drop still counts after a handle moved |

**The rule now** (the button says Apply when only built assets were changed): the asset you change starts from its rest pose, and the report says "its pose was cleared". An old pose means nothing on bones that stand and turn differently. Keys stay in the action, other assets and the root bone keep their pose.

Numbers, one leg on the 3D body, foot control lifted before going back (worst of the cases):

| After the second Build (Apply) | Delivered | Patched |
|---|---|---|
| Mesh against its place before the rig | up to 408 mm off | 0.005 mm |
| Bones turned away from rest | up to 180° | 0.0° |
| Knee off its new bend side | 14 to 176° | under 1° |
| Twist along the leg | up to 76° (pair: 56° in the thigh) | under 0.1°; 3° in the lower shin when the knee is moved sideways, the same as built at once |
| Rolls against a leg built that way at once | not equal | equal |
| Weights of a vertex add up to | 0.999 to 1.445 | 1.0 |
| Flat pieces at rest | up to 2 units off | 0.00 |

Tested: Flip Bend, knee sideways, knee backwards, whole leg raised, ends changed by hand; not posed, foot lifted, foot and pole posed; binding on and off, mirror on, another asset waiting, a keyed leg, a foot control held by another object, four flips in a row. `tests/r2_rebend.py`: 90 of 90 (delivered add-on: 41 of 90), `tests/r2_reflat.py`: 4 of 4 (delivered 2 of 4), `tests/r2_rebend_live.py` in a window with Ctrl+Z and redo: 7 of 7 on both backends. The delivered add-on fails there on both: 348 mm off as soon as Pose Mode is entered (pictures `screens/r2_rebend_live_new_opengl_5_second_pose_mode.png` and the same with `code_patched`). Edit Mode always shows the mesh at rest, so the twist only appears when posing starts.

Limits: Flip Root is for waiting assets only, so on a built leg the ends were changed by hand. With the knee moved sideways the skin stretches a little more than built at once (longest edge 1.67 against 1.34 times). Weights painted by hand on the changed limb are still replaced, as before. One leg alone still holds about a fifth of the other foot's inner side, also after a first Build: not touched.

## 🎨 For artists

- **The guide stands still.** One slim row, and Build, Cancel and Remove keep their place while the words change. Only when nothing is waiting any more does the row get shorter, because Build and Cancel leave it.
- **The buttons are buttons.** Same height, corners, colour and dark edge as the buttons in the header, on both graphics backends.
- **Models beside the middle.** The other leg was read correctly at the drop, but jumped up to half a metre away as soon as you moved a handle. Now both sides keep their own place and still follow each other.

## 📋 Point by point

| # | Point | Builder says | My result | How |
|---|---|---|---|---|
| 1 | Slim guide, one row | done; buttons move, up to 910 px wide | **Partly, patched.** One row and slim, but Build stood at x 602, 604 or 631, Cancel at 677 to 696, Remove at 768 or 770 depending on the words, and the guide had 4 places in 96 redraws while sidebar and tool shelf opened. Patched: 579, 654, 745 while an asset waits, whatever the words and the side panels, about 575 to 600 px in a 1080 px view, 28 px high. With nothing waiting only Remove is left, in a shorter strip, about 26 px further left | Button rectangles read in a window over 12 region changes and three states of the words |
| 1 | Second line | a hint when needed | Patched: only a question or a warning; the row under it does not move | Same window, pictures looked at |
| 2 | Real buttons | theme colours, done | **Partly, patched.** Body colour, height at 1.0, hover, press, release and drag-off were right. Corners were twice as round (8 instead of 4 px), the edge washed out (value 70 instead of 37; on OpenGL practically gone), one pixel too low at scale 1.25 | Pixels against the Build button of the tool settings in the same screenshot, scales 1.0 and 1.25, both backends. Patched edge: 42 |
| 3 | Pyramid arrow | done | **Done.** Face on four tones and the tip read; smoothing off gives hard edges. From behind it is a plain square. Faint dashed diagonals on OpenGL patched | Pictures face on, slanted, from the side and behind, smoothing on and off, both backends, enlarged |
| 4 | Flips reachable, sidebar properties only | done | Done | Menu, tool shelf and sidebar sets |
| 5 | Handles and drops under the guide, only buttons click | done | Done | Window set with a drop and a drag through the strip |
| 6 | Redraw cost | about 2 times the start | About 1.9 times (OpenGL) and 2.3 times (Vulkan) the start; the patch costs nothing measurable in this test. One doubt is left, see Open | See Timings |
| 7 | Narrow views | shortened in order | Done, order simplified (what comes next, name, then words cut with "…", in full on hover) | Two views side by side, 1.0 and 1.25 |
| 8 | Numbered names | done | Done | Data checks |
| 9 | Mirror beside the middle | fitted, "0 mm" | **Partly, patched.** The drop is right. The first handle move put the twin's joint 100 mm off at 5 cm beside, 300 mm at 15 cm, 559 mm at 30 cm; built at 30 cm, the left foot control moved 49 % of the right lower leg. Also with a spine's sockets, and after save and reopen | 34 data checks, both sides, arm, leg and spine, then Build and pose: delivered 23 of 34, patched 34 of 34 |
| 10 | Records | corrected | Partly, see Corrected claims | Read against my measurements |
| 11 | Wizard mark is not a button | done | Done, clicks go through it | Window set and pictures |
| 12 | Four stock icons | done | Done. Tweak uses the tool shelf's own cached picture; right at 1.0 and 1.25, on both backends at 1.0; it does not appear in the guide | Pictures |

## 🐞 Findings, by weight

1. **High, patched: the twin leaves its limb** when a handle moves beside the middle (`mirror.py`). Every fitted pair now keeps, per joint, its distance from the exact mirror image and adds it on each move.
2. **Medium, patched: buttons move with the words** (`overlay.py` `compose`, `hint.py`). With buttons the width comes from the view and the longest captions only. Less and More Bends stand before Back, so Back, Next and Skip stay put.
3. **Medium, patched: button look.** The interface draws half the theme's roundness and its edge inside the button. The edge is now a filled shape under the body, because a line this thin nearly vanishes on OpenGL. `unit()` rounded 22.5 down (Python) where the program rounds up.
4. **Low, patched:** seams in the tooltip and on the arrow (OpenGL); the words "green" for a theme colour (one shipped theme makes it orange); a socket sentence so long that it was always cut.
5. **Low, open:** the lit line above the guide is translucent and shows faint seams on OpenGL when enlarged.

### Fills drawn three times on OpenGL
Sound, with one limit. It applies to opaque fills only, so nothing gets denser: translucent header colours are mixed into an opaque colour first. No artefact in 4 other themes (two light, one dark, one for print) on either backend. Cost: see Timings. It must be kept in mind for every new shape: whatever is not opaque or does not go through `fan` shows seams.

### The 8 errors in the flat check
Not the mesh variant. They come from the **Grease Pencil** test file: the drop refuses it ("come in a later round") and the test script went on with the refused reading (5 times), or looked for the spine it never got (3 times). The drop operator stops at the refusal, so an artist cannot reach it. No change to the add-on. Picture and mesh files: all 16 runs clean.

### Changed test expectations
- `t_tool` (beside the middle) and `live_depth` (drag starts on a button): legitimate, the behaviour was asked for.
- `live_guide` and `my_more`: **bent to the moving guide** ("one place" became "one place per state", "bottom middle" became "or against the sidebar"). With the patch the strict wording holds again as long as the same buttons are shown: my own check demands one place over all words and side panels and passes. A different set of buttons still gives a different width.

## 📝 Ready to file as a task: gizmos drawn twice

> **Fix: 3D View and other editors - 2D gizmos are drawn twice per redraw**
>
> **What.** Bforartists draws 2D gizmos in two passes, one for tools and one for interface parts, so that each group shows in exactly one. The test for the tools pass is true for every 2D group, so navigation gizmos, node editor gizmos and all add-on gizmos are drawn in both.
>
> **Seen as.** Half transparent backdrops come out denser than the theme says, and every such gizmo costs double.
>
> **Where.** `wm_gizmogroup_is_visible_in_drawstep` in `wm_gizmo_group.cc`, case `2D_TOOLS`: `(flag & 3D) == 0 || (flag & 2D_TOOL) != 0`. The second half can never matter. `WM_gizmomap_drawstep_from_gizmo_group` in `wm_gizmo_map.cc` has the same slip: every 2D group maps to the tools step.
>
> **Since.** Commit ebc16992b7d, 2026-09-28 (#6780, PR #6813). Before it, groups flagged as interface drew once and unflagged ones not at all. Upstream has a single 2D step and is not affected.
>
> **Fix.** `return (flag & 2D_TOOL) != 0;`. Not alone: the sequencer preview (`sequencer_preview_draw.cc`) and timeline (`sequencer_timeline_draw.cc`) call only the tools pass, so their navigation and blade gizmos would vanish. Add the interface pass there, and map unflagged groups to the interface step. The node editor calls the tools pass twice (`node_draw.cc`), one of the two should go.

Read from the source and its history; the add-on's own double draw was measured by the round, that of the stock gizmos was not measured.

## ✏️ Corrected claims (for `SPLIT.md` and `TRY_ME.md`)

- "Its width differs ...", "up to 910 px", "the buttons move when the words change length", "stands against the sidebar", "it is wider than half the view": gone with the patch.
- "A later handle edit mirrors exactly": it keeps the difference of the fitted pair. "The other limb 0 mm off" was true for the drop only.
- "Gives up what comes next (second line)": the second line is for questions and warnings.
- "A flat check ... stops with an error on the mesh variant": the Grease Pencil file, see above. The same answers the "not checked" line on Grease Pencil: such a drop is refused.
- "The make tool's words say green": fixed. `TRY_ME.md` still says "green handles" in its first row.
- "A light theme" can leave "Not checked": looked at, readable.
- Causes of points 3 and 13: they hold in the first check's own sets, run again.
- `TRY_ME.md` has local paths in its start lines and names a private test subject by code. Fine as a local page, not to be published as it is.

## 🖼️ Pictures
Looked at all 427 pictures made in this round (as contact sheets). No characters from others. **But the 3D body is the in-house "BIPED Light" base mesh, not script-made**, its licence note says "to confirm", and its name shows in the Outliner. Until that is settled, do not publish any picture with the 3D body. Free to use: the flat characters (`fl_*`, `my_flatlive_*`), the empty scenes (`hdr_*`, `*_add_menu_armature` without the body) and `r_captured_picture`.

## 📊 Counts and timings (with the patch)

| | Result |
|---|---|
| Data checks | 103 of 103 in 9 sets, `t_split` 19 of 19, `t_polish` 17 of 17 |
| New for this check | bend of a built leg 90 of 90, flat 4 of 4, mirror beside the middle 34 of 34 (delivered: 41, 2, 23) |
| Files built before and after | 41 of 41 rig files and 5 of 5 flat files equal to both earlier rounds; 21 rigs, 1080 matrices equal |
| In a window | Vulkan 237 of 237, OpenGL 236 of 237 in 17 sets; the miss is a redraw time limit, see Open. Guide 11 of 11, second limb 29 of 29, leg bend 7 of 7 on both. View 14 of 14 on both, flat 3 and several views 16 on Vulkan, these three run before the leg fix was complete |
| Launcher | 6 subjects, both backends: 12 of 12 start without an error |
| Opened in plain Blender 5.4 | 21 files, posed, 0.00 mm difference (built with the final patch) |

One leg waiting, 40 forced redraws, tool on and off in turn 10 times, smallest value. The machine was in use, so differences under about 1 ms say nothing.

| ms per redraw, tool on (off) | Start of the round | Before the polish pass | Delivered | Patched |
|---|---|---|---|---|
| Vulkan | 2.5 (1.4) | 7.5 (1.4) | 6.2 (1.8) | 5.9 to 7.0 (1.7 to 2.5) |
| OpenGL | 3.8 (1.6) | 9.7 (2.0) | 6.7 (1.9) | 7.1 to 8.1 (1.8 to 3.2) |

Fills drawn once instead of three times on OpenGL: 6.6 and 7.7 against 7.1 and 8.1, so about 0.4 ms, which is within the noise.

## 🔓 Open
- At scale 1.25 with tool shelf and sidebar open in a 1080 px view the captions go and the buttons are icons with tooltips.
- Redraw cost stays above the start of the round.
- **Occasional slow redraws on OpenGL, not explained.** In the set `live_r` (a built asset being changed, with screen sync) 3 of 8 runs of the patched add-on were slow (81, 65 and 37 ms, two of them over the limit of 50), none of 7 of the delivered one was above 27 ms; the usual value is 17 to 21 ms for both. The direct measurement above shows no difference, and the machine was in use, but the patch is not cleared of it.
- Applying a changed built asset stays in Edit Mode; only a Build of new assets ends in Pose Mode. That is the round's choice and it was kept, but hands-on testing may expect to land in Pose Mode both times.
- When nothing is waiting the guide is shorter and Remove shifts about 26 px.
- Shortcut and Python lines are missing in the guide's tooltips.

## ❔ Not checked
- A real hand at a real mouse; two windows; high-density screens (pixel size 2).
- The cost and double draw of the stock gizmos.
- The painted cutout subject (its input file is not there).
- The Tweak icon at 1.25 on OpenGL.
