# Review: #7178 round 3, the drag-and-drop rig kit as a `bfa_rigging` add-on prototype

Build: Bforartists 5.3.0 (Blender 5.4.0 Alpha core); plain Blender 5.4.0 Alpha daily for the re-open check. Live tests: 24 real windows, one at a time, each its own process started with `--factory-startup --enable-event-simulate -p 60 60 1300 800`, private settings and temp folders inside `review/`, a timer step machine that quits the window, a watchdog on that one process. 20 windows on OpenGL, 4 on Vulkan. Mouse and keys were simulated (`window.event_simulate`). Everything without a mouse ran headless (`-b -Y --factory-startup`, GPU never initialised). Every number below comes from a file in `review/results/` or `review/logs/`, made by the scripts in `review/scripts/`. These scripts were written for this review. The one thing taken from the builder's `tests/live_lib.py` is the shelf tile position (region x + 40 px, region middle - 2 px). The add-on was loaded read-only from the work folder. The patched copy is in `review/code_patched/`.

Subjects: the torso stand (`torso_socket.blend`), the light and heavy (clothed) bipeds, the A-posed female and male bodies, the sculpted arms (3k and 198k vertices).

## 1. Verdict

**Ready for the hands-on, with warnings. The tester will most likely see it work this time.** Round 1 and round 2 failed on one thing: the shelf. That now works in real windows on both backends:

- With the kit on, our shelf is the active one and the "Part Arm" tile is drawn.
- A drag from the tile starts the drop operator. The preview draws, and the release builds.
- This held on the stand's socket and on bare arms: light biped (front, 3/4, top), heavy biped through its shirt, A-posed female (front, 3/4, side) and the 3k sculpt.
- Ctrl+Z as a key event removes the build in one step, and Ctrl+Shift+Z brings it back.

Subjects where the hands-on should succeed: the stand, and the upper arm or forearm of the light biped, the A-posed female and the 3k sculpt.

Six warnings belong in the try-me sheet. The ones an artist meets in the first minute come first:

1. **After a release you see almost nothing.** The new bones lie inside the mesh, and the armature is not drawn in front. All you see is a small IK handle beyond the hand, plus the status-bar line "Built Arm.L ...". After two rounds that "did nothing", an artist may take this for a third failure. Screenshots: `screens/r7light_opengl_arm_front_after.png`, `screens/r1_opengl_03_after_release.png`.
2. **In every fresh window, the first drag from the tile did not start when it was the window's very first click.** This happened in 5 of 5 such windows. Once anything else had been clicked first, every first drag started: 15 of 15 windows. This is probably a simulation artefact, but that is not proven. Advice for the sheet: click once in the viewport before the first drag.
3. **A drop on the hand builds a whole arm inside the hand, and the preview is green.** This happened in 51 of 53 found hand drops over four bodies. The builder's grid had no hand aim.
4. **Legs mostly do not work.** With the cursor on the thigh, the patch grows over the whole body, so the preview shows orange and nothing is built. This happened in 16 of 20 drops on the light biped and 20 of 20 on the heavy one, and in the live window too. The shin works: 20 of 20, hip 18 / 36 mm, knee 38 / 37 mm.
5. **A drop on a socket or near the shoulder shows a green patch spread over the chest.** The build itself is right. On the wrist socket, the green patch covers the forearm, while the part is built beyond the wrist.
6. **Disabling and enabling the add-on in one session leaves the shelf empty.** It says "No assets found", and no drag is possible until a restart.

The review patch fixes four defects that touch the hands-on directly:

- The user's own vertex groups were wiped.
- The "mesh bound (whole mesh)" report was wrong.
- A drop in Pose Mode ended in Object Mode.
- F during one drag also flipped the next drop.

It also fixes a fifth: a character turned around in the scene got its elbow bent forward.

## 2. Holds (builder's number, then the review's)

| Claim | Builder | Review (file) |
|---|---|---|
| Kit on: our shelf active, tile drawn; kit off: object shelf back | both backends | both backends, also after a build (`results/live_r1_*.json`); the tile is in `screens/crops/r1_kit_on_shelf.png` |
| Start event of a drag / of a click, `context.asset` at invoke, library route | `LEFTMOUSE`/`PRESS`; `LEFTMOUSE`/`RELEASE`; False; CUSTOM "Rig Kit Parts" | the same on both backends (`logs/win_r1_*.out.txt`, `results/live_r5_*.json`). Code reading: `AssetDragController::on_drag_start` calls the drag operator with no event, so invoke sees the window's event state (the press) |
| Socket drop on the stand, joints | 0.0 / 6.5 / 12.7 mm, bones 17 to 30 | 0.0 / 6.5 / 12.7 mm headless (`results/h2_stand_R.json`); live 17 to 30 bones, the part asset not in the scene, no draw handler left, both backends |
| One undo removes the build | `ed.undo` | Ctrl+Z as a key event over the viewport: 30 to 17 bones; Ctrl+Shift+Z: back to 30 (both backends) |
| Light biped front and 3/4 | 52 / 35 / 23 mm | 52.2 / 35.0 / 23.2 mm live, front and 3/4, OpenGL and Vulkan (`results/live_r7light_opengl.json`, `live_r7lightpatched_vulkan.json`) |
| A-posed female | 9.9 / 11.5 / 12.9 mm | 9.9 / 11.5 / 12.9 front; 5.1 / 13.8 / 14.0 at 3/4; 5.1 / 14.1 / 13.7 side; 13.3 / 24.1 / 16.2 top view (`results/live_r7female_opengl.json`) |
| Sculpt 3k builds | built | built from front and 3/4, the patch covers the arm (`screens/r7sculpt_opengl_sculpt_front_mid.png`) |
| Wheel and F during a drag | arm 4 joints to chain2 5; F moves the root | the same on the socket and on a bare arm; the F preview moves the yellow root marker to the hand (`screens/crops/r9_flipped.png`) |
| Esc, right button, release over shelf / sidebar build nothing | yes | yes; also release over the shelf header, toolbar, header, outliner, properties editor, timeline, navigation gizmo: 0 bones, 0 objects, 0 handlers (`results/live_r2_opengl.json`, `release_over`) |
| Second part on the wrist socket | 13 bones, root on the hand bone | 30 to 43 bones on `Arm:DEF-hand.R` (both backends); the part is 13 cm long: deform bones 28.6 / 19.5 / 37.2 mm, a small arm out of the hand (`screens/r5_opengl_04_wrist_zoom.png`) |
| Click, then click builds | yes | yes (43 to 56 bones), both backends |
| OpenGL and Vulkan look the same | green counts equal in 12 of 14 pairs | 5 own pairs: 0 of 374,400 pixels differ by more than 40 levels in 4 pairs, 26 in one; green counts equal in all 5 |
| Far vertices still after a bare-mesh build | 0 of 463 (light), 0 of 6,158 (female) | 0 of 463, 0 of 6,158, 0 of 2,775 (heavy), 0 of 476 (stand) when the IK hand moves 35 % toward the shoulder (`results/h2_*.json`) |
| IK bends backward | share 1.0 bipeds, 0.995 stand, 0.65 female | 0.926 light, 0.915 heavy, 0.924 stand, 0.615 female (another pose: hand moved 35 % toward the shoulder) |
| Description valid | valid | 10 ids on a new rig, 25 on the stand, none duplicate, all references resolve |
| #7179 operators on a built arm | switch 0.001 mm / 0.02 degrees; IK limit 8.8 to 10.1 degrees with a turned forearm | to FK 0.0 mm / 0.0 degrees; to IK 0.002 to 0.017 mm / 6.5 to 7.9 degrees (forearm turned 0.7 rad), all four subjects |
| Save, reopen in plain Blender `-Y` | 0 text blocks | 0 text blocks, 3 to 9 drivers all valid, moving the IK hand deforms 136 / 1,749 / 1,396 / 154 vertices (`logs/h3_blender_*.log`) |
| Registers and unregisters cleanly twice, polls restored | M3 | direct twice and through `addon_utils` twice: both built-in polls and `asset_poll` back to the original functions, library removed, property gone (`results/h4_package.json`) |
| Nothing touches the GPU at import | stated | importing the package loads no `gpu` module |
| The object shelf never offers a part | stated | its wrapped `asset_poll` answers False for a tagged object, True for a plain one |
| Launcher self-check | KIT READY on both backends | run from a copy inside `review/launcher_check/`: `KIT READY subject=stand ... backend=OPENGL` and `subject=light ... backend=VULKAN` |
| Shoulder offset on T-posed bipeds | 41 to 52 mm | 52.2 (light), 41.3 (heavy) |

## 3. Changes (claims that are wrong, overstated or unproven)

1. **"A simulated drag started only when the first moves after the press were small (6 px); a single large first jump did not start it."** (FINDINGS 3.2, NATIVE_NEEDS 4, TRY_ME). The size of the first move does not matter. What matters is whether the press is the first click in the window.
   - A first drag failed in 5 of 5 fresh windows that had no click before it, whatever the gesture: one 450 px jump, a jump plus 1 px, 6 px steps, small steps with a pause.
   - Every later gesture started, in the same windows, at every size tried:
     - a single direct 450 px jump;
     - first moves of 20, 40, 80 or 150 px;
     - 3 or 10 moves queued in one event-loop tick;
     - a 60 Hz "hand" approach and press: 14 of 14.
   - In `results/live_r3_opengl.json`, 27 of the 28 drags started; the one that did not was the first.
   - With one click in the viewport first, the first drag started in 15 of 15 windows (`results/live_r4click_opengl.json`: 12 of 12).
   - Over all windows, more than 100 later drags started and 2 did not. Both failures were in one window (`logs/r2_opengl.log`), and one of them then turned the release into click-to-place mode.
   - Code reading of `interface_handlers.cc`: the drag threshold is `min(WM_event_drag_threshold, UI_UNIT_Y / 2)`, 3 px for a mouse by default, measured as a Manhattan distance. In the waiting-for-drag state, the tile's handler is a window-level modal handler, so it sees a move of any size. A fast real drag should therefore start (inferred, not checked by hand).
2. **"cursor on the limb: 16 wrong of 257 found"** (FINDINGS 3.3). This holds only for aims that avoid the hand. The review's grid had 4 bodies, both sides, aims at the shoulder, upper arm, forearm, hand, thigh and shin, and 10 ray directions per aim (`results/h1_*.json`).
   - Upper arm, forearm and shoulder aims with the first hit on the arm: 10 wrong of 177 found. That matches the builder.
   - Hand aim: 51 wrong of 53 found (light 5 of 6, heavy 10 of 11, female 17 of 17, male 19 of 19). Each is a green arm built inside the hand, shoulder about 210 to 490 mm off.
   - With the hand included: 61 wrong of 230 found (27 %).
3. **"The wrong ones here are mostly not green wrong arms but the torso found as a long limb"** (FINDINGS 3.3). The torso found as a limb *is* shown green. This happened on the light biped (2 shoulder-aim drops, 0.96 to 0.98 m long, root nearest the other side's hip or shoulder) and on the male body (2 drops, 0.98 to 1.00 m). `max_length` is 1.4 m, so a torso shorter than that passes.
4. **"The 198k-vertex arm is refused after 1 to 2 s"** (FINDINGS 2, TRY_ME step 8). It is not always refused. Of 4 seeds along the arm, 2 were found (green, 0.83 and 1.01 s per drop) and 2 were refused after 2.0 s (`results/h5_sculpt.json`). The builder's own M1 also says 4 of 12 found, so the summary sentence contradicts its own table.
5. **"Built ..., mesh bound (whole mesh)"**, the report after a bare-mesh drop (seen live, `screens/r1_opengl_03_after_release.png` and `screens/r7light_opengl_arm_front_after.png`). The binding is not the whole mesh. New weights are on 137 of 666 vertices (light), 1,396 of 4,466 (heavy) and 1,752 of 12,502 (female). Patched: the line now reads "around the part: 137 of 666 vertices".
6. **"Press the bone-icon toggle at the right end of the 3D View header"** (FINDINGS 2, TRY_ME). The toggle is visible only when the 3D View is wide. In the test windows (3D View 1,080 px wide), the header ends before the toggle; only the sidebar button remains (`screens/crops/b_l2_header.png`). In the launcher's 1,500 px window it is visible (`screens/crops/b_launcher_header.png`).
7. **"Release builds ... mode restored"** (task description 3.4; not claimed by the builder for Pose Mode, which was "not checked"). A drop made in Pose Mode builds correctly, but it leaves the user in Object Mode. Seen live on both backends. Patched.
8. **"The elbow is placed toward the character's back (+Y; all test files face -Y)"** (TRY_ME). The assumption is stated, but it is world +Y, not the character's own frame. Turning the light biped 180 degrees in the scene gives a backward share of -0.912 (the arm bends forward) and an elbow error of 47.5 mm instead of 35.0 (`results/h2_light_rot180_L.json`). Patched to use the object's rotation: +0.926 and 35.0 mm.
9. **Round 2 comparison.** The headline "A-pose female 10 / 11 / 13 mm against round 2's 70 / 108 / 21" is fair for the upper-arm aim. The review gets 5 to 13 mm shoulder and 11 to 24 mm elbow over front, 3/4, side and top views. The comparison does not hold for the hand aim (above), and legs were in neither grid.

## 4. Defects the builder's tests did not show

Most severe first. "First minute" means an artist meets it at once.

1. **First minute. After the release, the built rig is invisible.**
   - The new armature is not drawn in front, and all deform and FK bones lie inside the mesh.
   - In front view only the IK handle beyond the hand and a pole marker show (`screens/crops/r1_after_arm.png`).
   - Not patched; this is a design choice, for example draw new armatures in front or select and frame the new bones.
2. **First minute. The first drag in a fresh window does not start** (section 3.1). Probably a simulation artefact, but the risk is the same failure the tester saw twice. A cheap safeguard is one sentence in TRY_ME.
3. **First minute. A drop on the hand builds a whole arm inside the hand, shown green** (section 3.2).
   - Live on the light biped: "on limb (23 cm, root: body)", shoulder 491 mm off.
   - On the female body: 326 mm (`screens/r7light_opengl_hand_front_mid.png`, `results/live_r7female_opengl.json`).
   - The patch stops at the wrist, and `min_length` (18 cm) lets a hand through.
   - Not patched.
4. **The user's own vertex groups are wiped by a bare-mesh drop.**
   - `bind_mesh` scales or removes *every* group of the vertices outside the falloff, not only the new bones' groups.
   - A group on all vertices (a modifier mask, a pin group) lost its weight on 529 of 666 vertices (light), 10,750 of 12,502 (female) and 3,070 of 4,466 (heavy).
   - Ctrl+Z restores it, but nobody would notice.
   - Patched: 666 of 666, 12,502 of 12,502 and 4,466 of 4,466 kept.
   - The same test also showed that a vertex with only a user group counted as "has heat weights" in the zero-weight fix. That is patched too.
5. **Legs: the thigh is not found** (section 1, warning 4; `results/h1_light.json`, `h1_heavy.json`; live `screens/r7light_opengl_leg_front_mid.png`). Also, an arm part built on a shin uses the arm's bend hint (toward the back), but a knee bends forward. Not patched (design: a leg part).
6. **F carries over to the next drop.** `WindowManager.bfa_rig_flip_root` stays on after the drop, so the next drag starts flipped, with the root at the hand. Live: `flip_property_after_drop: true` (`results/live_r9_opengl.json`). Patched: F holds for one drag (`live_r9patched_opengl.json`: false). The sidebar checkbox still sets a lasting default.
7. **A drop in Pose Mode ends in Object Mode** (section 3.7). Patched (`results/live_r5patched_opengl.json`: mode POSE after the drop).
8. **Disabling and enabling the add-on in one session leaves an empty shelf.**
   - After `unregister()` and `register()`, the kit switch is still on: its stored value survives.
   - Our shelf is active, but it shows "No assets found", and 3 of 3 drags fail (`screens/r6_opengl_02_after_reregister_3s.png`).
   - `asset.library_refresh` in the shelf region (poll True, FINISHED) and switching the shelf's library do not help (`results/live_r8_opengl.json`).
   - The library itself is listed. The cause was not found, so it is not patched.
   - A restart fixes it (inferred from the fresh windows).
9. **Misleading pre-highlight on socket drops.**
   - The patch grown from the shoulder seed covers a piece of the chest about 20 x 25 cm (measured on the screenshot, 265 px per metre; `screens/crops/r1_mid_arm.png`).
   - On the wrist socket, the green patch lies on the forearm while the part is built beyond the wrist (`screens/crops/r5_wrist_mid.png`).
   - The ghost bones are a white line with joint dots. The diamonds are about 2 px wide at a full-body zoom, so they read as a line, not as bones.
   - The hot socket's double ring sits under the yellow root marker and shows as a thin cyan rim. The other sockets' blue rings are clear.
10. **Clothes do not follow.** On the heavy biped, the shirt, trousers, shoes and hair keep no weights and move 0 of 1,236 / 1,334 / 996 / 278 vertices when the arm moves, so the arm comes out of the sleeve (`results/h2_heavy_L.json`). The drop through the shirt itself works (41.3 / 38.7 / 30.3 mm). This is expected for a prototype, but TRY_ME does not say so.
11. **A socket with nothing under it, and no `bfa_rig_socket_dir`, builds the arm straight up** (direction 0.0 / -0.05 / 0.999, along the spine socket bone's +Y; `screens/r5_opengl_08_socket_alone_mid.png`). The launcher sets the direction for `-Subject stand`, so the hands-on is not affected. Any other rig is.
12. **Enable order.** If the pose library add-on is enabled after ours, its shelf is not wrapped (`results/h4_package.json`). Reloading the modules without unregistering first (a developer's reload) makes `unregister()` raise, and the built-in shelves stay wrapped for the session (`results/live_r6_opengl.json`).
13. Minor: the side view along a T-posed arm (light, heavy) gives orange ("no centre line", "15 cm long"). That is honest, but in that view the arm cannot be dropped on.

## 5. Code reading

- **Shelf wrap (`shelf.py`).** The current form is a closure with exactly `(cls, context)` and is safe. It was called live hundreds of times on both backends, with no crash. Originals are kept per class and put back with `setattr` or `delattr`, and a second wrap is refused. Two weaknesses:
  - `_saved` is module state, so a module reload without unregister loses it (defect 12).
  - The wrap only reaches classes that exist at register time.

  The comment marks the wrap as a prototype measure, and NATIVE_NEEDS entry 1 has the native fix. The pose library works again with the kit off: its wrapped poll returns the original's answer. The part never shows in the object shelf, but it is still visible in an Asset Browser showing "All", where the plain drop of an object still applies (not checked live).
- **Drag start path.** `AssetViewItem` with a drag operator selects on click, and `on_drag_start` calls the operator with the region-window context and no event (`asset_shelf_asset_view.cc`). The add-on finds the viewport under the mouse itself (`view3d_under_mouse`). Two 3D Views work: the drag went from the left view's shelf into the right view, and the preview draws in both.
- **Recipes are evaluated with `eval`** (`build._ev`, empty `__builtins__`). The recipe strings come from the part asset's custom property `bfa_part_recipes`. An emptied `__builtins__` is not a sandbox, so a part file from someone else could run code without the auto-run check. This is acceptable in a throwaway prototype. The native design should keep recipes as data.
- **`tube.with_root`** re-plans the joints on a socket drop without the bend hint. The IK still bends backward (0.924) thanks to the pole fit, but the comment in `apply_bend_hint` does not cover this path.
- **`BFA_RIG_OT_drop_part`** has `REGISTER` and `UNDO` but no `execute`, so Repeat Last and the redo panel cannot re-run it (not checked live).
- **Conventions.**
  - Every Python file starts with the SPDX line. The JSON recipes cannot hold one.
  - The header comments say why, except `drop.py`'s module docstring, which still said "round 2", named `tube.py` and `build_part.py`, and listed classes that live in `shelf.py`. Fixed in the patch.
  - Operator buttons have icons: Place Part, Remove Last Built Part, and the #7179 buttons.
  - Panel titles and labels have none. The "Flip root end" checkbox is drawn before its label. The words are plain.
- **Leftovers.**
  - `bfa_rigging/parts.blend1` sits next to `parts.blend`.
  - `drop.get_cache` prints one line per mesh cache on every drag (console noise; the task description asked only for invoke and finish lines).
  - `build.load_recipe` leaves its file open.
  - Blender ignores `PYTHONDONTWRITEBYTECODE`, so the live runs write `__pycache__` into `bfa_rigging/` (the review removed the one its own first run made).
- **Reads only the description?** The #7179 operators worked on rigs that only the kit built, all four subjects. A full trace of what `ops.py` reads was not repeated.

## 6. Patch

`review/code_patch/review_patch.diff` (143 lines; `build.py`, `drop.py`, `limb.py`), applied to the copy in `review/code_patched/bfa_rigging/`. Every change is marked `review patch`.

| Change | Before | After (re-run on the copy) |
|---|---|---|
| `build.bind_mesh`: the falloff and the zero-weight fix touch only the new bones' groups | user group kept on 130 of 666 (light), 1,589 of 12,502 (female), 1,358 of 4,466 (heavy) | 666 of 666, 12,502 of 12,502, 4,466 of 4,466 (`results/h2_patched_*.json`) |
| `build.bind_mesh`: true report | "mesh bound (whole mesh)" | "mesh bound (around the part: 137 of 666 vertices)", seen live on Vulkan (`logs/win_r7lightpatched_vulkan.out.txt`) |
| `limb.object_hint`: bend hint in the body object's frame (also in `drop.socket_only_tube`) | turned 180 degrees: backward share -0.912, elbow 47.5 mm | +0.926, elbow 35.0 mm; unturned bodies unchanged (52.2 / 35.0 / 23.2, female 10.7 / 10.6 / 12.5) |
| `drop.build_from_state`: back to Pose Mode after a Pose Mode drop | mode OBJECT after the drop | mode POSE (`results/live_r5patched_opengl.json`) |
| `drop`: F holds for one drag | flip still on after the drop | off after the drop; the flipped build itself is unchanged (root 180 mm from the wrist reference, as before) |
| `drop.py` module docstring | stale (round 2 names) | current |

Regression on the copy:

- The live acceptance window (`live_r1patched_opengl.json`) passes all 10 checks: shelf, socket build, Ctrl+Z, Ctrl+Shift+Z, kit off.
- The bare-mesh window on Vulkan (`live_r7lightpatched_vulkan.json`) gives the same joints and the same orange and green results as the unpatched run.
- A refresh of the shelf listing for defect 8 was tried, made no difference, and was left out of the patch.

## 7. Not checked

- A drag by a real hand. Everything was simulated, so whether the first-click failure (defect 2) is an artefact is inferred, not proven.
- The cursor shape after a drop (not in screenshots); the status bar hints were back to normal in the after-release screenshots.
- Plain Blender in a window (only the headless reopen).
- The 198k sculpt in a window, where a 1 to 2 s search would block the drag.
- UI scale other than 1, other graphics hardware, Mac, Linux.
- The Asset Browser drag of a part.
- Repeat Last / F9 on the drop operator.
- Male body live (headless grid only).
- The second-part-on-wrist with a hand mesh under the cursor.
- The same-surface-point spread across views (by construction; not re-measured).
- `ops.py` reading only the description (operators re-run, code not re-traced).

## 8. Files

All paths are relative to the review folder.

- `REVIEW.md` (this file).
- `scripts/`:
  - `rwin.ps1`: window launcher, one process, watchdog on its PID, `-Patched` loads the copy.
  - `rlive.py`: step machine and helpers.
  - `r1_stand.py` to `r9_wheel_f.py`: live tests.
  - `run_head.sh`, `h0_inspect.py` to `h5_sculpt.py`: headless.
  - `crop.py`: picture crops.
- `results/`:
  - `live_<test>_<backend>.json`: 20 live result files.
  - `h1_<body>.json`: finder grid.
  - `h2_*.json` and `h2_patched_*.json`: builds.
  - `h4_package.json`, `h5_sculpt.json`.
- `logs/`: one log per live test, the windows' console output `win_*.out.txt`, and the headless logs `h1_*`, `h2_*`, `h2p_*`, `h3_blender_*`, `h4`, `h5`.
- `screens/`: live screenshots `<test>_<backend>_<step>.png`; `screens/crops/`: enlarged crops that were looked at.
- `code_patch/review_patch.diff`, `code_patched/bfa_rigging/`.
- `launcher_check/`: a copy of the launcher with its own logs and the two self-check screenshots, so the builder's folders were not written.
- `tmp/h2_*.blend`: the saved builds used for the reopen check.
- `userres/`: private settings folders.
