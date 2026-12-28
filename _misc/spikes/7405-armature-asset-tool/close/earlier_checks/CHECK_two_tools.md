# 🔎 Independent check: two tools instead of one (#7405)

## ✅ Verdict: ready with patch

The split into two tools holds up: neither tool shows the other's controls, and most of the feedback is really done. As delivered it is not ready: "could not add multiple limbs" could still happen in two ordinary ways, a limb dropped on a socket that had been moved first lost its link to it, and a flat character without a Spine left its body behind without saying so. All of that is patched in `code_patched/` (diff: `code_patch/7405d_review.diff`). The numbers below are for the patched code unless a line says "delivered".

## 🎨 Per feedback point

| # | Builder's claim | My result | How I checked |
|---|---|---|---|
| Split | Two tools, nothing mixed | **Done**. One wording slip patched ("Wizard: step 1 of 4" beside "New asset: step 1 of 4") | Pictures of tool settings, sidebar, tool shelf, menu, status bar and guide in both tools; operator list of each |
| 1 | Sockets mirror | **Done** | Right shoulder socket dragged by mouse (builder: left hip): left one 0.000 mm off its mirror |
| 3 | Not reproduced, one way closed | **Found: two ways, both open in the delivered code, patched** | 16 checks of hand-like drags on the earlier, delivered and patched code: 13, 13 and 16 pass |
| 4 | Both sides mirror | **Done for a centred model, partly otherwise**. Beside the middle it said only "mirrored"; patched to say why and by how much | 56 drops: +X/-X, arm/leg, with and without spine, 7 placements |
| 5, 12 | Guide fixed, fades | **Done** | One size and place over 200 redraws with sidebar and tool shelf toggled; a view with no change is not redrawn |
| 6 | Smoothing follows preferences | **Partly**: on or off only. The number of samples has no effect on the tools' own shapes | Three preference states read and pictured |
| 7 | Flips by the mirror button | **Done** | Pictures |
| 8, 9 | Icons, options at the right | **Done** | Pictures, every entry has an icon |
| 10 | Build ends in Pose Mode | **Done** | Build, pose, undo, undo, redo, redo: 3 rounds per backend, no crash |
| 11, 16 | Icons in the guide | **Done** | Pictures |
| 13 | Not reproduced | **Explained and patched**: without a Spine 2 to 11 of 14 pieces stay loose, and the tool did not say so (only the try-out page did) | Every rig control moved in turn, 8 sets of assets on 2 flat files |
| 14 | Shelf drag switches tool | **Done** | First drag from Extrude, Move (after undo), Select Box in a second 3D View, after opening a file |
| 15 | Step removed | **Done** | 4 steps in the guide |
| 17 | Draw the picture's area | **Done**. A file opened during a capture could leave the mask on the screen: patched | Square across view and sidebar, Esc, file opened during it |
| 18 | Solid bend arrow | **Done** | Picture face on: a shaded cone |
| 19 | Sockets attract and hold | **Partly as delivered, done with patch**: a limb dropped on a socket that was moved first did not follow it afterwards | Socket moved, arm dropped beside it, socket moved again: 50 mm apart delivered, 0 mm patched (headless); the same by mouse |
| Later | Mirror to Other Side | **Done** | From both sides, waiting and built; with the mirror on, handles follow at 0.000 mm |
| Later | Guide over everything | **Done** | Builder's depth set, repeated on both backends |

## 🩹 Findings

### High, patched
1. **A click on a shelf tile blocked the next drag (point 3).** A press too short to be a drag makes the asset wait for a second click. The next press on a tile was taken as that second click and thrown away, so the drag did nothing. Now a press outside a view ends the waiting and belongs to the shelf again.
2. **"Rig from Assets" made a second armature that refused every drop (point 3).** This happened after leaving Edit Mode with something waiting. It now goes on with the armature that waits. In Pose Mode, where Build now ends, the same button also made a second armature; it now reads "Add Assets to (armature)".
3. **A limb lost its socket (point 19).** Links between handles were worked out from where each asset started, not from where its handles are now.
4. **Loose flat pieces were not named (point 13).** The guide and the Build report now say, for example, "Loose: torso, head (drop a Spine)". The old hint came only after a single limb. The named or counted pieces matched the measured ones in all 16 cases.

### Medium, patched
5. **Mirror beside the model's middle.** At 5 cm the mirrored joint was 100 mm off, or a leg counted as "on the middle", with no reason given. The message now names the distance. The result itself is unchanged.
6. **Wrong mouse button in the status bar.** It said the middle button rotates the view; in the Bforartists keymap that is the right one. It is now read from the artist's keymap. Older than this round.
7. **Redraws cost several times more than before this round.** One waiting leg on Vulkan: 1.8 ms for a redraw at the start of the round, 9.6 to 10.6 ms delivered, 7.2 to 7.6 ms patched. The arrow is now drawn in at most 4 draws instead of about 70 and looks the same. The rest is open, see below.

### Low, patched
8. The capture mask stayed when the capture was ended from outside.
9. The Overlays section was named after one tool although both use it.
10. The description at the top of `tool.py` still said the shelf shows only with the build tool.
11. Five unused functions from earlier rounds are gone.

## 📝 Corrected claims
- "Points 3 and 13 were not reproduced": both have a cause that can be shown.
- "Mirroring is off when the model does not stand in the middle": it is off only when no mesh lies across the middle. Between that and centred it mirrored to the wrong place.
- The 1080-matrix comparison had no reference file in the round's folder, so it compared nothing. Against the previous round's file it is equal.
- The access violation: the address is in the program's own code that lists a folder (`bli_builddir`), with no add-on code in the report. Memory damaged earlier by something else cannot be ruled out.

## 📊 Numbers

| What | Result |
|---|---|
| Headless sets | 103 of 103, and the 19 new ones of this round |
| Rigs against the previous round | 21 rigs, 1080 matrices, equal |
| Earlier result files | 41 of 41 (3D) and 5 of 5 (flat) equal |
| Plain Blender 5.4, no add-on | 21 built files, largest difference 0.0 mm; a file with waiting assets opens clean |
| Window sets | 216 of 216 on Vulkan and on OpenGL. One OpenGL check, the redraw time, failed once (53 ms, limit 50) and passed in 3 repeats (33 to 34 ms) |
| After the last change (the arrow's draws) | not every set again: 8 window sets per backend and the headless sets, no failures |
| My own window tests | 63 of 63 on each backend: adding limbs 16, guide, shelf, undo and add-on off/on 30, sockets, tools and capture 14, flat 3 |
| Header with the add-on off | 0 pixels different from stock |
| Crash repeat | the set that crashed was run 8 times on Vulkan: no crash |
| Launcher self-check | body, flat, skinned, rig, own and one test character on both backends: 12 of 12 start and quit without an error |

One earlier window check expected "Rig from Assets" to make a second armature. I changed that check to make the second armature by hand, because the patch changes this on purpose.

## 🔓 Open
- **Handles under the guide cannot be picked**; the view must be moved first. A drop released on the guide and a handle dragged onto it do work, and the view turns from over it.
- **Redraw cost.** To keep the guide on top, everything else is drawn up to four times, once for each side of it. On OpenGL a redraw with the tool on takes about 33 ms, against 19 ms before this round (one run of the earlier code, screen limited to 60 Hz). A view at rest is still not redrawn.
- In narrow views the guide's title is cut, and with it the words that say what a limb is attached to.
- The make tool's words say "green" while the colour comes from the theme. All 8 shipped themes are green there.
- In the tool shelf, Make Asset and Start show the same bone icon side by side, and Asset Details has the icon of Build Rig. This belongs to the icon round.
- The same limb dropped twice gives two waiting assets with the same name and no hint.

## ❔ Not checked
- A real hand at a real mouse. Whether points 3 and 13 happened to hands-on testing in exactly these ways is likely, not proven.
- Flat characters drawn with Grease Pencil, for the new "Loose" words.
- A light theme, two windows, interface scales other than 1.0 and 1.25.
- The painted cutout subject of the launcher: its input file is missing.
