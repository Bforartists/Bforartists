# 🧭 Motion View: the rounds from v2 to v4

Each round was built, then reviewed independently, then patched. v1, v2 and v3 were then tried by hand in a real window by an animator, and that feedback is the starting point of the next round: v3 answers the hands-on with v2, and v3.1 and v4 both answer the hands-on with v3. What v3.1 and v4 changed has not been tried by hand yet (see `README.md`). The code in this folder is the final state of v4. Review fixes are marked in the code with `# REVIEW:` (v1) up to `# REVIEW6:` (v4).

## Overview

| Round | Subject | Checks in the headless suite | Review verdict |
|---|---|---|---|
| v1 | Pose cache, ghosts, live paths, drag a key | 333 | Ready with patches (10 blocking findings) |
| v2 | Curve-like path editing | 1143 | Ready with patches (9 blocking, then 3 more after the fade pass) |
| v3 | Calm edit ghost, object onion skins, mode rules, discoverable operators | 1402 | Ready with patches (6 blocking) |
| v3.1 | Onion skins on the active subject, no stale ghost, Animation popover | 1477 | Ready with patches (3 blocking) |
| v4 | One settings layout, legacy sub-panel, ghost on top, spin trails | 1565 (`tests/out/SUMMARY.txt`) | Not ready as built, ready with the patch set (6 blocking); the code here is the patched state (`review/REVIEW.md`) |

## v2: the path becomes a curve

**Direction given.** Path editing should work like curve edit mode, with handles and with points that slip along the path. A ghost of the rig part should show what a path edits. Everything adjustable in the viewport, gesture-like. The look follows the theme's curve and gizmo colours. Settings live where animators already look.

**Built.**
- One rule: arc edits write key and handle values only; timing edits write key and handle times only.
- Key points, tangent handles and frame dots, each with a modifier-free main gesture.
- A gizmo route, so handles work with any active tool, and a tool route as fall-back.
- Paths on the selection only, with Pin Path to keep one.
- Edit ghost of the rig part at the handle's frame. Hover fades in and out.

**Review found (all patched).**
- Path dots swallowed clicks meant for bones: 53 % of each hand bone could not be clicked.
- Every path was rebuilt four times a second: about 150 ms each with 444 paths.
- Alt-drag wrote bones whose refusal it had just reported.
- Slide along the path left the arc by up to 76 mm on limb tips.
- Invisible paths still took clicks with Overlays or Gizmos off.
- The fall-back tool could not select bones.
- After the fade pass: the tool route lost its hover; two 3D views made the hover flicker; Automatic bone point counted constant location curves.

**Correction to the design.** "Timing edits never move the path" is exact for points moved only by their own keys. For a hand or foot on an FK chain the body above keeps its own timing, and the world path shifts by 2 to 5 mm. The cursor text says so. Solving limb timing in the parent's space would be exact.

## v3: twelve points from the hands-on with v2

**Feedback.** The highlight on the frame is good but needs no wireframe. Shift-drag flickers. Before and After need their own labelled rows. Onion skins do not show on objects. Display options belong in the overlays as switches. Lines are a little thick. Children of a disabled checkbox should collapse. Operators must be findable in menus and the tool shelf. Bone paths belong to Pose Mode. A cube's first key could not be grabbed. Sweeping over a dense path left many yellow ghosts.

**Built.**
- One solid edit ghost at a time, shown after the mouse rests.
- "Onion Skin Follows Edit": onion skins centre on the hovered or dragged frame.
- Onion skins for animated mesh objects.
- Mode rules: bone paths in Pose Mode, object paths in Object Mode, pinned paths always shown and clickable only where editable.
- Switches for lines, frame dots, ticks, keyframes and numbers; Thickness and Handle Size; slimmer defaults.
- The collapse pattern of the fork; a menu, tool shelf entries and a sidebar tab.
- A session event log for the hands-on.

**Review found (all patched).**
- The first-key bug: right after the first keyframe every frame dot sits on the key's pixel, and a frame dot nearer the playhead won the click. A key now beats the dots under it.
- During playback the edit ghost and the onion skin centre froze.
- A deforming object lost its path when Onion Skin was on.
- Delete Key from a menu could delete keys on a display-only pinned path.
- With two 3D views every path was rebuilt on each redraw: 97 ms, now 14 ms.

## v3.1: less noise

**Feedback (hands-on with v3).** Onion skins should show only on the object or armature in use. A ghost stayed behind when an unanimated object was moved. The Overlays popover was getting too big; a popover of its own, like the Grease Pencil one, would be better.

**Built.**
- "Show On": Active or Selected. Pinned subjects keep theirs. Keys are taken per subject.
- A subject with no animation gets no onion skins, no path and no edit ghost.
- An "Animation" popover in the header for Object and Pose Mode. Nothing is left in the Overlays popover.

**Review found (all patched).**
- Character ghosts came back stale, 0.4 m off, after another subject had been active while keys were edited.
- Onion skins blinked on every bone click.
- Objects animated only by shape keys or a deform modifier lost their onion skins.

## v4: one layout, legacy paths, spin trails

**Feedback (also from the hands-on with v3).** The sidebar tab should go; operators belong in the tool shelf and the Animation menu; settings belong in the header popover, and any sidebar panel goes in the Animation tab with options only. The Properties panels were not consistent and repeated properties. Blender's own motion paths should become a "Legacy Motion Paths" sub-panel, with "Bake to Legacy Motion Paths". The yellow ghost should always draw over the onion skins and react faster, so hovering can scrub along a path. New idea: spin trails, faint lines that show rotation and scale along a path.

**Built.**
- One pair of layout functions draws the settings in the popover, the sidebar panel and the Properties panels.
- Operators only in the tool shelf and menus. Bake is the one operator left in the Properties editor.
- The existing motion path panels re-registered as "Legacy Motion Paths" and "Legacy Display" under the new Motion Paths panel.
- Edit ghost on top. Rest time 0.04 s with neighbouring frames prefetched.
- Onion skins stay visible while a keyed bone is moved; they hide only when an unkeyed channel changes.
- Spin Trails: Axes (three lines in the theme's axis colours) or Bounding Box (eight corner lines), with size, opacity, fade, range and step. Display only.

**Review found (all patched).** Verdict: not ready as built, ready with the patch set. Details in `review/REVIEW.md`.
- Onion skins showed stale for 0.15 s, 11 cm off, after a key was written. Now only the frames between the changed key's neighbours wait for the scan.
- One stale update, 2 to 3 cm off, when something the subject depends on moved.
- Two full edit ghosts for about 0.16 s at every step of a sweep. Now one.
- The previous ghost was held forever when a frame never filled. Now at most 0.5 s, and dropped when the mouse leaves.
- Spin trails rebuilt every path on each frame change: Rigify with 222 bones selected took 164 ms (Axes) and 184 ms (Box). Now 22 to 25 ms, with a cap of 24 paths with trails.
- Clearing the whole depth buffer for the ghost on top removed depth for everything drawn later. Now the depth is reset only under the ghost's silhouette: the picture is identical (0 pixels differ) and 99.98 % of the depth outside is kept.

**Not patched.** Insert Key with the playhead on a key only reports a message. The popover has 34 rows with every group open (14 closed). The motion path stays stale for about 0.15 s after a key edit.

**Tests after the review.** Six checks had been written against the replaced code; they were rewritten for the patched code (see `README.md`, section 3.5). Final suite: 1565 checks, 0 failed.
