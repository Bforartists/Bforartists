# 🏁 Closing round: armature assets in Edit Mode

## 📄 In one paragraph

The last hands-on remarks are built. Build no longer leaves Edit Mode, snapping can be switched off or inverted with Ctrl, both tools live on the tool shelf in Armature Edit Mode only, a test drop leads back to the asset without a trace, the view shows which bones are an asset, making an asset asks for bones first, a capture is taken on release, the hint above the guide is quiet, and the two tools carry their own icons. Three faults in saving an asset from selected bones were found on the way and fixed, and an independent check then found and fixed more, the most serious being that such a save renamed the artist's armature and could delete another one.

## 🎨 Per point

| Point | State | Note |
|---|---|---|
| Build stays in Edit Mode, Tweak picked | done | Ctrl+Z returns to the build tool with the assets waiting, redo returns to Tweak |
| 1 Hint | done | Neutral box, info icon, on the guide's left edge above it, same fade for the line and the full help |
| 2 Snap and Ctrl | done | One button, on by default. "To the middle of the mesh" is its child and does not apply to flat characters (as before) |
| 3 Ask for bones | done | Start greyed with the reason |
| 4 Test Drop and back | done | Ends on Back, another tool, another armature, save, and on opening a file that holds one. Cancel after a Test Drop keeps the draft (open) |
| 5 Capture on release | done | |
| 6, 8 Tool shelf, Edit Mode only | done | Two panels, "Build Rig" and "Asset"; each shows only what works from there. Sidebar keeps properties. The list of assets on a rig and its "Operators" panel left the sidebar |
| 7 State of assets | done | Tints, legend, sidebar list, Edit Asset emphasised, switch under Overlays. "Unsaved changes" covers bone places, rolls, parents, the answers and a missing asset, **not** constraints or drivers |
| Tool icons | done | Looked at at scale 1.0 and 1.25 on both backends |

**Also fixed (were already broken at the start of the round):** Save Asset on selected bones ended in a Python error after saving; leaving the steps before the first answer took joints from bones outside the selection; the "not part of this limb" warning counted bones that are not saved.

**Found by the independent check and fixed**

| What was wrong | What happens now |
|---|---|
| Saving selected bones renamed the armature they came from | The armature keeps its name; only the saved copy takes the asset's name |
| Saving again could delete another armature that had the old copy's name; a failed save lost the asset saved before | The copy is known by a mark of its own and removed only after the new one is saved |
| "Saved" stayed after the asset was deleted or unmarked, a bone was rolled, or its parent taken away | The state says "unsaved changes" |
| Keeping the details of some bones also wrote them as the contract of the whole armature | It is kept for those bones only |
| A test was carried into the next file opened | Cleared when the file changes |
| With many assets every redraw worked out the tints again (40 assets: 56 ms) | Worked out again only when something changes (40 assets: 9 ms) in a view that stands still |

Also fixed: other selected objects are selected again after Back, no legend while the tints are off, the hint's words level with its icon, the Snap tooltip says what the magnet does.

**Where another answer was considered**

- The program's own snap magnet could drive the handles. The tool has its own toggle because the magnet is off by default and also changes how everything else moves. A native tool should decide which of the two it is.
- No stock icon joins a bone and an asset, so the entries that activate a tool use the tool's own drawn icon; all other entries use stock icons.
- The "Rig" panel of Pose Mode (snapping and switching a built rig) belongs to posing, not to these two tools, and stays.

## 📊 Counts

Method: headless sets in background mode without a GPU; window sets with simulated mouse and keys, one window at a time, on each backend. "Before" is the add-on as it stood at the start of the round, as checked then. "Now" is the code with the fixes of the independent check.

| Set | Before | Now |
|---|---|---|
| Headless data checks | 103 | 103 of 103 (101, and 2 on rigs built by an earlier version) |
| Split, polish, bend, flat, mirror | 19, 17, 90, 4, 34 | 19, 17, 90, 4, 34 |
| Removing a test drop (new) | none | 4 of 4 |
| Asset states, data (new) | none | 30 of 30 |
| Test Drop leaves no trace, data (new) | none | 25 of 25 |
| Posed files opened in plain Blender 5.4 | 21 files, 0.00 mm | 21 files, 0.00 mm |
| Window sets, Vulkan | 237 of 237 in 17 sets | 365 of 365 in 25 sets |
| Window sets, OpenGL | 236 of 237 in 17 sets | 365 of 365 in 25 sets |
| Set at interface scale 1.25 (new) | none | 42 of 42 on each backend |
| Undo, files, look, add-on off, window (new) | none | 20, 5, 4, 7 on each backend, no failure |
| Launcher self-check: body, flat, own on both backends | 12 of 12 starts | 6 of 6 |

Header pixels with the add-on off equal the stock ones (part of the window sets; not compared at scale 1.25).

**Redraw of the view** with Make Armature Asset active, assets of 6 bones, Vulkan, one window, smallest of 4 runs of 25 forced redraws, view standing still. Differences of 2 to 3 ms say nothing.

| Assets on the rig | 0 | 1 | 10 | 40 |
|---|---|---|---|---|
| Before the fix | 3.1 ms | 5.2 | 18.3 | 55.9 |
| Now | 5.2 ms | 4.8 | 6.2 | 8.8 |

**Test Drop on a dense mesh with weights** (background mode): 42 000 vertices 0.07 s to start and 0.2 s to go back; 680 000 vertices 1.0 s and 3.4 s.

**Expectations changed on purpose**

- Build stays in Edit Mode with Tweak: sets pick the build tool again before going on, and enter Pose Mode themselves to measure.
- The picture is taken on release: sets no longer confirm it; it is taken inside the guided steps only.
- Ctrl turns Snap the other way: the sets for the program's snap elements switch its magnet on instead of holding Ctrl.
- Dropped: undo of a pose made directly after a Build, since a mode switch now lies between the two.

## ⚙️ Technical

- **Saving selected bones** (`partedit.py`, `states.py`): the copy carries the uid of its record; the old copy gives up its name first and is removed once the new one is saved.
- **Asset states** (`states.py`): the record holds bone names, parents among the asset's own bones, places, rolls and the answers; a change under 0.1 mm or 0.0001 rad is rounding.
- **Tints** (`overlay.py`): the batch is kept from redraw to redraw while shapes, colours, scale and smoothing are the same.
- **Snap:** **Snap** says whether handles snap, the program's magnet says to what, Ctrl turns Snap round.

## 🔓 Open and not checked

**Open**

- **Ctrl:** with the program's magnet off, Ctrl no longer gives the program's own snapping (vertex, edge, face, steps), mostly noticed when moving along an axis. One click on the magnet brings it back.
- Cancel after a Test Drop keeps the draft that starting the test wrote (read in the code).
- While one armature has assets waiting, Start on another is refused, and the message says "wait for Build on this armature".
- The yellow warning line of the guide is weak in the light theme.
- While the view turns, the tints are worked out again at every step (cost not measured).
- A test drop builds for real on a throw-away armature and takes it out again.
- Redraws with the tool on still cost more than stock; one timing check failed once on a busy machine and passed when run again.

**Not checked**

- A real hand at a real mouse.
- A test drop by mouse on a dense mesh or of a built copy (done by the same functions without a mouse).
- Interface scales other than 1.0 and 1.25, two windows, high-density screens.
- Header pixels at scale 1.25.
- The painted cutout subject of the launcher: its input file is not there.

## 🧱 What the prototype settled

Decisions that held through hands-on testing.

**Two tools, not a mode.** Building a rig and making an asset are two tools of Armature Edit Mode. Each shows only its own words and buttons.

**Drop, adjust, Build.** An asset is dragged onto the model and waits with its handles. Nothing is changed until Build, several can wait together, and one undo step takes a Build back.

**Stay where you are.** Build does not change the mode. The only change is to the Tweak tool, so the next thing done is ordinary bone work.

**Say what is happening at the bottom.** One row says what is being made, where one is and what comes next, with real buttons that do not move while the words change. Help opens above it on request.

**Sockets attract, and can be refused.** Releasing near a socket attaches the limb there and the words say so. Snapping is on by default and Ctrl turns it the other way for fine work.

**Guesses are marked as guesses.** A joint the tool proposed looks different from one the artist placed, and nothing is guessed where it would be wrong without saying so.

**One limb per asset, made by answering where it bends.** Making an asset is a few questions asked on the bones themselves. Selected bones are what the asset is made of.

**Test and come back.** Trying an asset must cost nothing: the test disappears completely and the asset is where it was left.

**What is an asset must be visible.** State colours and a list say which bones are saved, changed or being edited.

**Removing is complete.** Taking out the last asset leaves meshes, parents, groups and modifiers as they were before the first.

## 🔧 Native needs

What a built-in version has to have that an add-on cannot do well.

| Area | Need |
|---|---|
| View drawing | A guide with real buttons, tooltips and shortcuts in its own region or gizmo type; stock icons drawn at full strength; a hint area; opaque fills without seams; no doubled gizmo pass |
| Tools | Tool keys in the status bar that follow what is under the cursor; a tool able to take a stock tool-header control away; the asset shelf telling a tool that a drag began; choosing which shelf shows |
| Unapplied work | Waiting assets as data that takes part in save, undo and the "file changed" mark |
| Undo | One undo step for a change of bones together with object data and mesh weights from Edit Mode |
| Test drop | A throw-away copy of the scene state (or a preview build) instead of building for real and taking it out again |
| Asset states | The program knowing an asset contract on bones, so that state, tint, list and filtering need no private records |
| Snapping | Sockets and joints as snap targets of the program's own snapping, with its Ctrl rule |
| Armatures | Copying bones with constraints, drivers and collections into another armature with a refit; flipping side names; picking a bone end in the view |
| Meshes | A light proxy of the target, a highlight and an outline of it, weights that keep a limb's share; reading the visible pixels of an image plane |
| Pictures | An off-screen view that includes the tool's own drawing; a preview captured before the asset exists |
| Speed | Drop, weights and Build on dense meshes without a noticeable wait; redraw with the tool on close to the cost without it |
