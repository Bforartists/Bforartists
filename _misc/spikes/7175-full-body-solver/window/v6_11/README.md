# Puppet Pose window edition v6.11 ("one tool for body, face, hands and bendy bones"), its spec and its reviews (tracker task #7175)

Research prototype in Python, not a Bforartists feature. This folder is the next published step of the window tool record in [`../README.md`](../README.md) after window v6.6 ([`../v6_6/`](../v6_6/README.md)). The rounds v6.7 to v6.10 were work steps in between and are not published on their own; what they brought is in this folder.

Three levels: [1. Overview](#1-overview), [2. For artists](#2-for-artists), [3. Technical details](#3-technical-details).

**State: built and tested with simulated mouse and key events in a real window (self-quitting), on nine test rigs. No hands-on verdict for this version yet.** The results are in [section 2](#results-per-rig). Four independent reviews are in [`review/`](review/). The fourth, of the final build, confirms the earlier findings as fixed and the merge as complete, and finds **one new blocker and ten should-fix items, most of them in Release Blend**. They are not fixed in this copy; see [Open after the fourth review](#open-after-the-fourth-review).

## 1. Overview

**What and why.** Until v6.6 the window tool was a body tool: you drag a joint or the skin and the body follows like a puppet. Faces, fingers and bendy bones were separate experiments with their own buttons and their own habits. v6.11 joins them into **one tool with one set of gestures**. You hover the skin and it lights up the part that will move; you drag, and the body, the face control, the finger or the bendy bone follows the mouse. The same gestures work everywhere: drag moves, Ctrl-drag rotates, Alt-drag twists, Ctrl + right drag scales, Alt + right drag bends, Shift held before the press smooths. A **Level** (Ctrl + wheel) says how big a part you grab, up to **Full Body** (grab anything, the whole body follows). The goal is a pose tool that is fast and fun, stays stable and works with one hand or a pen.

**Where it stands.** On all nine test rigs the acceptance runs finish with 0 failed checks, except two Bend profile checks on `body_female` (known, see below). The animation side (keys, contacts, Release Blend, bake) was run on `body_male` and `mixamo_male`. What did not run, and the open problems, are listed in [section 2](#what-did-not-run) and [section 3](#3-technical-details). The big open point: the tool still needs a hand-made map for the Rigify bodies. Only the automatic map works on any rig.

**The spec.** [`SPEC_puppet_pose_v6_11.md`](SPEC_puppet_pose_v6_11.md) (revision 3) says what the tool must do, number by number, for the people who will build it in C++. Read its sections 16 ("what the port must not copy") and 17 ("open questions") first.

## 2. For artists

### What is new since v6.6, in plain words

1. **One tool.** Faces and fingers used to need a different button. Now you just hover the skin: the face, the fingers, the hands and the body all answer to the same gestures. Fingers are part of the body solver ("Hands: Puppet" in Puppet Options), so a pulled fingertip moves the hand and the arm too. "Hands: Controls" uses the rig's own finger controls instead.
2. **Level and Full Body.** Ctrl + wheel changes the size of what you grab, from the smallest control under the mouse to the broadest. At the top is **Full Body**: grab the face and the whole head moves, grab a finger and the hand moves. Page Up / Page Down do the same as the wheel, Home goes back to the automatic level.
3. **Six gestures, one table.** Move, Rotate, Twist, Scale, Bend, Smooth, plus **Fine** (Shift during a drag: a quarter of the mouse travel, no jump when you press or let go). The header buttons do the same for people with a pen. If your keymap uses a gesture for navigation (for example Alt + drag to orbit), navigation wins: the tool leaves that gesture alone, drops it from the hint line and keeps it on its header button.
4. **Bend.** Alt + right drag on a bendy arm or leg bows the whole chain (upper arm, forearm) so the grabbed skin point follows the mouse. Backspace straightens it.
5. **Scale.** Ctrl + right drag scales the part under the mouse. The children keep their size, and the solver reads the new lengths at the next press, so later drags land where the mouse is.
6. **Right click opens the tool's own menu** (pins, locks, contacts, Level, Elastic), on a joint, on skin and on empty space. This replaces the pie menu and the hover badges. It also works on the Blender keymaps.
7. **Puppet Options** (header, far right): Hands, Mirror, Auto key, keys and bake settings, skin drag. The soft limits slider, the solver choice and some other settings are gone from the screen; the tool uses fixed values (soft limits 0.5). The wheel is navigation again during a drag.
8. **Two highlight looks.** Soft (a gradient) and Crisp (the same gradient with a firm outline, with a Tightness slider). Both are in Overlays > Puppet.
9. **Contacts got three fixes.** The first key of a held joint holds the pose from the start of the animation. P keys only what the contact needs, not the whole rig. **Release Blend** (default 3 frames) is meant to ease a joint back to your own pose when a contact ends. It is the weakest part of this round: the fourth review found that in the normal way of working (P or O to end a contact) it has no visible effect yet, see [Open after the fourth review](#open-after-the-fourth-review).
10. **Starting again is fast.** Leaving the tool and coming back (another tool, Tab out and in) reuses the scan of the character instead of redoing it: 17 to 185 ms instead of 3 to 5 s on the Rigify bodies.

### Results per rig

Window run of the shared acceptance checks, simulated events, final build. Cells are `ok / failed`. The full lines are in [`results/`](results/) (one file per run, only the `MT|` result lines). Parts: **A** body drag, pins, fingers, Elastic, mirror; **I** press priority and Level; **SC** scale; **marry** early body and face checks; **merge** finger limits and Reset; **polish** Level, Full Body, Ctrl + wheel, Page Down, Home; **C** jaw drag, Smooth, Backspace, header; **BB** Bend; **F** face, finger and undo checks; **U** UI trim, Fine, wheel, right-click menu, Esc, first-key hold, Release Blend; **err** error handling and restart. A dash means the part did not run on that rig (see below). The `look` checks (highlight and gizmos) are counted on top of `marry` and are listed in the files.

| Rig | A | I | SC | marry | merge | polish | C | BB | F | U | err | all ok | all failed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `body_male` | 32/0 | 8/0 | 44/0 | 11/0 | 12/0 | 26/0 | 27/0 | 54/0 | 29/0 | 37/0 | 3/0 | 283 | 0 |
| `body_female` | 32/0 | 8/0 | 44/0 | 11/0 | 12/0 | 26/0 | 27/0 | 52/**2** | 29/0 | 37/0 | 3/0 | 281 | **2** |
| `body_male_real` | 32/0 | 8/0 | 44/0 | 11/0 | 12/0 | 26/0 | 27/0 | 54/0 | 29/0 | 37/0 | 3/0 | 283 | 0 |
| `body_female_real` | 33/0 | 8/0 | 45/0 | 11/0 | 12/0 | 26/0 | 27/0 | 54/0 | 29/0 | 37/0 | 3/0 | 285 | 0 |
| `biped_light` | 4/0 | 2/0 | 41/0 | 5/0 | 0/0 | 26/0 | 19/0 | 48/0 | 18/0 | 32/0 | 3/0 | 198 | 0 |
| `biped_heavy` | 33/0 | 8/0 | 45/0 | 5/0 | 12/0 | 26/0 | 19/0 | 54/0 | 20/0 | 32/0 | 3/0 | 257 | 0 |
| `mixamo_light` | 4/0 | 2/0 | 39/0 | 3/0 | 0/0 | 26/0 | 17/0 | - | 4/0 | 31/0 | 3/0 | 129 | 0 |
| `mixamo_male` | 33/0 | 3/0 | 44/0 | 3/0 | 11/0 | 26/0 | 17/0 | - | 4/0 | 31/0 | 3/0 | 175 | 0 |
| `tube_arm` | 1/0 | 0/0 | - | 5/0 | 0/0 | 25/0 | 19/0 | 32/0 | 20/0 | 12/0 | 3/0 | 117 | 0 |

Small counts are normal: a part only runs the checks that fit the rig (no fingers, no face, no bendy bones). A skipped check is printed in the file as `skip` or `info`.

**The two failed checks (`body_female`, Bend).** On the upper arm, at the start and at the end of the chain, the far third of the chain moved 15 % and 16 % of the near third's peak. The check wants less than 15 %. The bend itself works. The same drag passed on the other rigs. In earlier runs the same code sometimes passed on this rig, and nobody found why.

**Runs on one or two rigs only** (also in `results/`):

| Run | Rig | Result |
|---|---|---|
| `H`: the gestures on five keymap setups, plus a user-keymap part | `body_male` | 132 ok, 0 failed |
| `L`: Crisp outline | `body_male` | 13 ok, 0 failed |
| `K`: first-key hold, scoped keys, Release Blend, bake (two parts) | `body_male` | 18 + 12 ok, 0 failed |
| `K`: same | `mixamo_male` | 18 + 11 ok, 0 failed |
| `K` hand-and-fingertip release measurement (measures only, no checks) | `body_male` | 0 checks, numbers in the file |
| `RE`: re-entry without rebuild | `body_male` | 48 ok, 0 failed |
| `R2`: exit paths | `body_female_real`, `mixamo_male` | 17 ok, 0 failed each |
| `AN`: animation pass, two shots (contacts, scrub, bake) | `body_male` (A and B), `mixamo_male` (A) | 7 ok each, 0 failed; the measurements are in the files |
| `SC` and `U` repeat runs | four rigs each | same results as in the table |

![The idle tool: header, tool shelf and sidebar](pictures/01_idle_header_and_sidebar.png)

*Puppet Pose active on `body_male`: the header with the gesture modes, Level and Elastic, the Puppet tool shelf, the sidebar legend of the gestures.*

![Crisp hover on the chin](pictures/02_hover_crisp_with_outline.png)

*Crisp style: the part that takes the grab is filled and has a firm outline.*

![Soft hover on the chin](pictures/03_hover_soft.png)

*Soft style, same spot: a gradient, no line.*

![Scale drag on the forearm](pictures/04_scale_drag_forearm.png)

*Scale mode on the left forearm of `body_male` (factor 2.5 in the test).*

![Bend drag on the upper arm](pictures/05_bend_drag.png)

*Bend on the upper arm: the whole chain is lit orange, the part the drag changes is blue.*

![Full Body level](pictures/06_full_body_level.png)

*Level at 100 % = Full Body: a press on the face takes the whole head.*

![The right-click menu](pictures/07_right_click_menu.png)

*Right click on the hips: Level and Elastic, pins, locks, contacts, clear.*

![The Puppet Options popover](pictures/08_puppet_options_popover.png)

*Puppet Options (cropped to the 3D view).*

### What did not run

- **Bend part (`BB`) on the two Mixamo-style rigs.** They have no bendy bones.
- **Scale part (`SC`) on `tube_arm`.** The scale checks look for an arm and a leg joint set; the tube has neither, so they were skipped.
- **The long variants.** `I` ran without its long measurements I3 (pins exact under Elastic), I4 (restore on exit, restart) and I6 (timings): the result line says so (`V611I_FULL` not set). `SC` ran the short set of scale factors (0.5, 1.5, 2.5) and parts, not the full set (`V611SC_FULL` not set).
- **`merge` on `biped_light`, `mixamo_light`, `tube_arm`:** 0 checks. These rigs have no finger hinge joints to check.
- **No hands-on try** of this version, no real mouse, no pen, no HiDPI screen, only Bforartists 5.3.0 (Blender 5.4.0 Alpha core) on Windows. Emulate 3 Button Mouse cannot be seen by simulated events.
- **No test rigs beyond these nine.** A quadruped, a rig with only an NLA layer, driven channels and several armatures in one scene were not tried.

### Known problems (shortened from the spec)

1. **Maps.** The Rigify bodies and bipeds use a map file that was made for each. Only the automatic map is rig-agnostic. What replaces the authored maps is open.
2. **Bend near the ends of a limb** saturates: the grabbed point ends 37 % or 65 % short on `body_male` (start of the upper arm) and on `tube_arm` (elbow). The test accepts it only because the bend knob is at its limit.
3. **Hinge elbow.** A Ctrl rotate along the view axis on the forearm of a hinge-mapped elbow turns the upper arm (11 deg) and hardly the forearm (0.3 deg) on `biped_light`. Is that wanted?
4. **Hips drag with pinned feet** misses the pointer by 10 to 12 px (26 to 30 px with a scaled thigh).
5. **Scale** only checked for factors up to 2.5; non-uniform scale, shear, a press on the palm and limbs in IK are untested.
6. **Contacts still need a bake** for playback without the tool: on `body_male` the foot was 203 mm and the hand 424 mm off without it. Where contacts should live is undecided (keys on a bone property or a layer).
7. **Release Blend** costs about three times a held frame on the first visit (400 against 130 ms). Playback of a whole walk with it was not measured. Where it is stored and its maximum (24) are open.
8. **Re-entry cache** is keyed by name: renamed rigs, same-named rigs, two armatures in one scene and File > Open in a window are untested.
9. **First start** takes 3.8 to 5.5 s on the Rigify bodies and a drag step 46 to 58 ms. The proposed targets for C++ are 1.5 s and 8 ms.
10. **Right press cancels a drag** and a right drag without a modifier does nothing on the Blender keymaps. Both are accepted, not confirmed. A pen's barrel button is untested.
11. **Blender's own Pose context menu** is not reachable while the tool runs; the tool's menu replaces it also on empty space.
12. **Settings do not show on a duplicated window.** A native tool settings region would fix it.

The full lists are sections 17 ("Open questions for the port") and 18 ("Unverified") of the spec.

## 3. Technical details

**Try it:** [`TRY_ME.md`](TRY_ME.md) (start, every gesture and key, the keymap table, the switches, what to test). **What is not here:** [`NOT_INCLUDED.md`](NOT_INCLUDED.md) (the rig files and where to get them). **Files:** [`KIT_FILES.txt`](KIT_FILES.txt).

**Contents of the folder**

| Path | What |
|---|---|
| `code/` | the whole tool and its tests: `puppet_window.py` (window, tool, keymap), `face_grab.py` and `face_bridge.py` (hover, picking, face, finger and bend drags, header, menu), `puppet*.py` (rig reader, contacts), `solver/` (the body solver with soft limits), `bend2.py`, `scale_sync.py`, `re_cache.py`, `v611_*.py` (gestures, keys, Release Blend), the test files `*_test.py`, two rig maps in `maps/` and the tool icon |
| `maps/` | the rig maps the launcher loads (`map_<rig>.json`) and `launch_tube_arm.json` |
| `launch_user_window.ps1`, `try.ps1` | the launchers (start a separate Bforartists window with its own settings folder) |
| `t.sh`, `tsc.sh`, `u.sh`, `k.sh`, `h.sh`, `l.sh`, `t_re.sh`, `t_x.sh`, `anim.sh` | the test runners: each opens a self-quitting window on one rig |
| `make_tube_arm.py` | builds the `tube_arm` test file |
| `SPEC_puppet_pose_v6_11.md` | the behaviour spec, revision 3 |
| `review/` | `REVIEW.md`, `REVIEW_2.md`, `REVIEW_3.md`, `REVIEW_4.md` (independent reviews of the merged build, its fixes, the polish pass and the final build) |
| `results/` | the final run logs, result lines only |
| `pictures/` | eight screenshots |

**How the tests work.** Each `*.sh` runs `try.ps1` with `-SelfTestSeconds`: the window drives the tool with simulated mouse and key events, prints `MT|` lines and quits itself. `t.sh <rig>` runs the whole shared set (about 13 minutes per Rigify body). Other lines: `tsc.sh` (scale only), `u.sh` (UI trim), `k.sh` (keys and release), `h.sh` (gestures on five keymap setups), `l.sh` (Crisp outline), `t_re.sh` (re-entry), `t_x.sh` (exit paths), `anim.sh` (animation pass). The scripts write into `logs/` and `screens/` next to them.

**The four reviews** (all read-only; findings kept, wording cleaned for publication):

- [`review/REVIEW.md`](review/REVIEW.md): the merged build. Blocker B1: Ctrl + wheel could not leave Full Body (exact cause found, fixed later).
- [`review/REVIEW_2.md`](review/REVIEW_2.md): the fixes of the first review and the new Bend and scale code.
- [`review/REVIEW_3.md`](review/REVIEW_3.md): the polish pass: removed settings, gestures and keymaps, first-key hold, Release Blend.
- [`review/REVIEW_4.md`](review/REVIEW_4.md): the final build. The findings of the third review are fixed and no merge hunk was lost; one new blocker and ten should-fix items remain open.

### Open after the fourth review

Read from the code and the final logs, not reproduced by a run. Nothing here is fixed in this copy.

1. **Blocker: the bake can keep an old blend on a newly keyed frame.** The bake decides what to redo from pose values only. A key with the same value pasted inside a release window (stepped blocking) is not seen: the bake says "up to date", the live view shows the key, plain Blender plays the old blend.
2. **Release Blend has no visible effect in the normal way of working.** Ending a contact with P or O keys the held pose on the off frame, and the rule "your own key wins" then treats that key as yours, so the release stays a cut. The test only sees a blend after deleting those keys by hand. This needs a design decision: which keys count as the animator's.
3. **"Your key wins" works per control, not per chain.** On an FK limb a keyed foot under a still-blending thigh does not land where it was keyed. With a second contact holding in the window, the re-solve also overrides keyed controls.
4. **The saved blend length has gaps:** an older file takes the window's current value, and writing it is not an undo step.
5. **P keys "every control the hold changed" with a threshold of 1e-6 in raw units,** which is below float precision for large location values, so more controls can get keys than expected.
6. **The Crisp outline counts the UI scale twice** on displays with a pixel size above 1 (6 px instead of 3 at scale 2). Not measured here.
7. **Backspace** also resets the scale of the direct child joints when the joint itself was never scaled, and its keys skip the first-key hold rule.
8. **Forearm rotate and twist** turn the upper arm on four rigs, and the rewritten check accepts that.
9. **Bake cost:** contacts close together now form one group, so in a walk one change re-solves the whole shot after a reload.
10. **The right-press helper** on Blender keymaps has no cancel path of its own; its timer can outlive File > Open.
11. **Checks that prove less than they say:** the outline width check uses the code's own formula; the "reload" check of the saved length never reloads a file; the hand-plus-fingertip release test measures but asserts nothing; the second animation shot (A+B) left no result file in the final run.

**Files changed for publication.** Compared with the working copy these files were changed so that the folder holds no local paths: the two launchers (`launch_user_window.ps1`, `try.ps1`), the test runners (a `mkdir` line was added), and a few comments in the code that named work folders. Nothing in the tool's behaviour was changed. The launchers were not run again after that change; every Python file was compiled again.

**How the numbers were measured.** Headless and window runs on one Windows machine, Bforartists 5.3.0 (Blender 5.4.0 Alpha core), simulated events. Other programs were running at the same time on some runs, so timings are rough.
