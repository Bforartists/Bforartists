# Review 1 of #7382: armature assets in Edit Mode, shelf, mode entry, bend point wizard

Build: Bforartists 5.3.0 (Blender 5.4.0 Alpha core). Headless: `-b -Y --factory-startup`, no GPU. Live: real windows, one at a time, 1300x800, factory settings, simulated mouse and keys, OpenGL and Vulkan. Other programs were running on the machine, which matters for the frame rates only. "Original" is the round as handed over, "patched" is the copy in `code_patched\`. Everything below is measured unless it says "read in the code" or "not checked".

## 1. Verdict

**Ready for hands-on with warnings, and better with the patch applied first.** The way in, the drop, one Ctrl+Z, and saved assets work on both backends. Two things in the original should not reach the hands-on: saving the file while the wizard is open throws the answers away, and the changed interface script alters the mode button for everybody, also with the add-on off. Both are fixed in the patch. The wizard's "all proposals right" does not carry over to realistic rigs: 12 of 28 joints (43 %) on seven rigs of this review, each wrong one put right with one click.

## 2. Holds

| Question | Result | Method |
|---|---|---|
| Headless numbers | 122 of 123 comparable result files identical | full rerun in a copy, files compared value by value |
| Root end | skeleton 3 to 27 of 27, female leg 0 to 12 of 12, robot 84 of 84 before and after | rerun, before and after |
| Shelf | armature asset shelf only in Armature Edit Mode, built-in shelves in five other modes | live, both backends |
| Drop | build, stay in Edit Mode, one Ctrl+Z, redo, second drop after the undo, arm added to a leg rig (36 to 23 bones on undo) | live, both backends |
| Own bones | an edit made just before the drop is kept, own bones are not selected after | live, both backends |
| Chest socket in Edit Mode | snaps, hangs from `spine_3`, joints 0, 7 and 14 mm from the body's, Esc builds nothing, one Ctrl+Z | live, both backends, without the test shim |
| Leaving Asset Edit Mode | to Edit, Pose and Object Mode, Tab, file load: no half state | live, both backends |
| Add-on switched off inside Asset Edit Mode or the wizard | armature visible again, no hooks, handlers or timers left | live, both backends |
| Saved asset, joints | 0.0 mm from the clicked place on six rigs, 1.5 mm on the seventh | headless |
| Saved asset, built on another body | built joints 0.0 mm from the preview for all but the insect leg (32.9 mm, adjust case) | headless |
| IK in the built rig | tip within 0.05 mm of its target after a move, on five rigs | headless |
| Plain Blender 5.4 | 14 built files: rest pose 0.0 mm, pose 0.0 mm, asset mark and tag kept | reopened in plain Blender |
| Builder's own live tests | mode entry, menu entry, moving about in the wizard, leg: pass on both backends | rerun, see 7 for the ones not rerun |

### Frame rate of the wizard's Try it (48-bone leg)

| | OpenGL | Vulkan |
|---|---|---|
| Mouse drag, median | 27.3 fps | 27.8 fps |
| Mouse drag, slowest 5 % | 73 ms (about 14 fps) | 69 ms (about 14 fps) |
| Whole window redrawn, dragging | 22.6 fps | 24.6 fps |
| Whole window redrawn, no wizard | 24.1 fps | 27.3 fps |

Method: about 100 simulated mouse moves in 4 s with drawn frames counted, and 60 forced redraws. The median is over the target of 20. The window without the wizard is nearly as slow, so the preview costs little. One run each.

## 3. Changes to the round's claims

1. **"Does nothing while the add-on is off" is wrong for the mode button.** All 29 comparison pictures differ from the unmodified script on both backends: "Object Mo..." instead of "Object Mode", no drop-down look, the tooltip loses its description. Cause: `layout.menu()` in a header draws a narrower title than `operator_menu_enum()`. FINDINGS says the cut-off text is how Bforartists looks; the unmodified script shows it in full. Patched: 0 of 29 differ on both backends. The control was the unmodified script loaded through the same swap; the swap alone also changes the header and sidebar, so it must not be compared with a plain start.
2. **"35 of 35 proposals right"** reproduces, on rigs the wizard was developed with. On this review's rigs:

| Rig | Right | Clicks to fix |
|---|---|---|
| Arm with clavicle, twists, fingers, IK | 2 of 4 | 2 |
| Leg with gaps, mixed names | 1 of 4 | 3 |
| Arm with deform bones under own controls | 1 of 4 | 3 |
| Chest with two arms | 0 of 4 | 4 |
| Leg from generator 1 | 4 of 4 | 0 |
| Leg from generator 2 | 0 of 4 | 4 |
| Leg from generator 3 | 4 of 4 | 0 |

   No place was out of reach. "From this rig" gave another number of joints than wanted on all seven.
3. **"Vulkan: the first click does nothing" is not a Vulkan problem and not a fault of the add-on.** The leg file holds a script, so a "scripts disabled" warning opens on top of the start splash. The test's one Esc closes the warning, the click then closes the splash. Seen in 6 of 6 Vulkan and 1 of 1 OpenGL windows, whatever the wait, and in the round's own leg test on OpenGL. Fix for the test: Esc twice.
4. The robot came out right 84 of 84 before the change too, so the reported upside-down arm was **not reproduced** with it. FINDINGS should say so plainly.
5. `e0_edit_female.json` is from before the final code (bind says "whole mesh", a rerun says "around the part").
6. `t8_fixround` passes completely once the missing file of the earlier round is in the folder.

## 4. Defects

### High

- **Saving the file ends the wizard and drops every answer**, without a message. Patched.
- **Mode button changed for everybody with the add-on off** (3.1). Patched.

### Medium

- A file saved in Asset Edit Mode opens again with the armature stuck in Rest Position and In Front. Patched.
- **+** in the wizard discards every clicked joint, the attach point and the plug places. Patched: only an empty bend is added.
- The wizard swallows the save warnings. A leg whose drivers read bones that are not in the file saved without a word; the built rig is 1.2 m off its rest pose (1.4 m at its own size, so the refit is not the cause). Asset Edit Mode shows this warning. Patched.
- With the tool settings bar hidden the wizard cannot be finished: Enter does nothing at the name step and no other place has Save. README says the buttons are in the tool shelf. Patched: the Rig tab holds every step.
- An armature drawn in Edit Mode and never left skips the wizard. Patched.
- "Armature Asset Wizard" in the menu opens Asset Edit Mode on an armature with a draft, so the wizard cannot be restarted. Patched.
- Other armatures in Edit Mode together with the target are thrown out of Edit Mode by a drop. Patched.
- **Not patched:** after a leg was built first, an arm hanging at 75 degrees is turned round (the edited armature outranks the body) and the adjust mode opens. Alone, or at 0, 45 and 65 degrees, it is right. Suggestion: let mesh and body evidence outrank the armature rule for arms.
- **Not patched:** the whole armature becomes the asset. On a chest with two arms, the chest and the second arm come along distorted, without a warning. Suggestion: a warning at the name step when bones hang outside the clicked chain.
- **Not patched:** a hook that raises breaks the 3D View header: the label hook blanks the whole header, the overlay hook takes away the shading buttons, the list hook empties the mode list (`screens\E_hook_raises_header.png`). Suggestion: guard the hook calls.

### Low

- F during a drag on a chest socket squeezes the arm to 55 mm and still counts as fine to build. Not compared with earlier rounds.
- Two joints on one place save without a word. The drop still builds; one joint does nothing. Patched as a warning.
- Skip with missing bends ends in Asset Edit Mode with "needs at least three".
- One bone gives senseless proposals. A file undo during the wizard leaves it on with the armature visible.
- The title jumps from step 2 to step 4 of 6.
- Rig tab labels are cut off at the default width ("Armatur...", "Adjust A...").
- Wizard picture and plug buttons had no icon. Patched.

### How a user reaches the two removed or hidden entries

- **Adjust Rig:** Rig tab of the tool shelf, Rig tab of the sidebar, Armature Asset sub-menu. Greyed out on a rig the kit did not build. Enough; the bar button is not missed.
- **Restart the wizard:** in the original, nowhere on an armature with a draft. Patched, through the entry that is already there.

Placement rules: operators in tool shelf and header sub-menu, display options in a popover next to Overlays, no icons on panel titles or sub-menus, highlight is a fill with one outline. Good, apart from the wizard's missing tool shelf buttons.

### Does the test shim hide something?

It puts the shelf back into Object and Pose Mode and keeps the wizard away for the older live tests. What a user really loses is the drag in Object and Pose Mode, which the round wanted. Socket snapping, F and Esc were only tested through the shim; they work through the real entry (section 2).

## 5. Code reading

- The interface hunks are small, marked with a reason and generic. The base copy equals the current checkout and `git apply --check` passes. Nits: a double blank line after `overlay_hooks`, very long comment lines.
- Module headers and why-comments are good. Nits: "A armature asset" in `contract.py`, unused `_accepts_get`, old "review patch:" remarks should become plain reasons before a pull request.
- Records are free of local paths and names, apart from the start lines in TRY_ME.

## 6. Patch

`code_patch\7382_second_check.diff`, 7 files, 142 lines added, 30 removed, applies to the round's folder and gives exactly `code_patched\`.

| Check | Original | Patched |
|---|---|---|
| Header pictures that differ, add-on off, per backend | 29 of 29 | 0 of 29 |
| Wizard survives Ctrl+S | no | yes, both backends |
| File saved in Asset Edit Mode keeps own settings | no | yes, both backends |
| Drawn armature opens the wizard | no | yes, both backends |
| Menu entry restarts the wizard | no | yes, both backends |
| Second armature stays in Edit Mode | no | yes, both backends |
| Clicked joints kept after + | 0 of 4 | 4 of 4 |

The headless set of this round gives the same results on the patched copy (17 of 17 files identical), and the round's own live tests for the menu entry, mode entry, wizard (OpenGL) and arm (Vulkan) pass on it. The wizard was saved by a mouse click in the Rig tab with the tool settings bar hidden. A first version refused two joints on one place; that broke a passing test and was wrong, so it is a warning now.

Still as before in the patched copy: Enter at the name step does not save, the Save button does.

## 7. Not checked

- The builder's live set of the two earlier rounds (55 windows per backend).
- UI scale 1.25 and split views.
- Pen input, macOS and Linux.
- Whether the robot is what the maintainer saw upside down.
- Drivers of the generator 1 leg: 36 are not valid in plain Blender; not compared with Bforartists.

## 8. Files

- `my\`: rigs, scripts and results of this review. `rerun\tests\rv_*.py`: the live scenarios.
- Removed after the review: the generated settings and temp folders and the second test copy with the patch in it.
- `screens\`: `E_mode_button_base_swap_patched`, `E_hook_raises_header`, `F_first_click_vulkan_splash`, `D_wizard_name_step_bar_hidden_before_after`, `H_rig_tab_original_top_patched_bottom`, `G_socket_drop_in_edit_mode`.
