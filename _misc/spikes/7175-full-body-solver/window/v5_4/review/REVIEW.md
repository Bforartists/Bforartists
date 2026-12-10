# Review of v5.4 (Puppet Pose window edition): independent check

Reviewer's runs were all headless (`-b --factory-startup`, a fresh user-resources folder per run, copies of the rigs in `review\rigs`). No window was opened and no process was touched. Scripts are in `review\scripts`, raw results in `review\out`, logs in `review\logs`, and the proving patch in `review\code_patch`.

## Verdict

**Plain biped: it can go to the animator now**, with the two warnings in the TRY_ME notes below (pins follow a hand edit, and one Ctrl+Z after going back to the tool).

**Rigify: not yet.** One of the three fixes, `read_pose(clamp=False)`, makes things worse on Rigify. When any joint of the rig sits outside the map's limits (19 % of the Rigify drags in my random sessions, after ordinary hand edits), the drag either does nothing at all or the out-of-limit limbs snap 43 to 123 mm in one frame. The new "pins from the rig" capture also pulls pinned hands and feet up to 150 mm on the first frame whenever the rig is stretched. A small window-only patch fixes both, and the numbers below prove it: it restores the v5.3 behaviour and keeps the pins exactly on the markers. Open it for the animator on Rigify after must-fix 1 to 4.

Undo itself (claim 1) is solid: 330 random undo/redo checks gave 0 mismatches.

## What I checked, and the claims

| Claim | Result |
|---|---|
| 1. Pins travel with undo | **True.** 60 random sessions (30 per rig, 780 operations per rig: drags, pin/lock on and off, clear, Reset, tool switches, hand edits, cancels, with 10 sessions in Auto key) gave 330 undo/redo checks. Pose (every channel), pins and key counts were exact every time (difference 0.0), and the undo handler ran every time. **Gaps:** finding 3b (one Ctrl+Z after going back to the tool) and finding 4 (after File > Revert / Open). |
| 2. Leaving the tool | **Works mechanically.** With the real tool detection (no patching), bones and the meta-rig are hidden and given back in Pose, Object and Edit Mode and with the Move tool (`out\mode_rigify.json`). **The "pins follow" default is a problem** (finding 3). The hidden state can stick or be saved into the file (finding 5). |
| 3. Rigify pin offset | **The pin now equals the marker (0.0 mm), but the fix is the wrong one** (findings 1 and 2). The builder's own test 21 shows it: in 5 of 7 Rigify cases the 100 mm chest drag moved **0.0 mm** (`results\headless_rigify.json`, `worst_moved`). That is a frozen drag, not a held pin. |
| 4. Generic launcher | **OK.** It kills nothing (only its own PID, and only with the self-test flag), runs no autoexec (`--factory-startup`, no `-y`), and always works on a fresh copy. Relative paths in a launch file and source paths with spaces resolve correctly. All 5 variety launch files load headless and pass prepare, one drag and an undo. Small issues are in finding 8. |
| 5. Buttons above the list, TRY_ME | Buttons confirmed in the screenshots. TRY_ME needs corrections (see "TRY_ME vs measured"). |
| Kit byte-identical | **Confirmed.** `puppet.py`, `solver\*.py` and `ORIGIN.txt` hash the same as `v5_3\code` and `v5_3_window\code`, and so do all other unchanged files. |
| `tests_headless.py` both rigs | Rerun on copies (`review\out\th_*`). Every number matches the builder's within timing noise. |

## Findings (most severe first)

### 1. MUST FIX: `read_pose(clamp=False)` freezes or snaps the Rigify drag whenever a joint is outside the map's limits

- **Cause:** `puppet_window.py:223` hands the solver an unclamped start pose. The solver clamps every joint after every step (`solver\solve_puppet.py:213`, `_apply` → `S.clamp(rv)` on the whole body). On the first step all out-of-limit joints snap, the cost goes up, and the step is rejected (`solve_puppet.py:641-644`). The damping grows to its cap and the solver returns the start pose. Nothing moves until the drag error outweighs the snap, and then everything snaps at once.
- **Measured** on Rigify (`out\clamp_rigify_{v53,v54,patch}.json`). Each start is a hand edit; the drag is on the *other* hand (or hips with both feet pinned):

| start (hand edit) | v5.4: small 10 mm drag | v5.4: hips 100 mm down, feet pinned | v5.4: 200 mm drag | v5.3 and patch |
|---|---|---|---|---|
| right arm turned 115° back | **moves 0.0 mm** (dead) | **0.0 mm** (dead) | first 2 frames dead, then a 43 mm jump of unrelated joints in one frame; right forearm snaps 26 mm | 10.0 / 97.7 / 199.6 mm; unrelated joints 0 mm; the arm stays as the animator posed it |
| deep crouch (knee 20.7° past its limit) | **0.0 mm** | **0.0 mm** | a **123 mm** jump in frame 1; the right toe moves 105 mm while the left hand is dragged | 10.0 mm; unrelated 0 mm |
| head turned 80° (4.2° past) | stutters 2 frames, then 1.6 mm | stutters 2 frames, then a 13.7 mm jump | ok | smooth |
| Rigify `hips` moved 100 mm sideways | hand drag of 112 mm: **0.0 mm** | — | — | 111.3 mm |

- **This happens often.** In the random sessions, 44 of 232 Rigify drags (19 %) started outside the limits after ordinary ±23° hand edits (`out\undo_random_rigify.json`, `viol_deg`).
- **"Do no harm" is broken in v5.4:** a large drag pulls joints the animator did not touch back into the limits (an arm 26 mm, a crouched leg 105 mm). v5.3 and the patch leave them as posed (violation after release unchanged: 114.9°, 20.7°).
- **Still fine:** a touch (press without moving) writes nothing in every start, in v5.4 too (channels changed 0.000).
- **Plain biped:** not affected (the automatic map's limits were not exceeded by any start I tried; clamped and unclamped reads are equal).

### 2. MUST FIX: pins are captured in rig space but held in the solver's space, so pinned joints jump when the two differ

- **Cause:** `puppet_window.py:250-252` (toggle), `:163-168` (finish) and `:266-267` (recapture) store the rig's joint position. `:85-86` and `:147-150` give that position to the solver unchanged. The solver works in its own model of the body: rest bone lengths, and clamped angles in v5.3. The writer is relative (rig change = solver change since press), so a pin must be held at its rig place **plus the press offset of its joint**. Without that offset, the first frame pulls the pinned joint by the whole offset.
- **Measured** (`out\pinframe_rigify_{v53,v54,patch}.json`): pins on both hands, both feet and the head are placed after the hand edit, then the hips or chest is dragged.

| start | v5.4 pinned joint pulled (first frame) | v5.3 | patch |
|---|---|---|---|
| Rigify `hips` moved 150 mm down (spine stretched 112 mm) | **149.6 mm** (hands), 50 mm (feet, head) | 3.6 mm | 3.6 mm |
| Rigify `chest` moved 80 mm forward | **16.8 mm** | 1.7 | 1.7 |
| IK legs, `foot_ik.L` pulled 150 mm down (stretched leg) | **76.6 mm** (pinned foot) | 4.6 | 4.7 |
| rest pose / plain biped (any) | ≤ 1.8 mm | ≤ 1.8 | ≤ 1.8 |

- **The patch** (`review\code_patch\puppet_window.py`, diff in `puppet_window.diff`, about 8 lines) does three things. It reads the rig clamped again (v5.3). It computes the per-joint press offset (solver pose minus rig) in `Drag.__init__` and adds it to every pin given to the solver (`__init__` and `sync`). It draws the dots, the drag line and the target in rig space (solver pose minus offset), so the dots no longer jump at press. Pins are still captured from the rig, so pin = marker = 0.0 mm (test 21, `_worst_pin_vs_rig_mm` 0.0).
- **Proof:** it fixes findings 1 and 2 in every case above. `tests_headless.py` runs on it with the same numbers as v5.4 elsewhere, and on Rigify test 21 the chest drags move again (0.9 mm instead of 0.0) with slip ≤ 0.9 mm. 24 random undo sessions on it gave 124 checks with 0 mismatches, no pinned joint moved more than 1.8 mm, and no limit violation.
- **Not tested:** the patch's drawing changes in a window.

### 3. MUST FIX (design): "pins follow a hand edit" loses planted feet, and one Ctrl+Z afterwards brings back stale pins

**a. Follow is all or nothing.** `puppet_window.py:806-807`: if *any* joint moved more than 0.5 mm, *all* pins are recaptured. `out\hand_{rigify,plain}_v54.json` shows the two cases:

| case | what the tool does | what an animator expects |
|---|---|---|
| A. foot moved on purpose (its leg control turned, or `foot_ik` moved) | the foot's pin follows (505 mm FK, 170 mm IK); the next drag holds the new place (0.0 mm FK; **18.8 mm slip in IK**) | ✔ follow |
| B. body moved by hand (Rigify `torso` / plain `Hips`), feet pinned, **legs in FK** (the default Rigify start, and every plain rig) | the rig drags the feet along (128 mm); **both pins follow; the planted place is lost by 128 mm**. The builder's own screenshots `*_v54_tool_4_back_to_puppet.png` show exactly this: "pins moved … (324 mm)" | the feet stay planted (that is what a pin is for) |
| B with IK legs | the feet do not move, the pins stay (0.1 mm) | ✔ |

**b. The undo step in between has stale pins.** The re-entry pushes its own step ("Puppet pins follow the posed rig", `:807`) on top of the Move tool's step. That Move-tool step has the **new pose with the old pins**. One Ctrl+Z after going back to the tool lands there, and the next drag yanks the pinned joints back in one frame: **505 mm** (case A FK), **167 mm** (A IK), **128 mm** (B FK). The random sessions hit this on their own (plain, seed 0: 261 mm).

**c. The same stale state comes from other directions.** A pin placed on frame 20 and dragged on frame 1 (Auto key, animated foot) pulled the foot **158 mm** and keyed it (`out\autokey_*_v54.json`). Moving bones with G/R or the N panel while the puppet tool stays active is not detected at all (read in the code, not run).

**d. You cannot see it:** pin markers are drawn on the joint (`:676-682`, `marks()` at the joint's screen position), never where the pin holds. A stale pin looks exactly like a good one.

**Suggestion:** one rule in one place. At press (`Drag.__init__`), after undo (`_after_undo`) and on re-entry, any pin more than about 2 mm from its joint is "away":
- draw it where it holds, with a thin line to the joint;
- recapture it automatically only when its own limb's controls changed (the map's `plan()` items give control → joint);
- if it was moved only by its parents (case B), keep it planted and say so ("2 pins are 128 mm from their joints: drag to plant them again, X to drop").

Never start a drag with an unseen gap. Drop the extra undo push; the check at press makes it unnecessary.

### 4. MUST FIX (cheap): after File > Revert or File > Open, pins stop following undo

- **Cause:** the `undo_post`, `redo_post` and `depsgraph_update_post` handlers (`:852`) are not `@persistent`, so Blender removes them on every file load. The 0.2 s timer is persistent and `CORE.ready` stays True with the old pins.
- **Measured** (`out\file\file_rigify_revert.json`): after a revert, place a pin, drag the foot, Ctrl+Z, and the pin is **150 mm** from the foot. The next hand drag moves the foot **150 mm**. That is the v5.3 bug back, silently.
- Running `register()` again fails ("already registered") after `CORE.setup` has already wiped the pins. `unregister()` leaves the timer running.
- **Fix:** mark the handlers `@persistent`, and add a `load_post` handler that rebinds the Core or switches it off when the map's armature is missing. Remove the timer in `unregister()` (`bpy.app.timers.unregister(_watch)`).

### 5. SHOULD FIX: the hidden meta-rig can stick, and it is saved into the file

**a. Undo re-hides it** (`out\file\file_rigify_undo_hide.json`). Tool active (meta-rig hidden), drag, pick the Move tool (meta-rig back), Ctrl+Z: **the meta-rig is hidden again and stays hidden**. Object hide flags are part of the undo state. `C.bones_hidden` is False, so nothing gives it back, and entering and leaving the tool again does not help either, because `:817` only hides (and remembers) armatures that are not hidden yet.

**b. Saved into the file** (`file_rigify_save.json` → `file_rigify_load.json`). If the file is saved while the tool is active, the meta-rig is stored hidden. Reopened without the tool, it is still hidden. The bones overlay off is saved in the screen too. Headless loads always reported the overlay on, so whether it comes back off with Load UI is **not proven**.

**c. Opening another file** while the bones are hidden runs `hide_set(False)` by *name* on the new file's objects (`:823-827`). Read in the code, not run.

**Fix ideas:** remember "hidden by puppet" on the object itself (an underscore ID property) and give it back on `save_pre` / `load_pre` / `undo_post`. Or hide only the bones overlay (UI data, never undone) and leave the other armatures alone.

### 6. NICE: the pin property in the user's file

- The name `puppet_pins_v54` shows in Object Properties > Custom Properties as a string: 490 bytes for 4 entries, **5.7 KB** for 20 joints with location and rotation. A leading underscore (`_puppet_pins`) hides it from that panel. Compatibility with plain Blender is fine (a plain string ID property).
- **A previous session's pins come back.** `setup()` starts with no pins, but Ctrl+Z back to the file-as-loaded step loads that file's saved pins (4 pins reappeared, consistent with that pose; `file_rigify_load2.json`, with the loaded step emulated headless). Choose one behaviour: load them at start, or ignore or delete them.
- If the write fails (a linked or non-editable rig), `load_pins` finds no property and **wipes all pins on every undo** (`:283-289`). Read in the code, not run.

### 7. Why the "Rigify `hips` → 150 mm off" happens (it is not a kit limit)

- Rigify's `hips` control moved by hand stretches the spine (DEF-spine.002 is 112.5 mm longer). The puppet's model uses rest lengths (`live_lengths` is off by default, `puppet.py:316`, `:442`), so the model's upper body sits 150 mm from the rig.
- The drag itself is right: the hand moves 111.7 of 111.8 mm. But during the drag the dots and the drag line are drawn from the model (`puppet_window.py:229`, `:688`), 150 mm off the character. After release, the red line says "the rig could not follow … 150 mm", because the kit compares rig and model absolutely (`puppet.py:1459-1461`), although the relative write did follow.
- With v5.4 pins placed after such an edit, the pull is real (finding 2: 149.6 mm).
- The `torso` advice is right: torso moves the spine rigidly (0 stretch, 0 offset).
- A 100 mm *sideways* `hips` move also puts a joint 6° past its limit, so the next drag is dead (finding 1).
- The patch fixes the dots and the pull. The false red line needs the kit to measure relative to press. `live_lengths: true` in the map is worth one try (not tested).

### 8. NICE: launcher details

- **Spaces in its own folder.** `launch_user_window.ps1:15-16` hard-codes `$Work` and the exe path, and `:63` passes an argument array to `Start-Process`, which joins it with spaces and no quotes. It works today because `$Work` has no spaces. If the kit is copied under a folder with spaces, Bforartists gets broken paths (shown with the dry-run copy `review\scripts\launch_dry.ps1`). The source blend, map and launch file may contain spaces: they are fine.
- **Notes are cut at 6 lines** of 110 characters (`puppet_window.py:656`). 4 of the 5 variety launch files lose their warnings: arp, mixamo, quadruped and rigcreator show about 650 of 1003 to 1320 characters, cut in the middle of "Avoid …" / "Know before you start …".
- **`pins.default` is ignored.** The quadruped notes say "the four paws are pinned by default", but the window starts with no pins (`Core.setup`, `:189`). The same holds for every map's `pins.default`.
- Per launch file (headless, on a copy; `out\launch\launch_*.json`):

| file | blend + map | armature | prepare | drag + undo |
|---|---|---|---|---|
| arp | ok (26 joints) | found | ok | 80 mm, undo exact |
| mixamo | ok (27) | found | ok | 80 mm, undo exact |
| quadruped | ok (36) | found | ok | 79 mm, undo exact |
| rigcreator | ok (27) | found | ok | 80 mm, undo exact |
| tube | ok (13) | found | ok | 0.8 mm: my test dragged along the chain axis, the documented "nothing moves" case; not a launcher issue |
| relative `launch.json` (blend + map relative, spaces) | ok | found | ok | ok |
| relative `..\..\` blend + `map: auto` | ok (30) | first armature | ok | 80 mm, undo exact |

  None of the blends links libraries or relative images, so the session copy breaks no paths.

### 9. NICE: small UI and state details

- Labels are cut in the sidebar: "Hide rig bon…tool is active" and "Select the Pup…l in the toolbar" (all screenshots).
- The Move tool's redo panel covers the key-hint line after going back to the tool (`*_tool_4/5`).
- A pin switched on during a drag that is then cancelled stays, but no undo step holds it, so it vanishes after any undo/redo (`cancel()`, `:176`).
- After Ctrl+Z the overlay still shows the last drag's numbers and the last message (`*_undo_3_after_ctrlz.png`).

## Must-fix list (in order)

1. Apply the patch idea (findings 1, 2): clamped read, pins given to the solver with the press offset, overlay drawn in rig space. It is proven headless (`review\code_patch`).
2. Pins vs hand edits (finding 3): follow only pins whose own limb controls changed, keep the others planted and visible, check pin-vs-joint at press and after undo, drop the separate undo step. At minimum, draw stale pins where they hold.
3. Persistent handlers plus `load_post`; remove the timer on unregister (finding 4).
4. Do not leave the meta-rig hidden after undo or in a saved file (finding 5).

## Nice-to-fix

- Underscore name for the pin property, and one behaviour for pins saved in the file (finding 6).
- Notes: more lines, or a sidebar box. Honour `pins.default` or fix the quadruped notes. Quote the `Start-Process` arguments or use one argument string (finding 8).
- Shorter labels, stale overlay messages, cancelled mid-drag pin (finding 9).
- Kit: measure "could not follow" relative to press; try `live_lengths` for the stretchy Rigify spine (finding 7).
- Test quality: the builder's test 21 cannot tell a held pin from a frozen drag (six pins, then a chest drag that can barely move). Report the dragged joint's travel next to the slip.

## TRY_ME vs measured

| TRY_ME says | Measured |
|---|---|
| "After Ctrl+Z the state is exactly what it was … 0.0 mm" | True in 330 random checks, except one Ctrl+Z after going back to the tool (stale pins, 128 to 505 mm jump) and after File > Revert / Open. |
| "a pinned joint that was moved meanwhile takes its pin along" | All pins are recaptured when any joint moved more than 0.5 mm. Feet that the FK rig dragged along lose their planted place (128 mm; 324 mm in the builder's screenshot). |
| "the pose you made by hand is read from the rig" | True, but on Rigify the next drag can be dead or snap (finding 1), and pins placed afterwards are pulled up to 150 mm (finding 2). |
| "Marker, pin and rig joint agree to 0.0 mm … the feet no longer jump on the first drag" | Pin = marker by construction. In the builder's own test, 5 of 7 Rigify drags moved 0.0 mm. Pinned feet and hands jump 17 to 150 mm after spine or leg stretch. |
| "Moving the Rigify hips control … next drag starts up to 150 mm off; use torso" | The cause is spine stretch against the rest-length model (display and red line only). With pins it becomes a real 150 mm pull in v5.4. A 100 mm sideways hips move kills the next drag. The torso advice holds. |
| Not mentioned | The pins property is saved in the .blend; the meta-rig can stay hidden (undo, save); notes are cut at 6 lines; the pin marker never shows where the pin holds. |

## Not tested

- Anything in a window: real mouse, overlay drawing (including the patch's drawing changes), the real undo stack with its "Original" step (emulated headless), two main windows or several 3D views, the bones overlay after reload with Load UI.
- Library-overridden or linked rigs, and the pin property write on them.
- Rigify in IK beyond the stretched-leg case; `live_lengths: true`.
- Moving bones with G/R/S while the puppet tool stays active (read in the code only).
- Actually starting a window with the launcher (dry run only; the variety launch files were loaded with `window_setup.prepare` headless).
- The variety rigs with poses outside their limits (finding 1 was measured on Rigify and plain only).
