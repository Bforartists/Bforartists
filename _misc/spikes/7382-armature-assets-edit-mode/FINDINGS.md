# #7382: armature assets in Edit Mode, shelf, mode entry and a bend point wizard

Build: Bforartists 5.3.0 (Blender 5.4.0 Alpha core). Headless runs: `-b -Y --factory-startup --python-exit-code 1`, GPU never initialised. Live runs: real windows, one at a time, `--factory-startup --enable-event-simulate`, private settings, simulated mouse and key events, screenshots, `--gpu-backend opengl` and `vulkan`, with the changed interface script swapped into the session (`tests\intree_swap.py`). Numbers come from `results\`, `logs\` and `screens\`.

## 1. Overview

The armature asset shelf now belongs to Armature Edit Mode, where an armature is built, and no longer needs a switch or covers the object and pose shelves. **Add > Armature > Armature Assets** opens it with a starter bone, a drop builds into that armature and leaves you in Edit Mode, and one Ctrl+Z takes the whole asset out. **Asset Edit Mode** sits in the mode list and the mode pie. For an armature that is no asset yet it starts a wizard of five steps in plain words, with the rig's own bones lit up as the answer to "where does it bend". Saved assets also work from an ordinary asset library of your own; the Asset Browser shows them but cannot do the smart drop. On the seven clean test rigs the wizard proposed every joint right (34 of 34); on seven harder rigs of a second check it got 12 of 28, each wrong one put right with one click. One limb per asset for now: other bones of the armature are saved with it, and the wizard says so. A rig builds in about 0.1 s on a light body and 0.5 to 0.7 s on a dense one. The wizard's own result does not always drop cleanly: chain assets on a biped, where there is no matching part, open the adjust mode with a fit that makes no sense.

## 2. For the artist

### 👀 What you see

- In Armature Edit Mode: a shelf with Arm, Leg, Spine and your own armature assets, also those in an asset library of your own (library selector on All or on that library). Object and Pose Mode have their usual shelves, without armature assets.
- **Adjust** in the tool settings bar when the active bone belongs to a built asset, and **Adjust Armature Asset** in the Rig tab of the sidebar, the tool shelf and the Armature Asset sub-menu. Both places are kept for now, so they can be compared by hand.
- A warning when the armature holds more than the one limb: how many bones will be saved with it.
- **Asset Edit Mode** under Edit Mode in the mode list, and in the mode pie.
- In the wizard: the rig dimmed, the bones that turn at the asked place lit orange, one line at the bottom of the viewport saying what to do, and Back, Next, Skip and Leave in the tool settings bar.
- Target highlight during a drag: a soft fill and one outline. The white edge lines are gone.

### 🖱 What you do

1. Shift+A, **Armature > Armature Assets**, drag a tile onto a limb, release. Ctrl+Z once undoes all of it.
2. Make your own: select a rig, choose **Asset Edit Mode**, pick a picture (Arm, Leg, Spine, Tail, Chain, or From this rig), confirm or click each bend, drag to try it, say where it attaches, name it, **Save Armature Asset**.
3. **Test** tries a drop on another model.

Enter is Next (on the name step it saves), Backspace or Ctrl+Z is Back, Shift+click in the attach step marks where something plugs in, Esc leaves to Asset Edit Mode with your answers filled in. **Armature Asset Wizard** (Armature Asset sub-menu, or **Wizard** in the Rig tab of the tool shelf) starts the wizard again.

### 🧩 The test rigs (both backends, same numbers)

| Rig | Joints | Clicks | Proposals right | Changed by the tester | Test drop on the biped |
|---|---|---|---|---|---|
| Hand-made FK/IK arm | 4 | 12 | 4 | 0 | builds at once |
| Tail | 7 | 15 | 7 | 0 | builds at once |
| Leg cut from Rigify (48 bones) | 4 | 12 | 4 | 0 | builds at once |
| Hind leg (one bend added) | 5 | 14 | 5 | 0 | builds at once |
| Wing | 3 | 11 | 3 | 0 | builds at once |
| Wing, "From this rig" | 3 | 11 | 3 | 0 | builds at once |
| Neck | 4 | 14 | 4 | 1, a deliberate wrong click | adjust mode (default shape) |
| New insect leg, 5 bends, zigzag, controls off the chain | 7 | 15 | 7 | 0 | adjust mode (shape guess) |

Clicks count the two on the mode list, one drag to try it, the name field and Save; typing the name is not counted.

These rigs are clean single chains, the ones the wizard was developed with, and several of their saved joints come from the same chain logic the proposals use. On seven other rigs of a second check:

| Rig | Proposals right | Clicks to fix |
|---|---|---|
| Arm with clavicle, twists, fingers, IK | 2 of 4 | 2 |
| Leg with gaps, mixed names | 1 of 4 | 3 |
| Arm with deform bones under own controls | 1 of 4 | 3 |
| Chest with two arms | 0 of 4 | 4 |
| Leg from rig generator 1 | 4 of 4 | 0 |
| Leg from rig generator 2 | 0 of 4 | 4 |
| Leg from rig generator 3 | 4 of 4 | 0 |

No place was out of reach, one click per wrong joint. "From this rig" gave another number of joints than wanted on all seven.

### 🗂 Libraries and the Asset Browser

- **Your own asset library:** a saved armature asset is self-contained (no linked libraries, no external files), so it can be copied, moved or renamed. In an ordinary library the Edit Mode shelf lists it and the drop builds it with the same fit as from the add-on's own folder.
- **Asset Browser:** shows picture, tag and library; no catalog, so it sits under All and Unassigned. A drag does not do the smart drop (see the table).

| Drag from the Asset Browser into the 3D View | Add-on on | Add-on off |
|---|---|---|
| Object Mode | plain armature object at the mouse, data linked; no fit, no binding | the same |
| Armature Edit Mode | nothing, "Only supported in object mode" | the same |

### ⚠ What is rough

- A chain asset dropped on a biped has nothing to be measured against: the insect leg came out as a line from head to toe in the adjust mode. It builds if you press Build, and the result is useless.
- One limb per asset: a chest with two arms becomes one asset with all of it, and the parts not on the chain come along distorted. The wizard warns; it cannot yet split them.
- Dragging armature assets in Object and Pose Mode is gone, by design.
- With the add-on off, the object shelf offers a saved armature asset as a plain object, and the Asset Browser does so with the add-on on too.
- The 3k sculpted arm is still often built the wrong way (see 3.3).
- The "not part of this limb" count also counts controls of the limb that nothing links to it (a pole or FK control without a constraint or driver to the chain).
- A dense sculpt is slow: 36 s for one arm on 198,000 vertices (3.7).
- The insect's offset control bones do not light up with a bend: only bones that start at the place do.
- In a split view at UI scale 1.25 with both side columns open, the sidebar covers the wizard's pictures and part of the bottom line. The buttons in the tool settings bar stay usable; close the sidebar (N).
- In Asset Edit Mode the object underneath is in Object Mode: the header menus and the shelf are Object Mode's.
- With the add-on on, the mode button is narrower and its text is cut off ("Edit Mo...", "Asset Edit Mo..."). With the add-on off it is as in the unchanged build.

## 3. Technical

### 3.1 Entry points

- Shelf: polls `EDIT_ARMATURE` only. The kit switch, its header button and the wrapping of the object shelf are removed.
- A drop in Edit Mode leaves Edit Mode, builds with the normal builder, enters it again with the new bones selected (all but the hidden weight hold bone), one undo step. The starter bone goes with the first build if untouched. The drop operator still works from Object and Pose Mode for scripts.
- Mode list and pie: a small menu class `VIEW3D_MT_object_mode` with `draw_hooks` and `label_hooks`.
- The standing **Adjust Rig** button on every built rig is gone from the bar. **Adjust** is there while the active bone belongs to a built asset (it acts on that asset), and **Adjust Armature Asset** and **Adjust Rig** are in the tool shelf, the sidebar and the menu.
- Operators are in the tool shelf's Rig tab and an "Armature Asset" sub-menu, properties in the sidebar, display options in a popover next to Overlays in Armature Edit and Asset Edit Mode.
- Not done: an "Armature Assets" button in the tool shelf's Add tab. That tab shows one armature icon, not a Single Bone entry to sit next to.

### 3.2 Interface script hunks (`intree\space_view3d.diff`, against the build's copy)

1. New class `VIEW3D_MT_object_mode` with the two hook lists.
2. `VIEW3D_HT_header.overlay_hooks` and the header mode button using the menu and the label hooks.
3. The overlay hook loop after the overlay popovers.
4. The mode pie calls the draw hooks.
5. `VIEW3D_AST_object.hidden_tags` and its test in `asset_poll`.
6. Registration of the new class.

Every hook is called through one guard: a hook that raises prints its traceback once and Blender's own drawing goes on. Without it, one raising hook blanked the header or emptied the mode list.

Each is marked `# BFA -` and does nothing while the add-on is off. `git apply --check --ignore-whitespace` against the current checkout passed (read only, nothing applied).

### 3.3 Which way is up

`bias.py` decides the root end in this order: a socket, the edited armature, the body, then the world (arm: root higher or nearer the centre line; leg: upper end; spine: lower end). For arms, what the body and the mesh say now comes before the edited armature: with a leg built first, an arm hanging at 75 degrees was turned round (14 of 16 right before, 16 of 16 after; the world-rule table below is unchanged). When it turns a result against mesh or name evidence, the adjust mode opens and says why. F still flips.

| Subject | Before | After |
|---|---|---|
| Skeleton arm | 3 of 27 aims right way up | 27 of 27 (3 of them measure only elbow to hand) |
| Female leg | 0 of 12 | 12 of 12 (world rule) |
| Robot arm / alien arm | 84 of 84 / 27 of 27 | unchanged |
| Arms on four bodies, legs on three, spines on four | 16/16, 12/12, 8/8 each | unchanged |
| Dense sculpted arm | 6 right, 4 wrong | 7 right, 3 wrong |
| 3k sculpted arm | 2 right, 8 wrong | unchanged |

The robot arm was right 84 of 84 before the rule too, so the upside-down robot arm seen by hand was **not reproduced**. F with a chest socket used to squeeze the arm to 55 mm and call it fine to build; it now reports the arm as too short from that socket.

The 3k sculpt is not a bias problem: the mesh finder measures only the hand (0.55 to 0.68 m of an arm of about 1.8 m), puts the root at the wrist and builds at once. It did so before this round and still does.

A last check after these changes found an arm hanging at 80 to 90 degrees rooted at the hand, because the hand is nearer the middle of the body than the shoulder; with own chest bones in the armature this was right before the change above and wrong after it. The body rule now gives no answer for an end that is clearly the lower one and not above the body's centre. Checked headless on the light body at 75, 80, 85 and 90 degrees with no other bones, after a leg and with own chest bones: all right; an arm raised 60 degrees stays right. The tables above are unchanged, except that the three wrong drops on the dense sculpt (hand only measured) now come in turned by the world rule with the adjust mode open instead of by the body rule; they are still wrong.

### 3.4 The wizard

`wizard.py` has five steps: what is it, where does it bend (one click per joint), try it, where does it attach, name (Enter saves). The preview uses the refit rule of the builder but only draws; the armature is never written during the steps (compared bone by bone after the drag). Preview computation: 0.03 to 0.11 ms per frame, 0.11 ms on the 48-bone leg (the calculation only). Frame rate of a real drag on the 48-bone leg (about 100 simulated moves in 4 s, drawn frames counted, one run per backend, second check): median 27.3 fps OpenGL and 27.8 fps Vulkan, slowest 5 % about 14 fps; the window without the wizard is nearly as slow. It varies with what else the machine is doing: the last run of the same test, on an idle machine, gave 58 fps OpenGL and 100 fps Vulkan median with 31 and 12 ms at the slowest 5 %. Headless (`w0_headless.py`): all rigs save, the preview at rest is within 0.0001 mm. "Skip" keeps the proposals and jumps to Try it.

Saved assets (second check, headless unless said): joints 0.0 mm from the clicked place on six rigs, 1.5 mm on the seventh; built on another body the joints are 0.0 mm from the preview, except the insect leg (32.9 mm, the adjust case); the IK tip stays within 0.05 mm of its target on five rigs; 14 built files reopened in plain Blender 5.4 keep rest pose and pose to 0.0 mm and keep the asset mark and tag. On the light biped a wizard-made arm put the joints 41, 11 and 76 mm (shoulder, elbow, wrist) from the body's marked places, the shipped arm 41, 28 and 19 mm.

### 3.5 What a second check found and what was changed

| Found | Change | Checked |
|---|---|---|
| Saving the file ended the wizard and dropped every answer | the wizard survives a save | live, both backends |
| With the add-on off the mode button looked different for everybody (29 of 29 pictures) | Blender's own call stays without a hook | 0 pixels differ in the header |
| A file saved in Asset Edit Mode kept Rest Position and In Front | own settings are written | live |
| **+** threw away the clicked joints | only an empty bend is added | live |
| The wizard swallowed the save warnings | shown in the wizard, on save and in Asset Edit Mode | live |
| With the tool settings bar hidden the wizard could not be finished | the Rig tab holds every step | live, Save by mouse |
| A drawn armature skipped the wizard; a draft could not restart it | both open the wizard | live |
| Other armatures in Edit Mode were thrown out by a drop | they stay | live |
| A raising hook broke the header or the mode list | guarded | live, 6 of 6 checks |
| A hanging arm turned round after a leg | order of the rules for arms | 16 of 16 |
| The whole armature became the asset without a word | warning with the number of bones; no splitting | headless and live |
| F on a chest socket counted a 55 mm arm as fine | "too short from this socket" | headless |
| The step title jumped from 2 to 4; Enter did not save at the name step; Rig tab labels cut off | five steps; Enter saves; shorter labels | live |

One test fault was also cleared up: the "first click does nothing on Vulkan" of the earlier record was a "scripts disabled" warning that opens on top of the start splash for a file with a script. One Esc closed the warning only, and the first click closed the splash. The tests press Esc twice.

### 3.6 Tests, and what is not checked

Run after the last change, on the final code:

- Live, per backend (OpenGL and Vulkan alike): 346 of 346 checks in 26 windows: menu add, drag, build, Ctrl+Z (E1 to E5, adjust inside Edit Mode), the wizard on all eight subjects and its navigation, the second check's scenarios (modes, edits, socket, save by mouse, frame rate, first click), Adjust from the bar by mouse, raising hooks, the warnings, the user library (also with the file moved and renamed) and the Asset Browser drag with the add-on on and off.
- Header with the add-on off, against the unchanged script loaded the same way: 29 pictures, none differs in any pixel, with the changed script and after the add-on was on and off, both backends.
- Headless: the sets of the earlier rounds and of this one pass. Against the round's first result files only timings differ, plus one file (`e0_edit_female`) that was older than the final code. `test_register.py` passes; on and off twice leaves only the asset library entry; hooks are 1 while on and 0 after.
- The start lines of TRY_ME: 20 self-checks (10 subjects, both backends) start and report ready.
- The logs of these windows hold no traceback other than those of the hooks the tests raise on purpose.
- Changed because of this round: `m3_module` (there is no kit switch to test), `t4_partedit` (enters Asset Edit Mode directly), the launcher. The live tests of the two earlier rounds were last run before the changes of 3.5, with a test-only switch (`tests\kit_shim.py`) and updated button places; they do not test the new entry and were not run again.

Not checked: a pen or tablet, macOS and Linux, UI scale 1.25 and split views for what changed in this round, the drivers of the generator 1 leg (36 of them are not valid in plain Blender; not compared with Bforartists), the Build of the adjust mode timed on the sculpt, Enter and Esc with the tool settings bar hidden, the display options popover on Vulkan.

Not tried: rigs with several chains, fewer than three joints, bone custom shapes in the wizard's drawing (it draws plain lines in the rest pose). Flat rigs (image cutouts, mesh cutouts, Grease Pencil) were not built or tested. Learnings only: the wizard's question (where does it bend) fits them; its proposals need a single bone chain; the drop finder measures limb-shaped meshes and has nothing for flat layers.

### 3.7 Where the time goes

A rig on a light body builds in about a tenth of a second or less (49 to 111 ms), on a 12,502 vertex body in about half a second to three quarters (459 to 719 ms), and on the 198,122 vertex sculpted arm in 36 s. Measured with `tests\d_time.py`: headless, the release path of a drop in Armature Edit Mode, the file opened again and the caches cleared before each run, median of 5 runs per case, `time.perf_counter`, stage times exclusive. Other programs were running on the machine. The total leaves out the drag preview and the redraw of the window. The dense body is the densest full body in the test folder; its reference file has arm joints only, so its leg and spine were aimed at fixed points on the thigh and trunk. The wizard leg is the 48-bone leg saved by the wizard.

| Stage (ms) | Arm light | Leg light | Spine light | Arm dense | Leg dense | Spine dense | Wizard leg light | Arm sculpt |
|---|---|---|---|---|---|---|---|---|
| Mesh vertices / bones | 666 / 14 | 666 / 22 | 666 / 10 | 12502 / 14 | 12502 / 22 | 12502 / 10 | 666 / 48 | 198122 / 14 |
| Read the asset file | 4.9 | 3.8 | 3.8 | 4.2 | 2.5 | 2.2 | 5.0 | 5.0 |
| Read the mesh | 3.1 | 3.2 | 2.9 | 50 | 40 | 41 | 3.2 | 317 |
| Find the limb | 6.4 | 5.7 | 4.5 | 48 | 36 | 30 | 6.6 | 109 |
| Fit (pole angle, refit) | 24 | 34 | 0.6 | 27 | 30 | 0.6 | 3.0 | 23 |
| Create bones | 0.4 | 0.6 | 0.3 | 0.6 | 0.5 | 0.3 | 3.2 | 0.4 |
| Constraints, drivers, pose settings | 1.2 | 1.3 | 0.1 | 1.0 | 0.8 | 0.1 | 13 | 0.9 |
| Mode switches | 8.2 | 9.6 | 3.4 | 13 | 6.6 | 3.3 | 24 | 29 |
| Mesh binding, weights | 26 | 28 | 25 | 577 | 425 | 372 | 37 | 35123 |
| Description, envelopes, rest | 1.6 | 2.4 | 1.6 | 8.3 | 6.8 | 6.6 | 9.4 | 102 |
| First evaluation | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 | 0.0 | 0.2 | 0.2 |
| Undo push (headless) | 1.7 | 1.9 | 2.0 | 2.3 | 1.0 | 0.8 | 3.5 | 2.5 |
| **Total** | **83** | **90** | **49** | **719** | **554** | **459** | **111** | **35654** |
| Total, fastest to slowest run | 69 to 121 | 83 to 99 | 42 to 54 | 636 to 803 | 529 to 602 | 441 to 483 | 103 to 126 | 33417 to 41170 |

What the big numbers are:

- **Mesh binding is most of the time on a dense mesh** (80 % of the dense arm, 98 % of the sculpt), but most of that is Blender's own bone heat (already C++): 394 of 516 ms of the binding call on the dense arm, 39.0 of 39.8 s on the sculpt (one run each, split by function). The add-on's Python around it (the weight limit near the part, clean-up and normalising) is about 270 ms on the dense arm and 1.2 s on the sculpt.
- The sculpt is bound at full resolution. The add-on has a low-resolution proxy bind for meshes above 40,000 vertices, but it is not used here: the guess for this object names it as a list of meshes, and the release code prepares the proxy only for a single named mesh. In the window this case opens the adjust mode first; its Build was not timed. Noted, not changed.
- Reading the mesh and finding the limb: 10 ms on the light biped, about 70 to 100 ms on the dense body, 0.43 s on the sculpt. The same work runs at the first hover of a drag.
- On light meshes the pole angle fit (24 to 34 ms for arm and leg; the spine has no pole and takes 0.6 ms) and the mode switches (3 to 10 ms, 24 ms for the 48-bone wizard leg) are a large share. Creating the bones themselves is under 4 ms everywhere.

Stages that would gain most from a native version (estimates of the gain, not measured):

1. **The weight work around bone heat**: up to about 270 ms of 719 ms on a dense body, 1.2 s on the sculpt. Bone heat itself does not get faster by porting; binding from a proxy would cut it.
2. **Reading the mesh and finding the limb**: up to 98 ms of 719 ms on a dense body, 0.43 s on the sculpt, and it is what the artist waits for at the first hover.
3. **Fit, mode switches and constraints**: 32 ms of 83 ms (arm), 44 of 90 ms (leg), 40 of 111 ms (48-bone wizard leg) on the light biped. Building on the edit data with a pole angle computed in place removes most of it.

No optimisation was done in this round.

### 3.8 Files

Test scripts of this round's changes: `live_adj`, `live_hooks`, `live_warn`, `live_ulib`, `live_ab`, `rv_*`, `a_userlib_*`, `f1_limb`, `f2_squeeze`, `d_time`.

`bfa_rigging\` new: `entry.py`, `bias.py`, `wizard.py`; changed: `__init__`, `shelf`, `drop`, `adjust`, `adjust_ui`, `partedit`, `partedit_ui`, `README.md`. `intree_base\`, `intree\` (script copy and diff). `tests\` new: `intree_swap`, `kit_shim`, `s2_register`, `s3_addon`, `b1` to `b7`, `e0_editmode`, `w_rigs`, `w0_headless`, `live_e*`, `live_w`, `live_wx`, `live_ui`, `live_pop`. `launch_user_window.ps1`. Nothing outside the work folder was changed.

### 3.9 Direction: built in when it ships

Decided during this round: the armature asset tools stay an add-on only while they are research. When they ship, they are built in: with the add-on off, a saved asset is still in the library but drops as a plain armature, and a mode entry that depends on a checkbox in the preferences reads as something broken. The planned order is: first the same Python as startup scripts, always on; then the native pieces one at a time, chosen from `NATIVE_NEEDS.md` and from the timing table in 3.7.

The rule for the code until then, so that the move is cheap: our logic in files of its own, which an upstream merge never touches; in upstream files only small marked hooks that are generic and do nothing unused (3.2); no change to file formats or core systems, so files stay loadable in Blender; code that reads easily from the Bforartists side.

In the published copy the add-on is `scripts/addons_core/bfa_rigging` and the hunks of 3.2 are applied to `scripts/startup/bl_ui/space_view3d.py`; the record folder holds only the diff.
