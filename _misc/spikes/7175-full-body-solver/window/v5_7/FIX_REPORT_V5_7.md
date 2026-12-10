# Fix report v5.7 (mesh sections, skin drag, pin ranges, how to hold animated pins)

**Overview.** v5.7 adds two features to the v5.6 window tool without touching a kit file (`code\puppet.py` sha1 `ac71e0e2...` and `code\solver\solve_puppet.py` sha1 `bbef760b...` are byte-identical to v5.6). (A) The mesh under the mouse is ray-cast, the joint with the largest skin weight there gets its section tinted by weight, held sections keep a faint red / blue tint, and a press on the skin drags the section by the touched point: swing + twist, Ctrl = twist only, R or a sidebar switch = trackball. The whole translation from "mouse on the skin" to kit targets sits in ONE function, `surface_drag_target()`, so kit v6's grab point can replace it. On both test rigs a chest grab pulled sideways 150 mm turns the chest 41 degrees with both hands riding the chest exactly (0.0 mm); Ctrl twists reach the asked angle (40 / 60 / 40 degrees) exactly. (B) Pins and locks get frame ranges when Auto key is on, stored with the pins (travel with undo and file) and mirrored into keyed custom properties so they show in the Dope Sheet. Following a change decided by the maintainer, baking is the last resort: *How to hold animated pins* = Auto (rig IK, then added holders, then bake) / Rig IK only / Add holders / Bake. All results are ordinary keys, constraints and Empties on the rig: playback with the tool removed matches to 0.00 mm. Not done: nothing was tried in a real window (GPU drawing, sidebar layout and mouse rates are tested with stand-ins only).

All runs headless (`bforartists.exe -b --factory-startup -t 1`, fresh copy of the rig each run, runners `tests\v57\go.sh`, `tests\rv\go.sh`, `run_hl.sh`). No window opened, no bforartists / Blender process touched, nothing outside `v5_7_window\` written, no git, no add-on enabled, the variety folder only read. Path check: after copying, `grep v5_6|v5_5|v5_4|v5_3` over the scripts finds nothing outside `old_v56_results`; the launcher `-DryRun` prints v5_7 paths. v5.6's results are kept in `old_v56_results\` (moved, not deleted). Markers `# V57 (A1..B3): why`. Raw output: `tests\out\v57\*.json`, logs `tests\rv_run\logs\*.log`, scripts `tests\v57\` (harness `v57h.py`).

## Code map

New file `code\puppet_v57.py`: `SkinMap` (:26), `SectionDraw` (:95), `section_entries` (:123), `lever_child` / `plan_surface` / `SurfaceGrab` (:163 / :174 / :187), **`surface_drag_target` (:204)**, range functions `apply_frame` (:265), `note_switch` (:286), `tracks_json`, `write_keys` (:397), `read_keys` (:425), `remove_baked` (:473), `bake_pins` / `_bake` (:522 / :535), `hold_with_ik` (:614), `add_holders` (:699), `remove_holders` (:750), `hold_pins` (:770). Hooks in `code\puppet_window.py`: `W5Session.release` (:75), `Drag.surface_move` (:140), `Core.setup` (:259), `Core.toggle` range note (:331), `Core.check_pins` (:384), `Core.skin_hit` (:426), `PUPPET_OT_drag` (:492), operators `bake` / `hold` / `remove_baked` / `range` (:647-699), sidebar props (:784 ff), `_draw_sections` (:1052), `tool_sync` bake on leaving (:1203). `TRY_ME.md` is new text.

## Feature A: sections and the skin drag

### A1 Hover highlight: PASS (stand-in test for the GPU part)
- `SkinMap.pick`: BVH of the evaluated mesh (`BVHTree.FromObject`, rebuilt only after the depsgraph handler called `invalidate()` and somebody asks), the weight per **puppet joint** from the evaluated mesh's vertex groups through the map's `mesh_follow` (twist halves folded into their joint), the hit joint = largest inverse-distance mean of the weights of the hit polygon's vertices (< 0.05 total weight: no section).
- Tint: per-vertex colour = tint x weight (fades at the border), a `SMOOTH_COLOR` batch per (joint, colour, strength, mesh stamp), pushed 2 mm along the skin normal (the "small depth offset"), alpha blend, depth mask off, state restored in `finally`. Hover yellow, dragged orange, pinned red, locked blue (faint, always on). Own POST_VIEW handler with its own error guard (one traceback, red "section highlight error" text in the pixel overlay).
- Picking, 40 random visible mesh points (`a_accept.py`, case 1): both rigs: **33 of 40 agree** with an independent truth (plain mean of the hit polygon's vertex weights); 6 more rays missed the mesh at the silhouette (not counted). The 7 disagreements are border faces where two joints have almost equal weight (e.g. 0.54 vs 0.47, 0.67 vs 0.54); the pick uses inverse-distance weights at the hit point, the truth a plain polygon mean. Median pick 0.05 ms.
- Cost (`a_overlay.py`, 666 vertices, plain and Rigify identical): mesh refresh (positions, normals, BVH) 0.18 ms median / 1.7 ms worst; one section array 0.05-0.07 ms; all 24 sections 1.2 ms; **draw data**: largest section 15.8 kB (165 triangles, positions + RGBA), all sections together 277 kB. Handler with a stand-in GPU: first draw (data and batches for 4 entries) 0.23 ms, cached draw 0.01 ms, after a pose change 0.44 ms. The real `batch_for_shader` and the draw call could not run headless: the 2 ms budget is met by the numpy part (0.5 ms), the GPU part is untested.
- Error path (3 calls with a broken skin): traceback printed once, state calls always end `depth_mask True, blend NONE, depth LESS_EQUAL`; next good draw clears the error.

### A2 Press on the skin = drag the section: PASS, with the kit limits below
How it works (`plan_surface`, `SurfaceGrab`, `Drag.surface_move`):
- The touched point P is held in the section's joint J. If P is clearly along the bone near its child (t > 0.8, off-axis < 0.4 of the bone length) it is a plain drag of that child joint (the old behaviour, same delta).
- Otherwise `surface_drag_target()` computes the minimal rotation of J that takes P onto the mouse ray point (swing and twist) and tells the kit: J is the dragged joint (held where it is, so the kit's chest frame carries the free arms and the head rigidly), a **moving rotation target on J** (the kit's PIN rotation, `pin_rot_w` replaced every move) and a **moving position pin on the lever child** (child farthest from the bone axis; skipped when the animator pinned it). The parent chain helps through the normal staged solver when J alone cannot reach.
- Findings that shaped it (frozen kit): (1) the staged solver calls the trunk in only when the dragged joint or a position pin cannot be reached, so a rotation target alone never moves the spine and a child on the bone axis does not feel a twist at all. (2) Dragging the lever child (a clavicle) instead of J makes the spine share the twist (14.6 / 27.9 / 41.0 degrees on three joints) but that child's arm is then a "dragged limb" with no spring and flops 550-860 mm relative to the chest: rejected. (3) The kit's "press that did not move writes nothing" rule measures the dragged joint's travel, which is 0 for a pure twist: `W5Session.release` feeds it the mouse travel of the held point instead. (4) With J dragged, the twist is taken by J alone (plain: spine / spine1 stay 0 degrees; Rigify: the joint below takes half, 20.6 degrees): **what needs kit v6** (twist spread over the spine from a grab point).

Acceptance (`a_accept.py`; emulated mouse ray, the window's default view, one solve per mouse move, `r5` harness):

| item | plain | Rigify (ORG map) |
|---|---|---|
| chest front grab, pulled sideways 150 mm, hips pinned: twist of the chest | **41.0 deg** (total turn 48.9) | **41.0 deg** (48.8) |
| ... hand_R / hand_L relative to the chest | **0.0 / 0.0 mm** | **0.0 / 0.0 mm** |
| ... pinned joint moved | hips 0.0 mm | hips **19.8 mm** (kit pin slip); feet pinned instead: 3.0 / 2.6 mm |
| ... pops (one mouse move > 3x its neighbours and > 15 mm) | 0 | 0 |
| ... step time median / max | 4.0 / 4.9 ms | 20.8 / 21.9 ms |
| spine twist split (spine, spine1, chest) | 0 / 0 / 41.0 | spine2 20.6 / spine1 0 / chest 41.0 |

Pop count first measured as 69 with a cruder rule (any 25 mm step) counted a hand swinging with the turning chest; the final rule is above.

### A3 Modifiers: PASS
Ctrl = twist about the bone's own axis only (angle = mouse travel along the circle of the touched point / its radius, at least 4 % of the height), R held or the sidebar "Rotate section" = trackball about J, shown in the status line and in the overlay line "skin drag: section of X, mode ..., turned N deg". Changing the mode during a drag re-bases the held point (no jump; `SurfaceGrab.rebase`). Keys P O L J U X C and everything of v5.6 are unchanged (Ctrl / R events are only used inside a skin drag).

| Ctrl twist, plain / Rigify | asked | reached | pin slip | pops |
|---|---|---|---|---|
| chest, hips pinned | +/-40 | **+/-40.0** / +/-40.0 | 0.0 / 0.61 mm | 0 / 0 |
| forearm, elbow and wrist pinned in location | +/-60 | **+/-60.0** / +/-60.0 | 0.0 / 0.0 mm | 0 / 0 |
| head, hips pinned | +/-40 | **+/-40.0** / +/-40.0 | 0.0 / 0.0 mm | 0 / 0 |

### A4 Sidebar: PASS (recording layout stand-in, `a_overlay.py` case 6)
Box *Mesh sections*: Highlight sections (on), Drag by surface (on), Rotate section (off), Tint strength (0.6), checkboxes left of their labels. The real layout in a window was not seen.

### (4) Upper arm grab pulled down 200 mm, versus the old child-joint drag
Plain: skin drag turns the shoulder 50.9 deg, elbow moves 224 mm, hand 417 mm; old elbow drag: shoulder 29.5 deg, elbow 199 mm, hand 199 mm. Rigify: 50.9 / 224 / 417 against 29.8 / 199 / 315. The skin drag turns the whole arm (the hand swings with it), the old drag moves the elbow along and lets the hand lag. Step time 3.5 vs 7.5 ms (plain), 8.4 vs 15.4 ms (Rigify).

### (5) Do no harm: PASS (both rigs)
Press on the skin without moving, Auto key on: channels changed 0.0, keys added 0, joints moved 0.0 mm. Esc after 10 moves in auto, twist and trackball mode: channels back 0.0 exactly, pins equal. Undo of a skin drag (`ed.undo_push` before and after, `ed.undo()`): the drag changed channels by 0.3 / 0.6 and after undo the difference is 0.0; pins equal.

## Feature B: pins over time

### B1 Ranges: PASS
- `core.tracks = {joint: [range]}`, range = first frame, last frame (or open), held place, held orientation, stop, lrot. Auto key on: switching a pin or lock on opens a range at the current frame with no end; switching it off at frame f ends it at f-1 (a range that would start at f vanishes); a change of kind splits the range. Auto key off: pins stay timeless as before. A pin with ranges holds its own stored place (it is not planted again by the v5.6 rule); a pin of a range that is dragged keeps the place where the drag ended. They are written in the pin property (`_puppet_pins_v57`, `tracks`; a v5.6 file's pins are read from the old key) so undo, redo and the file carry them (the q6 random undo / redo sessions, 20 x 30 ops per rig: 121 checks each, **0 mismatches**).
- Where to see them: sidebar box *Pin ranges* (one row per range, **Start**, **End** = set to the current frame, **X** = remove) and "held 12-23" next to the pin in the 3D view; a joint with ranges that is not held at the frame shows "pin 12-23" in grey.
- Dope Sheet: property `puppet_pin_<joint>` on the armature object: key 0 one frame before the start, 1 at the start and at the last frame (a bar), 0 the frame after the end; open ended = no closing key; constant interpolation. Edited keys are read back at the next press / frame change (`read_keys`); the curve is the source of truth for when, the stored range for where. The kit's own curve counting is told to ignore these curves (instance wrapper on `R._fcurves`; the kit file is untouched).
- Test (`b_wall.py`): hand pinned at frame 10, switched off at frame 21 with Auto key on gives range 10-20 and keys `[(9,0),(10,1),(20,1),(21,0)]` on both rigs.

### B2 Bake: PASS
Scene (`b_accept.py`): hips keyed 300 mm sideways and 150 mm down between frames 1 and 24, FK legs, both feet pinned 1-24. Before: slide of the feet up to **335 mm** from their plant.

| | plain step 1 | step 2 | step 4 | Rigify step 1 | step 2 | step 4 |
|---|---|---|---|---|---|---|
| slide on baked frames (max) | 0.02 mm | 0.02 | 0.02 | 0.013 | 0.013 | 0.013 |
| slide on in-between frames | - | **0.11 mm** | **0.44 mm** | - | **1.24 mm** | **1.88 mm** |
| frames solved / ms per frame | 24 / 83 | 13 / 84 | 7 / 85 | 24 / 80 | 13 / 79 | 7 / 76 |
| controls changed / curve keys written | 11 / 2646 | 11 / 1436 | 11 / 776 | 9 / 2166 | 9 / 1176 | 9 / 636 |
| largest knee angle change per frame | 4.4 deg | 4.6 | 4.5 | 4.4 | 4.5 | 4.6 |

No knee flip: the knee angle runs 127.6 to 174.5 degrees smoothly (largest per-frame change 4.4 degrees, caused by the hips moving 450 mm in 24 frames; before the bake the FK legs had 0). Keys are type `GENERATED` (this build accepts it). Every control that changes on any frame gets a key on every baked frame, so the curve between baked frames is the solved one.
- **Remove baked keys** returns the f-curves exactly: key counts (20 keys on 10 curves before and after), frames, values, interpolation and type identical; the 103 / 83 curves the bake created are removed, the 10 replaced keys are put back with their old value, handles and type.
- **Re-bake** replaces the old baked keys (it removes them first; same key count, values equal within solver noise).
- **Undo of the bake operator** (`bpy.ops.puppet.bake()` then `bpy.ops.ed.undo()`): curves identical (differing curves 0), one undo step.
- **Playback after leaving the tool**: tool unregistered, handlers gone, `puppet_pin_*` properties and curves and `_puppet*` ID properties deleted, frames 1-24 re-evaluated: maximum difference of every bone head / tail **0.0000 mm**, deformed mesh **0.0000 mm**, no puppet handler left.
- **Wall contact** (`b_wall.py`: chest keyed to turn 40 degrees by frame 30, hand pinned over 10-20): hand slide before the bake 243 mm (plain) / 241 (Rigify); after the bake **0.03 / 0.06 mm** on frames 10-20; at the range end the hand moves 22.6 / 22.1 mm in the next frame (the animation alone moves it 22 mm there: no extra pop).
- Time: 76-86 ms per frame (one drag solve, settle and write per frame; the plain biped, one process).
- "Bake when leaving the tool" (off by default): in `tool_sync`; tested by reading the code path only, not run.

### B3 How to hold animated pins (maintainer's change): PASS on the three methods, with the limits below
Setting in the sidebar (default **Auto**), operator `puppet.hold`, one button **Remove baked keys and holders** (removes the bake keys, the IK keys, the constraints, the Empties, their actions, the collection when it was ours). In Auto the sidebar lists, per joint, what was used (and the reason when a method did not apply) plus a line saying what holders were added and where, with the remove button. Never silent.
1. **Rig IK** (`hold_with_ik`): only when the map knows an IK control for the pinned joint and the limb is in IK at the first, middle and last frame of every range; never switches IK/FK. A limb in FK: "foot_L: this limb is in FK at frame 1: switch it to IK to hold without baking", falls through. Per range two keys of type Generated on the IK control at the place the puppet solve gives (first one CONSTANT), the control's own keys inside the range are removed (recorded, put back by Remove).
2. **Added holder** (`add_holders`): an Empty `PuppetHold_<joint>` in the collection `Puppet Holders` (bones are not edited), keyed at the held place (constant); an IK constraint `Puppet Hold` on the bone whose tail is the pinned joint, chain length up to the next pinned / locked joint, a branch point, or the limb's own length (hand / foot: 2); influence keyed 0 -> 1 -> 0 (constant, or a linear fade over *Release ramp* frames); a rotation pin adds a Copy Rotation (world) `Puppet Hold Rot` on the joint's own bone to the same Empty. Skipped with a message when: the armature is linked or a library override, the rig is generated (Rigify `rig_id` / `rig_ui`; tick *Allow on generated rigs* to allow it), the bone already has an IK constraint, two chains overlap, only locks are pinned.
3. **Bake** as B2.

Side by side (`b_methods.py`, hips (or the Rigify IK foot, or the tentacle base) keyed to move in frames 1-24, pins 1-20, measured on frames 1-30; "in-between difference" = largest joint distance from the puppet's own solve (a step-1 bake) on frames 1-20):

| scene | method | used | keys written | slide in range max | difference to puppet's solve (all joints / knee or middle joints) | jump at range end (frame 20 to 21) | playback with tool removed |
|---|---|---|---|---|---|---|---|
| plain biped, feet pinned, hips keyed moving | rig IK | not possible: "the map knows no IK control" | | | | | |
| | holders | IK constraint on `LeftLeg` / `RightLeg`, chain 2 | **14** | **0.04 mm** | 201 mm / 153 mm | **320 mm** (ramp 0), **64 mm** with release ramp 4 (animation alone: 11 mm) | 0.00 mm |
| | bake | | **2193** | 0.02 mm | 0.15 / 0.0 | 11.5 mm | 0.00 mm |
| | Auto | holders | 14 | 0.04 mm | = holders | 320 mm | |
| Rigify FK legs | rig IK | "this limb is in FK at frame 1: switch it to IK to hold without baking" | | | | | |
| | holders | blocked: generated Rigify rig | | | | | |
| | bake / Auto | bake | 1793 | 0.01 mm | 0.0 / 0.0 | 11.4 mm | 0.00 mm |
| Rigify IK leg (IK foot control keyed sliding 150 mm, foot_L pinned) | rig IK | IK control `foot_ik.L` | **10** (+13 replaced keys inside the range removed) | **0.00 mm** | 80 mm (other joints) / **3.6 mm** (knee) | 23.4 mm (animation alone 5.0 mm) | 0.00 mm |
| | holders | blocked (generated) | | | | | |
| | bake | | 1793 | 1.9 mm (mean 0.4) | 0.0 / 0.0 | 23.7 mm | 0.00 mm |
| | Auto | rig IK | 10 | 0.00 mm | = IK | 23.4 mm | |
| tentacle T12, tip `t12.tip` pinned, base keyed 250 mm sideways | rig IK | no IK in the map | | | | | |
| | holders | IK constraint on `t12`, chain 12 (to the base) | **7** | **0.03 mm** | 242 mm / 207 mm (middle joints) | **238 mm** ramp 0, **48 mm** ramp 4 (animation alone 8.4 mm) | 0.00 mm |
| | bake | | 2393 | 0.07 mm | 0.0 / 0.0 | 9.1 mm | 0.00 mm |
| | Auto | holders | 7 | 0.03 mm | = holders | 238 mm | |

After each method "Remove baked keys and holders" leaves the curves identical to the state just before the hold (`curves_differing_after_removal` 0 in all rows) and no `PuppetHold*` object, no constraint. Findings: holders and rig IK write 7-14 keys against 1800-2400 for a bake and hold the pin to 0.04 mm, but they do not move the hips, knees or bend distribution the way the puppet's own solve does: the rest of the chain follows the animation (knee up to 153 mm, tentacle middle 207 mm different). The hold ends with a jump (the pinned part goes back to the animation in one frame: 320 mm plain, 238 mm tentacle); a 4-frame influence ramp spreads it to 64 / 48 mm per frame, which looks better; with ramp 0 the constraint switches at once. Rig IK on Rigify: 3.6 mm knee difference, the best match. A hand holder (chain 2) misses by 17.5 mm when the chest turns the shoulder out of the chain's reach (`b_wall.py`).

## Regression against v5.6

- `tests_headless.py` (`run_hl.sh`, both rigs: plain, Rigify ORG map): exit 0. Against v5.6's results (`tests\cmp_headless.py`): plain 853 leaves, 829 equal, **7 differ** (erratic flick, release-cap, pin-off fade and rest-equals-release: budget / timing dependent: e.g. hips feet pinned worst jump 131 -> 111 mm, loose vs released 0.70 -> 1.14 mm); Rigify 853 leaves, 817 equal, **9 differ**, all in the flick / release tests (one flick that was still pending at the end in v5.6 is settled now). Same kind and number as v5.6 against v5.5 (0 / 4 / 8); the runs overlapped with other processes. Nothing structural got worse.
- v5.6 pin rule (`q2_pins56.py`): all 12 checks PASS on plain and Rigify. Random undo / redo (`q6_random.py`, 20 x 30 ops): 121 checks per rig, 0 mismatches.
- Not rerun: the eight launch files (`q5_launch.py`), the mode / autokey / clamp regress set.

## What got worse than v5.6
- The press radius for a joint drag is 18 px instead of 90 px while *Drag by surface* is on (a press on the skin elsewhere is a surface drag); turn the switch off to get v5.6 back. A skin press near the far end of a bone still moves that child joint.
- The hint line is longer, the sidebar has three new boxes.

## What the frozen kit blocks
- Spreading a torso twist over the spine (a staged solver only calls the trunk for a position shortfall): the chest joint takes the twist alone on the plain rig.
- Rigify: pulling the chest with the hips pinned moves the hips 19.8 mm (kit pin slip), a Ctrl twist only 0.6 mm.
- Holders / IK do not reproduce the puppet's own distribution of bend over the chain.

## Skipped or not tested
- Anything in a real window: the GPU batches and depth offset, the sidebar and overlay on screen, mouse / timer rates.
- Holders on a generated Rigify rig with *Allow on generated rigs* (blocked in all tests), on a linked / overridden armature, rotation holders (Copy Rotation) and lock-only joints.
- Rig IK for an arm (only the leg), a pole control, a limb switched between IK and FK inside a range.
- "Bake when leaving the tool" end to end; the launch files with the new code; the surface drag on the variety rigs; surface drag on meshes with a subdivision modifier above level 0 (weights are read from the evaluated mesh; headless the subdivision level is 0).
- Section highlight of meshes with 100k vertices (the weight table is built with a Python loop over the vertices once: about 0.3 s per 100k estimated, not measured).
