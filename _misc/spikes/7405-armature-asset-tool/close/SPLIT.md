# 🧭 Two tools instead of one: build a rig, or make an asset

## 📄 In one paragraph

The rig prototype had one tool that both built rigs from ready-made pieces and made new pieces, so it was never clear which of the two was happening. There are now **two tools** in Armature Edit Mode, **Build Rig from Assets** and **Make Armature Asset**, each with its own buttons, guide, tool shelf panel and sidebar properties, and the guide at the bottom of the view always says what is being made, where you are and what comes next. The other points of the hands-on round are addressed: both sides mirror, sockets attract and hold a dragged limb, Build ended in Pose Mode (reversed since: see the closing round below), and the guide stays put, on top of everything. A polish round then made the guide a slim single row with real buttons, the bend arrow a flat shaded pyramid, redraws cheaper, mirroring right for a model that stands beside the middle, and fixed two ways in which a second limb could not be added. Changing the bend of an already built leg, which twisted the leg and its skin, now gives the same bones as a leg built that way at once. A **closing round** then settled the rest of the hands-on remarks: **Build stays in Edit Mode** with the Tweak tool, a **Snap** button that Ctrl inverts, both tools in the tool shelf and only in Edit Mode, a Test Drop that leads back to the asset without a trace, tints that show which bones are an asset, a prompt to select bones, a capture that is taken on release, a quiet hint above the guide, and the two tools' own icons.

## 🏁 Closing round

| # | What was wrong | What happens now |
|---|---|---|
| Build | Build moved you to another mode | **Reverses the earlier round:** you stay in Edit Mode, the Tweak tool is picked and the report says what was built. Ctrl+Z goes back to the waiting assets |
| 1 | The hint looked selected | A neutral box with an info icon, just above the guide at its left edge, never over it. The line for a handle and the full help fade the same way |
| 2 | No way past a snap | **Snap** button beside the mirror button, on by default. Ctrl turns it the other way while held; Shift stays fine movement. "To the middle of the mesh" sits under it |
| 3 | Start took every bone when none was selected | Start is greyed until bones are selected; the guide says "Select the bones you want to make an asset of", then "N bones selected · Start" |
| 4 | Test Drop left the wizard for good | The asset is tried on an armature made for the test. **Back to Make Asset** removes it, weights and collections included, and reopens the details. The test also ends on another tool, another armature, a save and on opening a file that still holds one |
| 5 | Capture waited to be confirmed | Taken when the drawn square is let go; Esc or right click during the drag cancels; a click does nothing |
| 6, 8 | Build panel in the sidebar and in other modes | Each tool has a panel on the tool shelf tab **Rig**, "Build Rig" and "Asset", in Armature Edit Mode only. Each shows only what works from there. The sidebar keeps properties of the active tool. Add > Armature keeps its entry |
| 7 | No view of what is an asset | Make Armature Asset tints the bones: saved, unsaved changes, being edited, with a legend, a list in the sidebar and **Edit Asset** emphasised for a selection that is one. Switch under Overlays. Constraint and driver changes are not noticed |
| found | Save Asset on selected bones ended in a Python error; leaving the steps early took joints from outside the selection; a warning counted bones that are not saved | All three fixed |
| found by the independent check | Saving selected bones renamed the source armature; saving again could delete an armature with the old copy's name; "saved" stayed after delete, unmark, roll or unparent; a draft of some bones was written as the whole armature's; a test carried into the next file; many assets slowed redraws (40: 56 ms) | All fixed: the source keeps its name, the old copy is known by its own mark and removed after the new save, the state is true, the draft stays with its bones, the test is cleared, 40 assets take 9 ms in a still view. Also: selection restored after Back, no legend with tints off, hint words level with the icon, Snap tooltip |

## 🎨 For artists: why, what, how

| # | What was wrong | What happens now |
|---|---|---|
| 🔀 split | Building and making looked the same | Two tools. Neither shows the other's words; the tool shelf lists both, the one that is not active showing only the button that picks it and those that work from there |
| 1 | Socket handles did not mirror | The left and right socket of a spine follow each other, and the limbs on them go along |
| 3 | A second limb could not be added | Two causes, both closed. A click on a shelf tile made the next drag count as that click's second half and it was thrown away. "Rig from Assets" after leaving Edit Mode made a second armature that refused every drop; it now goes on with the waiting one |
| 4 | A drop on one side mirrored, the other did not | A limb no longer takes the socket across the body. Beside the armature's middle the other side is now fitted to the model's own limb there, the guide says so, and both sides keep their own place when a handle moves |
| 5, 11, 12, 16 | Guide jumped about, took much room | One row at the bottom middle, a little higher than the header; fades the help in and out; the wizard's mark in its corner; buttons drawn like the header's, with hover, pressed state and tooltip; Build, Cancel and Remove keep their place while the words change and when only Remove is left; always on top; only the buttons take clicks |
| 6 | Smoothing ignored the preferences | Viewport Anti-Aliasing and Smooth Wires Overlay switch it on or off; the number of samples has no effect on these shapes |
| 7 | Flip was hidden | Flip Root, Flip Bend and **Mirror to Other Side** sit beside the mirror button. The sidebar holds properties only |
| 8, 9 | No icons; options in the middle | Tweak and Move Selected have icons; options are in the stock Options popover |
| 10 | Build left you in asset making | Changed again in the closing round: Build and Apply stay in Edit Mode |
| 13 | Flat pieces did not follow | Without a Spine the head and torso pieces have no bone to follow. The guide and the Build report now name them: "Loose: torso, head (drop a Spine)" |
| 14 | Shelf drag did nothing obvious | The shelf stays in Edit Mode under any tool; dragging from it switches to the build tool at once |
| 15 | "Drag to test" showed nothing real | The step is removed (now 4 steps). It only stretched drawn bones, not the rig a drop builds. **Test Drop** in Asset details builds the real thing |
| 17 | Capture picture was its own thing | Drag a square anywhere in the window; it is taken when you let go |
| 18 | Bend arrow invisible face on | A four-sided pyramid with one flat tone per face: from straight ahead the tip and four faces still show |
| 19 | Did it attach to the socket? | Sockets light up as hot zones while dragging, also on a spine that is not built yet. Release near one and the limb starts there; the guide says "attached to Spine: hip L". A limb on a socket that was moved first follows it too |
| 🦵 bend | A built leg whose bend was changed came out twisted, the skin too | Build again gives the same bones as a leg built that way at once; see the next section |
| new | The same limb twice had one name | Numbered: Leg.L, Leg.L.001 |
| new | Handles under the guide could not be picked | They can; only a button keeps its click |

## 🦵 Changing the bend of a built leg

**What was wrong.** Build a leg, pose it to look, go back, change the bend, Apply: the leg came out twisted and the skin with it. Flip Bend also carried the ankle out of the foot.

**What happens now.** Only the knee or elbow changes sides, the ankle or wrist stays. The leg you changed starts again from its rest pose and the report says "its pose was cleared". **The rule: the changed asset's pose is cleared, keys stay** (in the action); other assets and the root bone keep their pose.

**Limits.**

- With the knee moved sideways the skin stretches a little more than on a leg built that way at once: longest edge 1.67 against 1.34 times its rest length.
- Weights painted by hand on the changed limb are replaced.
- Flip Root is for waiting assets only; on a built leg the ends are moved by hand.

**Numbers** (one leg on a 3D body, foot control lifted before going back, worst of the cases):

| After Apply | Before the fix | Now |
|---|---|---|
| Mesh against its place before the rig | up to 408 mm off | 0.005 mm |
| Bones turned away from rest | up to 180° | 0.0° |
| Knee off its new bend side | 14 to 176° | under 1° |
| Twist along the leg | up to 76° | under 0.1°; 3° in the lower shin with the knee moved sideways, as when built at once |
| Weights of a vertex add up to | 0.999 to 1.445 | 1.0 |

## 🗣️ Word list

| Build Rig from Assets | Make Armature Asset |
|---|---|
| rig, asset, drag, drop, waiting | new asset, step, joint |
| handles, socket, attached to | bend, socket, name, picture |
| Build, Apply, Cancel, Remove, Mirror to Other Side | Start, Next, Back, Skip, Save Asset, Save to Library |

## ⚙️ Technical

- **Tools** (`tool.py`): `bfa_rig.asset_tool` and `bfa_rig.make_tool`, one session module. `tool.build_on`, `make_on`, `wizard_on`, `details_on` gate keymaps, drawing, panels and operators.
- **Shelf** (`shelf.py`, `drop.py`): the shelf polls only Edit Mode; the drop operator activates the build tool in `invoke`, before the drag. **Rule for unfinished steps:** the drag switches to the build tool, the wizard's or details' state stays, and their guide says "your steps were kept" on return.
- **Guide** (`overlay.py`, `hint.py`): `compose` fits words and buttons into one row. **Shortening order:** what comes next is said in fewer words; in the guided steps the name goes before it; what comes next is left out; the rig's name goes; state and attachment are cut between words with "…" (in full on hover). **Last step:** where the captions would leave less than 20 text sizes for the words (14 in the guided steps), the buttons become icons, each with its tooltip, and only state and attachment are said; narrower still, no guide. The second small line is only for a question or a warning. While a rig has assets on it the guide keeps the room of Build, Cancel All and Remove, so width, captions or icons and button places are the same whether Build and Cancel show or not; a longer row (Replace, Keep) grows to the left. The body and captions are drawn from the theme's tool button colours; the icons are stock `GIZMO_GT_button_2d` gizmos that take no clicks. The tool's press handler (`editor.py`) owns the button rectangles, so everything else on the strip reaches the view. `heard.py` passes the reports of operators run from a button on to the status bar.
- **Draw order:** handles, strip and icons are gizmos of one group, so the strip lies on top without drawing anything a second time. Bforartists draws a Python gizmo group in both of its 2D gizmo passes (`wm_gizmogroup_is_visible_in_drawstep`), so the group draws in the last pass only. Shapes are collected into one draw and their bands are kept from redraw to redraw.
- **Sockets** (`drop.py`, `adjust.py`): `same_side` refuses a left or right socket across the middle from the cursor or knee; `waiting_sockets` offers a waiting spine's sockets under the bone names they will be built with; `SNAP_PX` (30 px) is the hot zone; `plug_of` is shared by the guide's words and Build.
- **Mirror** (`mirror.py`): `_socket_pair` mirrors `sock_*_L` and `_R` within one asset. Only what is a pair follows as one.
- **Tool after Build** (`tool.file_step`): the undo steps before and after a Build are marked, so that Ctrl+Z picks Build Rig from Assets again and redo picks Tweak.
- **Snap** (`editor.py`): `scene.bfa_rig_snap` xor Ctrl. On: the program's snap settings where its magnet is on, else sockets, joints and the middle of the mesh. So Snap says whether, the magnet says to what and Ctrl inverts; with the magnet off, Ctrl no longer gives the program's own snapping.
- **Tool shelf panels** (`adjust_ui.py`): the panel of the tool that is not active lists its pick button and what works from there (Adjust; Start New Asset and Edit Asset).
- **Test Drop** (`testdrop.py`): a marked armature of its own; an asset of some bones is dropped from a hidden copy of just those. Ending it removes the built assets by Remove's function, puts meshes, parents, modifiers and weights back from a record in the mark, and deletes the armatures. A drop still waiting for its click is cancelled with it. Other selected objects are selected again, and a test noted for reopening is cleared when the file changes (`tool.py`).
- **Asset states** (`states.py`): a record on the armature data (bone names, contract, what was saved). "Unsaved changes" means the bones' places, rolls or parents among the asset's own bones, or the answers, differ from it, or the saved asset is gone or no longer marked. **Changed constraints and drivers are not noticed.** The saved copy of some bones carries the record's uid, so it is found after a rename and no other armature is taken for it. A draft of some bones is recorded for those bones only. Built assets are read from their bone collections.
- **Tint cost** (`overlay.kept`): the tints' shapes are built again only when they, their colours, the scale or the smoothing change; a turning view changes them at every step.
- **Build on a posed rig** (`restore.at_rest`): pose, action, NLA and constraints to other objects are set aside while bones are written and put back after, except the pose of the changed asset's bones. X-Axis Mirror is off while bones are written. The skin keeps the limb's share of each vertex and spreads it again over its bones.
- **Flat attach:** without a Spine 2 to 11 of 14 pieces stay loose in the flat test files, depending on the assets; they are named.
- **Mirror plane:** the armature's X = 0, as X-Axis Mirror. Beside it, the other side is read the way a drop reads it, aimed by the mirrored drop ray first; where no limb is read it is the plain mirror image and the guide says why. A later handle edit keeps each fitted joint's difference from the exact mirror image. A flat character with nothing drawn on the other side is refused.
- **Bend arrow:** 13 faces (square shaft, pyramid head), tone from a fixed light in view space plus a rim term; far part drawn first.

### 🧩 Icons

Four places use stock icons **for good**:

| Place | Icon |
|---|---|
| Handle mode Tweak | the Tweak tool's own (`ops.generic.select`) |
| Load Picture | as File > Open (`FILE_FOLDER`) |
| Cancel, Cancel All | the white cross (`X`) |
| Capture Picture | as the asset preview's screenshot (`MAKE_SCREENSHOT`) |

The two tools have **their own drawn icons** in the tool shelf (`ops.armature.rig_build_from_assets`, `ops.armature.rig_make_asset`), and the entries that activate a tool use the same drawing.

The other places use stock icons:

| Place | Icon |
|---|---|
| Guide corner mark | `WIZARD` |
| Hint above the guide | `INFO` |
| Snap | the snap magnet |
| Flip Root / Flip Bend | `ARROW_LEFTRIGHT` / `UV_SYNC_SELECT` |
| Mirror to Other Side | `MOD_MIRROR` |
| Build / Remove | `CHECKMARK` / `TRASH` |
| Start / Edit Asset / Save / Test Drop | `BONE_DATA` / `GREASEPENCIL` / `ASSET_MANAGER` / `PLAY` |
| Back to Make Asset | `LOOP_BACK` |

### 🛠️ Learned for a native version

- An add-on cannot draw a stock icon itself: each icon is a button gizmo, drawn at 60 % strength unless pointed at (two on one spot make up for it) and not brightened with its button.
- No stock button in the view: body, hover, pressed state and tooltip are our own drawing and lack the shortcut and Python lines of a real tooltip.
- Reports of an operator run from another operator are dropped, so they are passed on by hand.
- A native guide wants to be its own region or gizmo type with real buttons.
- Gizmos are drawn with polygon smoothing and Python cannot switch it off: on OpenGL an opaque fill has to be drawn three times to close the seams between its triangles.
- `wm_gizmogroup_is_visible_in_drawstep` shows every unflagged 2D gizmo group in both 2D passes, against its own comment: worth a fix in Bforartists (Python gizmo groups draw twice).
- The asset shelf cannot tell the tool that a drag has started; the operator has to switch tools itself.
- A preview capture that works before the asset exists would let the stock capture operator be used.

## 📊 Numbers and how they were measured

| Set | Start of the round | Now |
|---|---|---|
| Headless data checks (background mode, no GPU) | 103 | 103, and 19 (split) + 17 (polish) + 90 (bend of a built leg) + 4 (flat) + 34 (mirror beside the middle); no failures |
| Window sets (simulated mouse and keys, each backend) | 165 | 237 in 17 sets, and 93 more (adding limbs, views, a flat character, the guide, bend of a built leg, button places); no failures |
| Headless after the closing round and the independent check's fixes | | 103 of 103, and 19 + 17 + 90 + 4 + 34, test drop 4, asset states 30, no trace after Test Drop 25; no failures |
| Window sets after the closing round, same code | | 365 of 365 in 25 sets on each backend; 42 of 42 of the new set at interface scale 1.25 |

**Redraw with one leg waiting**, milliseconds. Method: one window, 40 forced redraws timed, the tool switched off and on 10 times in turn, the smallest time of each taken.

| Backend | Start of the round | Before the polish | Now |
|---|---|---|---|
| Vulkan | 2.5 (1.4) | 7.5 (1.4) | 5.9 to 7.0 (1.7 to 2.5) |
| OpenGL | 3.8 (1.6) | 9.7 (2.0) | 7.1 to 8.1 (1.8 to 3.2) |

In brackets: the tool off. The machine was in use, so differences under about 1 ms say nothing.

**Occasional slow redraws on OpenGL, checked.** In the set that changes a built asset (with screen sync, one sample of 30 redraws per run) some runs had come out slow. The add-on before and after the second round of patches was run 8 times each, in turn:

| ms per redraw, tool on | Runs 1 to 8 | Median | Slowest |
|---|---|---|---|
| Before the patches | 18.8, 23.8, 26.0, 17.5, 17.1, 21.5, 20.7, 16.9 | 19.8 | 26.0 |
| With the patches | 33.5, 17.8, 18.5, 17.1, 18.5, 17.8, 17.4, 18.9 | 18.2 | 33.5 |

With the tool off every run read 16.0 to 16.5 ms: the screen sync's cap, so a redraw that just misses one refresh counts as two. Slow runs occur with both, none was over the limit of 50 ms, and the slowness could not be tied to the patches. Other program windows were open on the machine throughout.

- **Guide size** (by pixels): 28 px high at interface scale 1.0, about 575 to 600 px wide in a 1080 px view.
- Window sets ran on **OpenGL and Vulkan**, one window at a time.
- Changed expectations (closing round): Build stays in Edit Mode with Tweak, so the sets pick the build tool again before going on and enter Pose Mode themselves to measure; the picture is taken on release, so no set confirms it. (Earlier: ) making an asset is started from the Make tool with **Start**; the try-out step is gone; the picture is drawn as a square; the characters are framed higher because the guide covers part of the view; a mirrored limb beside the middle is now the fitted one.
- A file saved after Build and opened in plain Blender 5.4 showed the same posed points: 21 files, largest difference 0.00 mm.
- Mirroring a model that stands beside the armature: at the drop the other limb sits in the model's own (arm and leg, both sides, with and without a spine), and it stays there after handle moves and Build.

## 🔓 Open

- **Redraws** with the tool on cost about twice what they did at the start of the round (table above); the rest is Python drawing of the larger guide and the handles.
- The guide moves aside when a side panel lies over the middle; in narrow views its buttons become icons, and below a certain width it is not shown.
- In the guided steps the step buttons differ from step to step; nothing holds the guide's width or the place of Leave between steps (not measured). The same holds for Cancel on the strip that points back to a rig with waiting assets.
- The guide's tooltips have no shortcut and Python lines.
- The stock move arrows keep their cones; only the bend arrow is a pyramid.
- A flat character drawn with Grease Pencil is refused at the drop (a later round).
- Cancel after a Test Drop keeps the draft that starting the test wrote (read in the code).
- While one armature has assets waiting, Start on another is refused with "wait for Build on this armature".
- The yellow warning line of the guide is weak in the light theme.
- While the view turns, the asset tints are worked out again at every step (cost not measured).
- With the program's magnet off, Ctrl no longer gives the program's own snapping.
- Constraint and driver changes do not turn an asset to "unsaved changes".
- One leg alone still holds about a fifth of the other foot's inner side, also after a first Build.
- One access violation in an early Vulkan test window, in the program's folder listing with no add-on code in the report; it did not come back in 8 repeats.

## ❔ Not checked

- A real hand at a real mouse.
- The status bar message after pressing a button of the guide (it is passed on by code).
- With the tool settings hidden the flips were checked in the Armature menu by a data check, not by picture.
- Two windows, high-density screens, interface scales other than 1.0 and 1.25.
- A test drop by mouse on a dense mesh or of a built copy (done by the same functions without a mouse).
- Header pixels at interface scale 1.25.
- The cost of the stock gizmos drawn twice.
- The painted cutout subject of the launcher: its input file is not there.
