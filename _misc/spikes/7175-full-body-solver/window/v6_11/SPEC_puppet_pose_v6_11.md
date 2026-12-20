# Puppet Pose: behaviour specification, from prototype v6.11 (revision 3)

> **Note for this published copy.** This is revision 3 of the spec, copied as it was, with this note added and a few file and rig names shortened to the short rig names used here. The work folders named in it (`v6_11_polish`, `v6_11_pfix_input`, and so on) and their logs are not published; the final logs of the joined build are in [`results/`](results/). The spec was written while the joined build (the code in this folder) was still being put together, so it describes three code lines and not the joined build itself. [`README.md`](README.md) says what was run on the joined build.

Status: revision 3 of `SPEC_puppet_pose_v6_11_r2.md` (r2 and the first version are unchanged). Written on 2026-12-19.
Sources: the prototype code and the test logs in the folders `v6_11_polish`, `v6_11_pfix_input`, `v6_11_pfix_keys`, `v6_11_scalemerge`, `v6_11_anim`, `v6_11_cache`, `v6_11_scale` and `v6_11_fix` (all read only), the review `v6_11_review/REVIEW_3.md`, and the decisions of the project lead of 2026-12-19. Sections that did not change since r2 still rest on the code of the merged base folder `v6_11_merged_base` that r2 read.
NOT read: the folder `v6_11_final`, which is being built now. It is the build that joins the three code lines below. Nothing in this document is claimed for that build.
Three code lines, read separately (a statement says which one it comes from):
- Line A, `v6_11_pfix_input`: gestures, keymap detection, wheel, right-click menu, Fine, Esc, Crisp outline, removed options (tests `H`, `U`, `L`).
- Line B, `v6_11_pfix_keys`: first-key hold, scoped keying, Release Blend, bake (tests `K` and the animation test `AN`). Its gesture code is the older one of the polish run.
- Line C, `v6_11_scalemerge`: the scale rule, on the merged base from before the polish run (tests `SC`).
Audience: the developers who port the tool to C++ in Bforartists, the testers who check the port, and the maintainer who reviews it.
Reading rule: every number has a source, written as `folder\file` in a "Sources" column or a footnote (logs are in the `logs` or `logs_bb` folder of that version; "code" means a constant read in the code of that folder). A number I could not trace is not in the text. It is in section 18 ("Unverified") with what is missing. A test line that says "ok" proves only what the check measures: section 10.3 lists what the checks cannot prove.
Wording: "decided" = decided by the project lead. "requirement" = a decided need; the prototype may not meet it. "prototype" = what the Python code does. "proposal" = a suggestion of this document. "done in the prototype" = built and checked by a test line named in the text.
What is new in revision 3: the gesture set as built, with the per-keymap table (4.1); header, menu and removed options as built (4.2 to 4.7); Crisp outline (8); measured numbers replacing the numbers of the brief (3.2, 6.5, 9.1, 12.5, 13.2, 14); scale rule as merged (12); first-key hold, scoped keying, Release Blend and bake (14); the 21 points of the old "To check" list resolved (15); what the port must not copy (16); open questions for the port (17); unverified list (18).
---

## 1. Purpose and scope

Puppet Pose is one pose tool for the 3D View in Pose Mode. The animator grabs the skin of a character, or a joint dot, and the pose follows the mouse. One gesture set covers the body (a full-body solver with pins, locks and soft joint limits), the face and the fingers (a direct grab that is based on measured skin influence), and bendy bones (curve handles). The goal is "super fast and fun, stable, and easy to animate in". One-handed use and pen-only use must work. The tool must work on any rig (Rigify, Mixamo-style, plain armatures, production rigs) without per-add-on adapters (a requirement; the prototype does not meet it, M1). The result of posing is ordinary keys on ordinary bones. Nothing tool-specific may be needed to play the animation.

In scope: the tool life cycle; re-entry without a rebuild; picking; move, rotate, twist, scale, bend and smooth; Reset and Backspace; pins, locks and contacts over time; animation (keys, release, scrub, bake); Auto key and undo; the header, context menu, options, overlays and panels; the rig reader (automap); visual feedback; performance; a port plan.

Out of scope: motion paths and onion skin (Motion View, separate track); generative animation; rig building (separate track); the Rigify map files themselves (see 7.2: they are an input, and a problem, not a feature).

Rigs used as acceptance rigs (short names): `body_male`, `body_female`, `body_male_real`, `body_female_real` (Rigify bodies, the "real" ones have about 11.7k to 14.1k vertices), `biped_light`, `biped_heavy` (Rigify, light and heavy skinning, heavy has solidified clothes), `mixamo_light`, `mixamo_male` (Mixamo-style rigs with a control layer), `tube_arm` (bendy tube, 1300 vertices).

---

## 2. Glossary

| Term | Meaning in this document |
|---|---|
| Joint | A node of the solver skeleton. One per bone that moves the skin, plus tip joints at the end of limbs and fingers. Drawn as a dot. Named in the map (for example `hand_L`, `head`). |
| Control | A pose bone that the tool writes. For the body: the bone the map names as `fk` control of a joint. For the face: any visible control bone with a free channel. |
| Section | The skin that belongs to a joint, by skin weight (weight at least `SEC_THR` 0.02 to be in it). Tinted when hovered. |
| Level | How broad a control is: 0 % is the smallest control under the mouse (blue), 100 % is Full Body (orange). A share of the controls on offer under the pointer, not a fixed list. |
| Candidates | The controls that reach the skin point under the pointer, sorted small to broad, with `BODY` appended as the last entry. |
| Full Body | The top of the level. The body solver takes every press, also on the face and on the fingers. |
| Orphan highlight | In Full Body, skin that no body joint owns (face, fingers) is lit as the joint it hangs on: `head`, `hand_L`, `hand_R`. |
| Pin | A joint (location, rotation, or both) that the solver holds while other parts are pulled. Set with P / O, double-click, or the context menu. Several at once. |
| Lock | A joint that gives no further: stop (the influence does not pass), rotation (rigid), or both (lock joint). Keys L, J, U. |
| Contact | A pin or lock over a frame range, stored as 0/1 keys of a custom property on the bone. A contact "holds" a joint at its plant. |
| Plant | The place a contact holds the joint: its world place on the contact's first frame. |
| Chain (bendy) | Connected bendy deform bones with one name stem. Bend works on a whole chain. |
| Node | A knot between bendy bones of one chain; the unit that Bend steers. Mechanism per node: CURVE, HANDLE or TWEAK. |
| Scan | The one-time measurement of which control moves which skin. Shown as "Building Puppet". |
| Elastic | The one slider (0..1): how much the rest of the body follows a pull, and how much neighbouring fingers follow a pulled finger. |
| Soft limits | A strength (0..1) of the "priority" solver feel: the body gives in order, centre-out. The slider is removed from the UI (decided); the solver keeps the setting (prototype default 0.5). |
| Hands: Puppet / Controls | Fingers as solver chains (Puppet, default) or driven through the rig's finger controls with the direct grab (Controls). |
| Bubble | The round mode indicator in the row of the navigation gizmo buttons. |
| Re-entry | Choosing the Puppet tool again after leaving it (another tool, Tab out and in). Must not rebuild (section 13). |
| Fingerprint | A short digest of armature, controls, meshes (weights included) and options. Same fingerprint = the kept scan is valid (section 13). |
| Release Blend | The number of frames over which a held contact fades back into the animator's keys when it ends (default 3, 0 = cut), per control; saved on the armature, part of the bake's up-to-date signature (14.3). |
| Hold key | The extra key, type GENERATED and CONSTANT, that a never-keyed channel gets on the first frame of the shot together with its first real key (14.1). |
| Fine | Shift during a drag: a quarter of the mouse travel (4.1). |
| Lost gesture | A gesture whose button and modifiers the user's keymap or Emulate 3 Button Mouse uses for navigation. The tool does not take it (4.1). |

---

## 3. Tool life cycle

### 3.1 States

```
  (no tool)
     |  choose "Puppet Pose" in the toolbar, armature in Pose Mode
     v
  BUILDING   "Building Puppet NN %". Scan runs in 0.12 s slices; Esc leaves, other events are swallowed (first entry only; a re-entry skips this state, section 13)
     |  scan finished, weights primed
     v
  READY / IDLE  <---------------------------------------------+
     |  hover: highlight                                       |
     |  press                                                   |
     v                                                          |
  DRAGGING (body | face | finger | bend | scale)  -- release -> one undo step (keys if Auto key)
     |  Esc or right button -> restore exactly                  |
     |                                                          |
  SMOOTH STROKE (owns the mouse until release / Esc) ----------+
     |
     |  any exit path (3.3)  ->  ENDED  (clean-up, section 3.4)
     |        tool switch / mode change:  waits, restarts by itself when the tool is chosen again (kept scan when the fingerprint is the same, section 13)
     |        File > Open / Revert, quit:  stays ended
     |        error:  header shows "Restart Puppet"
```

### 3.2 Start ("Building Puppet")

What happens, in order (prototype: `launch_user.py` → `window_setup.prepare` → `face_bridge.start` → `facegrab.run`):

1. Preconditions. The armature must be the active object, in Pose Mode, not a library link (a linked rig gives the error "make a library override first"), with at least one visible mesh parented to or deformed by it. Otherwise the start is refused with a message.
2. The rig is read into a map (section 7): joints, limits, controls, pins. Rigify bodies take an authored JSON map; any other rig takes the automap.
3. Scene settings are changed so the point reader sees the unsubdivided mesh: Simplify on, Simplify subdivision 0. The user's values are stored on the scene (custom property `bfa_puppet_render`) so they survive crash and undo. The user is told once on the HUD.
4. On a Mixamo-style control rig, the duplicate control constraints are muted (rule in 7.4) and recorded on the armature (`bfa_puppet_muted`).
5. The tool hides the rig's own bones overlay and the other armatures while it is active (option "Hide rig bones", default on). Hidden objects carry the property `_puppet_hid`.
6. The scan runs. For each candidate control (visible, not hidden, has a custom shape if the rig has any shapes, free channels, not named `root*` or `properties*`, not a control the body solver writes) every free channel is nudged once, the evaluated mesh is read, and the control is put back exactly. Constants: location nudge `LOC_NUDGE_REL` 0.01 of the head height, rotation nudge `ROT_NUDGE` 0.04 rad. Influence `W[c][v]` = largest displacement over channels at vertex v, divided by the largest displacement of that control (0..1). The measuring region is the head region: from a little below the head bone (`z - 0.12 * (top - z)`), or the top 20 % of a standing figure. Only controls at or above that height are measured, plus finger and palm controls. Near-duplicate controls are dropped (cosine of the `W` vectors above `DEDUPE_COS` 0.995 and a similar mean). `mass` = mean `W` in the region.
7. All vertex group weights are read once (`prime_weights`) so the first Bend or Full Body hover does not stall.

Cost (measured). On the four Rigify bodies the scan runs 768 to 814 depsgraph evaluations and keeps 107 to 121 controls (11.7k and 14.1k vertices). First entry, scan time and whole start (`RE time` lines):

| Rig | Scan (ms) | Whole first start (ms) | Sources |
|---|---|---|---|
| `body_male` | 5141 | 5254 | `v6_11_cache\logs\chain_re_body_male.txt` |
| `body_female` | 3742 | 3841 | `v6_11_cache\logs\chain_re_body_female.txt` |
| `body_male_real` | 3974 | 4070 | `v6_11_cache\logs\chain_re_body_male_real.txt` |
| `body_female_real` | 5430 | 5544 | `v6_11_cache\logs\chain_re_body_female_real.txt` |
| `biped_heavy` | 745 | 803 | `v6_11_cache\logs\chain_re_biped_heavy.txt` |
| `mixamo_male` | 318 | 379 | `v6_11_cache\logs\chain_re_mixamo_male.txt` |
| `biped_light` | 17.5 | 53 | `v6_11_cache\logs\chain_re_biped_light.txt` |
| `mixamo_light` | 18.8 | 41 | `v6_11_cache\logs\chain_re_mixamo_light.txt` |
| `tube_arm` | 12.5 | 31 | `v6_11_cache\logs\chain_re_tube_arm.txt` |

Over all 1721 `FG|scan` lines of Rigify bodies in the folders `v6_11_fix`, `v6_11_anim`, `v6_11_cache`, `v6_11_scale`, `v6_11_pfix_keys` and `v6_11_scalemerge` the scan took 3.05 s at best, 3.50 s at the median and 13.9 s at worst (other runs were using the machine at the same time). The rigs with no face control (Mixamo-style rigs, `tube_arm`) start in under 0.4 s. During the scan the window stays alive and shows a progress bar; every event except Esc is swallowed, so the view cannot be orbited while it runs (prototype; see 10.2).

There is no "scan under 3 s" claim in this document. The prototype does not meet one (see M10).

Requirement for the port: the scan must not block the UI, must be cancellable, must be kept per rig so that a re-entry does not rebuild (section 13), and must be faster than the prototype on the first entry (targets in section 9).

### 3.3 Exit paths

| Exit | What the prototype does | Restart |
|---|---|---|
| Another toolbar tool, or the armature leaves Pose Mode, or another object becomes active | A 0.3 s watch timer sees `puppet_tool_now()` is false and ends the tool with the full clean-up. | By itself, when the Puppet tool is chosen again. Kept scan when the fingerprint is unchanged (re-entry 17 to 99 ms, 185 ms once, section 13), full rescan otherwise. Restarts in the 3D view where it was last used (first 3D view of the first window: REVIEW_2 S7, unverified whether fixed). |
| File > Open / Revert | `load_pre` handler ends the tool before the data go. After the load, the body tool stays on only for a Revert of the same file with the same armature; otherwise it switches itself off. | No automatic restart. |
| Quit, window closed, modal removed | `cancel()` runs the same clean-up. | None. |
| Esc with nothing being dragged | Nothing. The tool keeps running, the header still draws, the hover still answers (done in the prototype, M20; test `U` G4 in `v6_11_pfix_input\logs\fin_u_body_male.txt`). Esc during a body or face drag cancels that drag and restores the controls (0.00 mm after Esc on the body drag). | Not needed. |
| Error in the modal or in a draw callback | The error is printed once, the tool is marked dead, clean-up runs (from a timer with the right window and area for draw errors), the header shows "Restart Puppet". Clean-up is idempotent (`finish` runs once). | The Restart button runs the whole start again, mutes again, clears the bend caches. |
| Undo or redo | Handlers put the tool's settings back (see below). Undo past the start into Object Mode ends the tool; redo restarts it with a full scan (unverified). | |
| Save while running | `save_pre` restores Simplify and un-mutes constraints for the file; `save_post` sets them again. | |
| Autosave, `quit.blend` | Written from the undo memory file with no `save_pre`; a recovered file is healed by `load_post` (restores Simplify, un-mutes recorded constraints). | |

Undo/redo handling (`safe_exit.py`): after every undo or redo, if the tool runs, the mute and the Simplify record are put back if the undo removed them; if the tool does not run, any mute or Simplify record found in the restored state is taken out.

### 3.4 What must be restored on exit

- Scene Simplify and Simplify subdivision to the user's values; the record on the scene is removed.
- Muted constraints un-muted, record removed from the armature.
- Bones overlay and hidden armatures given back (found by their property, never by name).
- Header: Blender's Pose Options popover comes back (the "Puppet Options" wrap is removed).
- Draw handlers, event timers, the icon textures (no image data is ever left in the file).
- Status bar text cleared.
- The user's preferences are never written (the prototype first switched GPU subdivision off, then removed that because it marks preferences dirty).
- The kept scan (section 13) stays in memory for the session. It is not written to the file and is dropped when another file is loaded.

What stays in the file by design: pins and locks (an ID property on the armature, `_puppet_pins_v57`), contact keys (custom properties `contact`, `contact_rot`, `lock_stop`, `lock_rot` on bones, keyed constant), and the live-hold state (`_puppet_live`). None of them is needed to play ordinary keys; see 6.9 for the contact caveat.

---

## 4. Input reference

Event routing in the prototype: the face/finger/bend/smooth layer (`facegrab.run`, a modal operator) sees events first and either takes them or passes them through to the body tool (the keymap of the workspace tool `puppet.tool`). The port may merge both into one tool; the observable behaviour below must stay.

### 4.1 Gestures (settled; the table lives in `v611_gestures.py`, line A)

"Held" = modifier down before the press. "Undo step" = one entry in the undo stack. Source of the table: `v6_11_pfix_input\code\v611_gestures.py`, `TABLE`.

| Gesture | Input | Undo step | What it does |
|---|---|---|---|
| Move | left drag | yes, on release | Body: the solver pulls the joint, or the section by the touched point. Face and finger: the chosen control follows the grabbed skin point in the view plane. |
| Rotate | Ctrl + left drag | yes | Body: turn the section about its joint (trackball). Face: turn the control about its pivot (jaw on its hinge). |
| Twist | Alt + left drag | yes | Body: turn about the bone axis. Face: the prototype treats Twist like Rotate. |
| Scale | Ctrl + right drag | yes | Scale of the part under the pointer (section 12). |
| Bend | Alt + right drag | yes | Bendy bones (6.5). |
| Smooth | Shift held before the press, then left drag | yes, on release | Smooth stroke (6.7). |
| Fine | Shift pressed or released during any drag (any gesture above) | n/a | A quarter of the mouse travel. |

Fine (measured, `v6_11_pfix_input\logs\fin_u_body_male.txt`, test `U` G1):
- Move: a plain drag moves the hand 232.2 mm, the same drag with Shift pressed after the press 58.4 mm (0.25). Per-move steps 38.8 mm plain and 9.6 mm Fine; at the toggles 38.5 mm, so there is no jump when Shift goes down or up.
- Rotate (Ctrl) with Shift: 0.26 of the plain turn (6.1 deg plain, 1.6 deg Fine). Twist (Alt) with Shift: 0.27 (8.9 deg plain, 2.4 deg Fine). The check accepts 0.25 plus or minus 0.08.
- The dead zone of rotate and twist shrinks with the same factor. Dead radius: the sweep starts after 22 raw px plain and after 2 raw px with Shift (in the polish run the dead zone, 17 px counted in raw pixels, ate the slowed travel, so Fine rotate gave ratios of 0.32 to 0.47 and Fine twist 0.04 to 0.16; REVIEW_3 S6; the check now needs at most 1.6 times the plain distance, where it was 4 times).
- The header Fine toggle does the same as Shift and stays (a pen needs it).

Wheel:
- Plain wheel is always navigation, also during a drag (body and face drag: view distance 3.197 changed to 2.665 and 0.888 to 0.740). After the view moved under a still mouse, the body drag solves its target again (`self.pending`).
- Ctrl + wheel is the level (4.9, 5.5). It enters and leaves Full Body. During a drag it does nothing: the level stays 50, the view does not change and the drag goes on.
- Note for the port: a modal operator that returned `RUNNING_MODAL` together with `PASS_THROUGH` still blocked the wheel (measured). Plain `PASS_THROUGH` was needed.

Right click:
- A plain right click (press and release without a drag) opens the tool's own menu, over a joint, over skin and over empty space (over empty space it shows Level, Elastic, Clear All and Remove All Contacts (n), and a "no joint" label). While the tool runs it replaces Blender's Pose context menu. Test `U` G3 and `H` row "G3" on every keymap: one popup, and none of Blender's own menus.
- On keymaps that have their own plain right press item (the Blender keymaps: context menu or right-click select) that item would run before the tool's right click. A helper operator, `puppet.context_press`, takes the press and opens the tool's menu on the release. Rules of the helper (line A, `puppet_window.py`):
  - It passes every other event through (keys, wheel, timers, other buttons). Plain `PASS_THROUGH`; see the note above.
  - It ends on a lost release: window deactivate, any other mouse button going down, Esc, a drag of the tool, and a timeout of 2.0 s (`PRESS_TIMEOUT_S`).
  - Click threshold: `max(6, 2 x Preferences > Input > Drag Threshold (mouse))` pixels, times the UI scale (at least 1), as the sum of the x and y distance.
  - Measured: after a lost release the wheel passes through, the helper ends by itself (not running after 3.6 s) and the late release opens no menu. The control (the old helper) swallowed the wheel and was still running after 3.6 s, so the check can fail. (`fin_h_body_male.txt`, `H` S2.)
  - A right drag without a modifier does nothing on the Blender keymaps (accepted: the press belongs to the helper). On the Bforartists keymap it is left to Blender (orbit).

Navigation wins. A gesture is "lost" when the keymap of the user, or Preferences > Input > Emulate 3 Button Mouse, uses the same button and modifiers for viewport navigation. A lost gesture is not taken by the tool, is left out of the hint line, shows as not live in the sidebar legend, and stays reachable from the header button. How it is found (`v611_gestures.scan`, line A):
- Keyconfig order: the user keyconfig first (it holds the preset plus the user's edits and add-on items; an item the user switched off is inactive there), then the add-on keyconfig, then the active (preset) one, per keymap that the earlier ones lack. Keymaps read: 3D View, 3D View Generic, Window, Screen.
- Items counted: active items whose operator is one of `view3d.rotate`, `move`, `zoom`, `dolly`, `view_roll`, `view_orbit`, `view_pan`, `zoom_border`, `navigate`, on the left or right button, on press, click-drag, click or any value.
- A modifier set to "any" matches both held and not held. Items that need Hyper or Cmd held, or another key held (`key_modifier`), do not fire on a plain drag.
- Emulate 3 Button Mouse with the Alt modifier marks Twist as lost.
- Rescan: at tool start, when the preference changes, and about once a second while the tool runs (never more often than once a second; the watch timer calls `poll()`). It does not depend on the keyconfig's name.
- Move is never lost (the tool owns the plain left button). Cmd and Hyper + drag are none of the gestures (`gesture_of_event`).
- Measured (`fin_h_body_male.txt`, `H` S1): Ctrl + right bound to view rotate in the user keyconfig is seen by the running tool without a restart (lost: Scale; the hint line drops it; the button still draws; the drag orbits the view by 16.9 deg and the tool does not take it). An Alt + left orbit with Ctrl set to "any" takes Twist away (the view turns 20.0 deg). Switching Industry Compatible's Alt + left orbit off gives Twist back. Each has a control that fails with the old reader.

Hints: the hint line is built from the table and shows only live gestures ("Drag: move - Ctrl-drag: rotate - ... - Double-click: pin - Right-click: context menu").

Per-keymap table, measured. Cells: "tool" = the tool takes it; "lost" = navigation wins; the other columns as written. Source: `v6_11_pfix_input\logs\fin_h_body_male.txt` (132 ok, 0 failed; `HTABLE` rows). The expected values come from a hand-written table in the test (`v611h_test.py`), not from the detector's own answer. Simulated events do not see Emulate 3 Button Mouse, so a cell for it cannot show the orbit (the test prints SKIP and checks only that the tool left the press alone).

| Gesture | Bforartists | Blender, left-click select | Blender, right-click select | Industry Compatible | Emulate 3 Button Mouse on (Bforartists and both Blender keymaps) |
|---|---|---|---|---|---|
| Move: left drag | tool | tool | tool | tool | tool |
| Rotate: Ctrl + left | tool | tool | tool | tool | tool |
| Twist: Alt + left | tool | tool | tool | lost (Alt + left orbits: `view3d.rotate`; the view turned 20.0 deg) | lost by the preference; not observable with simulated events (SKIP) |
| Scale: Ctrl + right | tool | tool | tool | tool | tool |
| Bend: Alt + right | tool | tool | tool | lost (Alt + right zooms: `view3d.zoom`) | tool |
| Smooth: Shift before the press | tool | tool | tool | tool | tool |
| Fine: Shift in a drag | works | not tested | not tested | not tested | not tested (a modifier read from the event, no keymap item: no clash expected) |
| Plain right click: tool menu | tool | tool (helper operator) | tool (helper operator) | tool | tool |
| Plain wheel | navigation | navigation | navigation | navigation | navigation |
| Ctrl + wheel: Level | tool | tool | tool | tool | tool |
| Backspace, P, O, L, J, U, C, Home, Page Down | tool | tool | tool | tool | tool |
| Navigation checked on empty space | middle pans, Alt + middle orbits, right orbits | middle orbits, Shift + middle pans, Ctrl + middle zooms | as left-click select | Alt + left orbits, Alt + middle pans, Alt + right zooms, plain middle does nothing | n/a |

Detector result per row (`lost`): Bforartists none; with Emulate 3 Button Twist; both Blender keymaps none, with Emulate 3 Button Twist; Industry Compatible Bend and Twist, also with Emulate 3 Button.

Other keys and mouse input (line A unless said otherwise):

| Input | State | Result | Undo step |
|---|---|---|---|
| Mouse move | Idle | Hover highlight (section 5). Body joint dot, section tint, or face/finger skin highlight. | no |
| Esc | During any drag | Cancel: every written channel is restored exactly. | no |
| Esc | Idle | Nothing (M20). | no |
| Right button press | During a body or face drag | Cancel, as Esc. | no |
| Double-click | Over joint or section | Pin location on/off. | yes |
| Keys P, O, L, J, U | Idle, over a joint or section; also while a drag is held | P pin location, O pin rotation, L lock stop, J lock rotation, U lock joint. No modifiers. | yes (at idle) |
| Key X / C | Idle or held | X clear this joint's pins and locks, C clear all. | yes |
| Key R | During a surface drag | Rotate (trackball) while held. | n/a |
| Backspace | Idle, over face/finger skin | Reset the control under the pointer (or the last one moved) to rest on its unlocked channels. | yes |
| Backspace | Idle, over a body joint | Reset the joint (6.6). | yes |
| Backspace | Idle, over a bent bendy chain | Straighten what Bend changed on that chain (6.5). | yes |
| Ctrl + wheel up | At the top or with nothing on offer | Turns Full Body on (HUD line says so). | no |
| Ctrl + wheel down | Full Body | Leaves Full Body to one control below the top (80 % when nothing is on offer). Leaving writes the level once (test `U` G5). | no |
| Page Up / Page Down | Idle | Same as Ctrl + wheel up / down. Page Down also leaves Full Body. | no |
| Home | Idle or Full Body | Automatic level (Full Body off). | no |
| Middle mouse, numpad | Idle | Navigation. | no |
| Middle mouse | During Smooth stroke | Swallowed (the stroke could lose its release). | |
| Left release outside the view, window loses focus, or a new press | During Smooth stroke | Ends the stroke (commit). | yes |
| Esc | Smooth stroke | Cancel, restore. | no |
| Ctrl+Z | Any | Blender undo. The tool marks its caches stale and rereads. | |

Modifier timing: for face, finger and bend drags the mode is fixed at the press. For body surface drags, Ctrl, Alt and R are read again at every mouse move, so they can change the mode mid-drag without a jump. Shift (Fine) can change at any time.

Momentary keys light their header buttons while held (Ctrl lights Rotate, Alt lights Twist, Shift lights Fine); clicking the header button keeps the mode, so a pen alone is enough. During a body drag the header Fine button is not lit by Shift (REVIEW_3 N5, not re-checked; section 18).

### 4.2 Header (tool settings region, while the Puppet tool is active and running; line A, `face_bridge.draw_header`)

Order, left to right:

| Control | Property | Range / default | Notes |
|---|---|---|---|
| Move, Rotate, Scale | `wm.facegrab_mode` (enum MOVE, ROTATE, SCALE, BEND, TWIST, SMOOTH) | MOVE | Icon only. |
| Bend, Twist, Smooth | same enum | | Icon and text. |
| Fine | `wm.facegrab_fine` | off | Toggle with icon and text. Same as Shift in a drag. |
| Level | `wm.facegrab_level` | 0..100 %, slider, 10 UI units wide, in one row with Auto and Full Body | Moving it below 100 releases Full Body; 100 sets Full Body. |
| Auto | operator `facegrab.auto` | | Icon only. Back to the automatic level. Home does the same. |
| Full Body | `wm.facegrab_body` | off | Icon toggle. Always equal to "level is 100". |
| Reset | operator `facegrab.reset` | | Icon only. Whole character to rest, one undo step. |
| Elastic | `wm.puppet_elastic` | 0..1, slider, 7 UI units | The one Elastic slider. |
| Puppet Options | popover `VIEW3D_PT_puppet_options` | | Far right, in the place of Blender's Pose Options, only while the tool is active (met, M19). |

Not in the header: Show Control (an overlay option, only in Overlays). Level and Elastic are in the header and also in the right-click menu (settled). With the Pie menu choice gone, the context menu is the only form.

### 4.3 Context menu (right click on a joint, on skin or on empty space; line A)

Top: Level slider and Elastic slider (line A, `puppet_window.py`: the menu draws `facegrab_level` and `puppet_elastic` first, then a separator). Over empty space the menu holds these two, Clear All and Remove All Contacts (n), and a "no joint" label (status line "Menu: no joint"; checked by test `U` G3, which also has a control that fails when the menu operator is switched off). Blender's own Pose context menu is not reachable while the tool runs (open question 17.20). Over a joint or skin: pins and locks (Pin Location, Pin Rotation, Lock Stop, Lock Rotation, Lock Joint; pressed when on; an end joint takes only Pin Location), contact entries (make a location or rotation contact, End Contact, Remove Contact, Remove Joint Contacts, Remove All Contacts (n)) greyed with the reason in brackets when they cannot act, then Clear Joint and Clear All. Title = the joint name, no icon. The pie menu choice is removed; the context menu is the only form. The menu draws none of the removed options (test `U` U1).

### 4.4 Puppet Options popover

Kept (prototype property names):

| Section | Control | Property | Range / default |
|---|---|---|---|
| Body | Hands: Puppet / Controls | `wm.puppet_hands` | PUPPET |
| | Mirror | `wm.puppet_mirror` | off |
| | Pose X-Mirror | Blender's `pose.use_mirror_x` | (kept reachable because the header wrap hides Blender's own) |
| Keys and bake | Auto key | `tool_settings.use_keyframe_insert_auto` | off |
| | Select the bones I keyed (child, greyed under Auto key off) | `puppet_w5.select_keyed` | on |
| | Bake when leaving puppet mode | `puppet_w5.bake_on_leave` | off |
| | Hold tolerance (mm) | `puppet_w5.hold_tol_mm` | 0.05..20, 1.0 |
| | Blend in / out (frames) | `puppet_w5.hold_blend` | 0..12, 4 (the legacy hold fade of the reduced-key method; not Release Blend) |
| | (Release Blend is in the sidebar contacts box, not here) | `puppet_w5.release_blend`, mirrored to the armature property `puppet_release_blend` | 0..24, default 3; 0 = cut (14.3) |
| Skin drag | Drag by surface | `puppet_w5.surface_drag` | on |
| | Rotate section (child, greyed when the parent is off) | `puppet_w5.rotate_section` | off |
| | Hide rig bones | `puppet_w5.hide_bones` | on |

Removed from the UI (decided 2026-12-19). The solver keeps a fixed value. Values confirmed in the code of line A (`puppet_window.py`: soft limits `default=0.5` applied at tool start, solver `PUPPET`, carry mode `rigid`, `BUDGET_MS` 25 and `BUDGET_MS_RIGGED` 35, `RELEASE_CAP_MS` 250, vertex budget 60000, right-click = context menu); the port uses them unless the maintainer says otherwise:

| Removed control | Property | Prototype default that stays |
|---|---|---|
| Soft limits slider | `puppet_w5.soft_limits` | 0.5 |
| Solver Puppet / Old | `puppet_w5.solver` | PUPPET |
| Free arm when hips move | `puppet_w5.carry_mode` | Rigid |
| Step budget (ms) | `puppet_w5.budget_ms` | 25 (35 for rigs with constraint-driven controls) |
| Release cap (ms) | `puppet_w5.release_cap_ms` | 250 |
| Pie menu / context menu choice | `puppet_w5.right_click` | Context menu |
| Vertex budget | `puppet_w5.vertex_budget` | 60 000 |
| "control NN %" text at the pointer | (drawn by the highlight code) | gone; see 8 and M7 |

House rules used: checkboxes left of their label, children indented and greyed under an off parent, plain text section labels with no icons. The removed controls are gone from the header, Puppet Options, the sidebar, both context menus, Overlays and the pie menu (done in line A, M4; test `U` U1).

### 4.5 Overlays (sub-panel "Puppet" under the Armature overlays popover; only with the tool active)

| Control | Property | Range / default |
|---|---|---|
| Show gizmos (master; the children fold away when off) | `puppet_w5.show_overlay` | on |
| Gizmo opacity | `puppet_w5.gizmo_opacity` | 0..1, 1 (0 counts as hidden: no draw, no redraw) |
| Show puppet skeleton | `puppet_w5.show_skeleton` | on |
| Highlight sections | `puppet_w5.highlight_sections` | on |
| Tint strength (child) | `puppet_w5.tint_strength` | 0..1, 0.6 |
| Fade in, Fade out (ms) | `puppet_w5.fade_in_ms`, `fade_out_ms` | 0..1000, 150 and 220 |
| Show contact labels | `puppet_w5.show_contact_labels` | on |
| Highlight style | `wm.facegrab_style` | SOFT (default) or CRISP: these two only. Crisp = the fill plus an outline (section 8) |
| Tightness (child of CRISP) | `wm.facegrab_tight` | 0..1, 0.6 |
| Highlight (opacity) | `wm.facegrab_opacity` | 0..2, 1 |
| Show Control | `wm.facegrab_show_control` | off. Draws the rig's own shape of the chosen control. Only here (decided, met). |
| Bone Colors | `wm.puppet_bone_colors` | off. Uses the bone's colour instead of the level colour. |
| Nearby Controls (child of Show Control) and Radius | `wm.facegrab_nearby`, `facegrab_near_radius` | off; 0.05..2, 0.35 of the head height |

### 4.6 Tool Shelf panel "Puppet" (Tools tab, below the tool buttons; only while the tool runs)

Buttons only, no sliders (decided: Level and Elastic are not in the Tool Shelf). Wide shelf (column count 4): one column of text buttons at double height: Move, Rotate, Scale, Bend, Twist, Smooth, then Fine, Full Body, Auto Level, Reset. Narrow shelf: icon-only buttons in 1 to 3 columns, same order. Level and Elastic live in the context menu (decided) and, in the prototype, in the header.

### 4.7 Sidebar panel "Puppet Pose" (Tool tab, collapsible; only while the tool is active)

Content (line A): title "Research prototype"; the gesture legend (the table of 4.1, lost gestures marked); "Pins and locks (n)" with the active joint, five checkboxes (PIN location, PIN rotation, LOCK stop, LOCK rotation, LOCK joint), "Clear this joint", "Clear all", "Reset pose to start"; the list of pins with Remove buttons; the contacts box (list with frame ranges and an X per contact, the state line Live / Baked / Out of date, "Bake holds to the rig", "Remove bake", Release Blend, key legend); folded notes. It repeats nothing that Puppet Options shows and none of the removed controls (test `U` U1). This panel sits in the existing Tool tab, no new tab (met, M8).

### 4.8 Toolbar

The tool is `puppet.tool`, a top-level toolbar button for Pose Mode, placed after the pose tools group (Breakdowner, Push, Relax), registered as a group of one so it shows as a plain button. Icon: the pose overlay icon as a geometry icon.

### 4.9 Global state properties (WindowManager)

`facegrab_mode`, `facegrab_fine`, `facegrab_level`, `facegrab_body`, `facegrab_style`, `facegrab_tight`, `facegrab_opacity`, `facegrab_show_control`, `facegrab_nearby`, `facegrab_near_radius`, `facegrab_elastic` (kept equal to `puppet_elastic`), `puppet_elastic`, `puppet_hands`, `puppet_mirror`, `puppet_bone_colors`, and the group `puppet_w5`. They are session state, not saved. After File > Open they return to defaults and `load_post` rewrites the Elastic value into the solver and the finger follow value.

---

## 5. Picking

### 5.1 Event routing (ordered)

1. The pointer is over the sidebar, tool shelf or a header that overlaps the view, or a body drag is running: not the face layer's event. Pass through.
2. Another tool is active: clear every highlight, pass through.
3. "First" rules, in this order:
   1. Right press with exactly one of Alt or Ctrl, no Shift: one-shot drag. Ctrl = Scale, Alt = Bend (line A, `v611_gestures.TABLE`), unless that gesture is lost to navigation (4.1).
   2. Left press with Shift alone, or mode SMOOTH: Smooth stroke.
   3. Backspace over non-face skin: bendy chain reset, else joint reset.
   4. Mode SCALE, left press over non-face skin: scale the part (never a pull).
   5. Full Body rules (5.5).
   6. Mode BEND: Bend hover and press (5.4).
4. Mouse move: compute candidates (5.2), apply the prefer-body rule (5.3). If the chosen candidate is `BODY` or there is none, the body tool gets the hover. Otherwise the face highlight shows and the body hover is cleared.
5. Left press: chosen candidate `BODY` or none: body drag (5.6). Otherwise face/finger drag.
6. Plain wheel is navigation and passes through; with Ctrl it is the level.

### 5.2 Candidates at a skin point

`candidates_at(v)`: control c is offered when `W[c][v] >= PICK_MIN` (0.35), or when `W[c][v] >= PICK_MIN_BROAD` (0.12) and the control has real reach (`mass >= DEFAULT_MASS` 0.03). Sorted by `mass`, small to broad. With hands = Puppet and a solver that has finger joints, controls the solver writes (`solver_finger_controls`) are dropped. `BODY` is appended when anything remains. The skin point is the nearest vertex to the ray hit of the evaluated mesh (all meshes of the rig, in one array).

Default choice (automatic level): the candidate with the best `W * sqrt(mass) * min(1, 0.15 / mass)^2` among those at or above `PICK_MIN`. A held level picks index `floor(level * (n - 1) + 0.5)`; the control already chosen stays while it is within one step of the share (no flicker). The two ends are exact.

### 5.3 Prefer body (Puppet hands mode, automatic level only)

When the candidates end in `BODY` and no level is held, the body tool takes the point if:
- every other candidate is a finger or palm control and the solver has finger joints; or
- face skin (a non-finger control is on offer): only when the pointer is within 9 px (times UI scale, at least 0.8) of a joint dot; or
- otherwise: the pointer is within the pick radius of a joint dot (`DOT_PX` 18 with Drag by surface, `HOVER_PX` 45 without).

A held level (Ctrl + wheel) reaches palm and master controls.

### 5.4 Bend mode priority

In Bend mode the hover looks only for bendy chains. A solver joint dot near the pointer never takes Bend away (`prefer_body` is not consulted). The hover gives a `BendTarget`: the chain with the highest summed weight at the point, at least 0.2; if none, nothing. Parts: start, middle, end by thirds of the chain (hysteresis 0.03 so the part does not flicker at a border); "elbow" when the point is within 20 % of the shorter chain of the join between two chains.

### 5.5 Full Body

Full Body is on when `facegrab_level >= 99.5` or the button is on. The candidate list is emptied. On hover, skin that no body joint owns is lit as the joint it hangs on (orphan highlight): `head` from the face controls' reach (weights at or above `PICK_MIN_BROAD`), `hand_L`/`hand_R` from the finger controls' reach joined with the skin weights of the hand bone and everything below it. A hand patch claims the point only where its weight is above 0.5 (so a trace of hand weight on the forearm does not grab the hand). `head` claims at any weight above 0.

On the press: the orphan that the hover showed is kept for that one press (`press_orphan`). The pick function returns, in this order: a joint dot within `DOT_PX` (18 px times UI scale) of the pointer; else the remembered orphan (the head for any face skin). Requirement met: a press on the face in Full Body drags the whole head; face controls need a lower level.

### 5.6 Body pick (press)

1. A joint dot within `DOT_PX` x max(0.8, UI scale) px (with Drag by surface on) or within `PICK_PX` 90 px (off): a joint drag. With Ctrl or Alt held and surface drag on, the press counts as a touch of the section that starts at that joint (rotate / twist about the dot).
2. Else, with Drag by surface on: the skin section under the pointer; the section's joint is dragged by the touched point. Mode: Alt = twist; Ctrl, R key or "Rotate section" = trackball; none = pull (grab point).
3. Else the nearest dot within `PICK_PX` 90 px.
4. Else nothing: the press is cancelled and passes on.

Hover uses the same order with `HOVER_PX` 45 px as the fallback radius.

### 5.7 Smooth and Scale picks

Smooth: the skin point under the pointer; weights in 6.7. Scale: the joint under the pointer, decided by `joint_at`: hovered joint, else the skin hit's joint; its control must exist and have an unlocked scale channel, else the HUD says "cannot be scaled (locked by the rig)" or "this part cannot be scaled".

---

## 6. Behaviour per feature

### 6.1 Body solver

What the artist sees: drag a hand, the arm follows, then the shoulder, then the chest and hips as far as needed. Pinned parts stay. Joints give in order (centre-out) near their limits. The skeleton is white dots and lines while dragging.

Structure (prototype, `solver/solve_puppet.py`, `solve_priority.py`, `puppet.py`): a staged damped least-squares solver on joint rotation vectors. Limb first (a "limb-only" solve of the dragged limb with the trunk frozen); the trunk takes part only for what the limb cannot reach. Stage preset "puppet", groups (root, spine, neck, limb chains) are derived from the map by `derive_stages`. A "priority" level solve (soft limits) takes over when a joint of the dragged limb is in the comfort zone of a stop and the mouse is within `RK_ENTRY_MM` 25 mm of what the limb alone reaches (1.75 m character scale).

Pins, locks, stiffness:
- Pin location: the joint keeps its world place. Pin rotation: it keeps its world orientation. Both can be on. The held place is captured where the rig shows the joint when the pin is placed (not from the solver). Pins are hard: after each trial step the pose is projected back onto the pins (`RK_PINFIX`; in the Elastic finite-stiffness problem the pin weight is multiplied by `PIN_HARD` 100).
- Lock stop: the influence does not pass the joint. Lock rotation: the joint stays rigid. Lock joint: both.
- Centre-out stiffness: the cost of using a joint grows with hops from the dragged limb (`PRI_G_HOP` 2.5 per hop), the root slide costs `PRI_M_T` 40 tilts, a trunk joint is comfortable within `PRI_PHI_C` 0.45 rad of the press pose.
- Soft limits: `PRI_ZONE` 0.30 of every range in front of a stop is the comfort zone; the cost at the stop is `PRI_ZONE_K` 30 times normal. Strength = the `Soft limits` value (0..1, default 0.5; the slider is removed from the UI, decided). 0 = whole body follows at once (rubbery); 1 = gives in order. At 0 the old solver runs, with no soft-limit level. Fixed iteration budget `PRI_ITERS` 12 per `RK_RATE_MM` 10 mm of mouse travel, at most `RK_BUD_MAX` 2x banked.
- Per-solve caps: a joint turns at most `PRI_JCAP` 0.3 rad per call, the root slides at most `PRI_RCAP` 0.25 body heights.
- Budget (settings removed from the UI, values stay): `BUDGET_MS` 25 ms per mouse move (35 ms for rigs with constraint-driven controls); `RELEASE_CAP_MS` 250 ms for the final tight solve on release; moves are coalesced (a solve only starts when 4 ms have passed since the last one; a timer finishes the way to the target every `QUIET_S` 30 ms of stillness, then polishes).
- Flip guard: a step that would move a joint by more than max(`GUARD_MIN_MM` 60 mm, 12 times the mouse step) is rate-limited (`GUARD_K` 20, `GUARD_LIMIT_MM` 40).
- Far target limit: a target farther than 2.5 body heights from the grab is pulled in.

Elastic: `puppet_elastic` (0..1, default 0.4) sets the least share of the trunk in a limb pull. The slider value goes through a shape curve to the value the solver uses: `ELASTIC_CURVE` = (0,0), (0.2,0.057), (0.4,0.12), (0.6,0.197), (0.8,0.37), (1,1), linear between knots. The trunk stiffness is divided by `1 + ELASTIC_SOFT * e` (`ELASTIC_SOFT` 8). At 0 the solve is the v6.10 one, bit for bit. The curve is PROVISIONAL: tuned on `body_male` with one 300 mm hand pull. The prototype value is read from the slider at every solve.

Elastic curve, measured (`MT| TABLE body_male G4`, `v6_11_fix\logs\user_custom_rigify__body_male_20261219_004012.out.txt`, 300 mm hand pull straight up, feet not pinned, chest travel in mm). This is the table with the curve above applied:

| Slider | 0 | 0.2 | 0.4 | 0.6 | 0.8 | 1 |
|---|---|---|---|---|---|---|
| Chest travel (mm), `body_male` | 2.7 | 9.2 | 18.8 | 26.1 | 33.7 | 40.9 |

The same rows give hips 0.9 / 3.1 / 6.4 / 8.9 / 11.2 / 14.4 mm and head 5.4 / 18.8 / 38.0 / 52.0 / 65.5 / 74.6 mm. The response is roughly even along the slider (a straight line from 2.7 to 41 mm was the aim of the curve). Foot pin error with pinned feet at every value: 0.0 to 0.006 mm (earlier `I3` rows).
The old spec quoted 2.6 / 33.4 / 40.1 (pinned feet) at 0 / 0.4 / 1; the 33.4 at 0.4 is an older measurement without this curve (`final_I_body_male.txt` still shows it). See section 15.

Mirror (`puppet_mirror`, off by default): a joint drag also drives the partner joint (found by L/R, Left/Right, .L/.R, _L/_R name tokens) in the same solve through a moving location pin with the mirrored target. The mirror plane is built at the press from the line between the mirrored joint pair nearest the root (the thighs on a body), with the up component removed; fallback is the rest-frame lateral axis. A partner with a user pin or lock is left alone. Not mirrored: swing/twist drags of a section (grab point). The partner pin has full pin weight (10.1, M12).

Hands (`puppet_hands`): PUPPET (default): fingers are solver chains. On Rigify, one joint per finger bone plus a tip joint per finger is added in memory (hinge, range -`HYPER` 0.25 to `CURL` 1.9 rad towards the palm; the first thumb bone is a ball joint with a cone of `THUMB_CONE` 0.9 rad per axis; the hinge axis is geometric: chain direction x palm normal, not the bone roll; the palm normal is computed in armature space from wrist and knuckle row, outermost two fingers when the pinky is missing). On a plain rig the automap's finger joints are converted the same way (`hinge_plain_fingers`). Pull a fingertip and the hand, arm and body follow; fingertips can be pinned. CONTROLS: the direct grab moves the rig's finger controls.

Scale and the solver (`scale_sync`): when a bone that the solver reads is scaled, the segment lengths are re-read from the rig at every press and put back when the scale is gone. The clip is 0.05 to 20 times rest (the old clip of 0.5 to 2 is the cause of the wrong placement after scaling). Full rule and open items: section 12.

Acceptance tests (window tests, simulated mouse, `MT|` lines):

| Test | Asserts |
|---|---|
| `v611a_test.py` R-S2 | A 141 mm hips drag is followed (Mixamo-style rig). Muted count, record, exact restore. |
| `v611a_test.py` pins | Pins hold at Elastic 0, 0.4, 1 within 1.0 mm (foot and hand); drags after a pin episode equal drags without it; no "could not follow". |
| `v611a_test.py` fingers | Fingertip pull of 450 mm moves hand and forearm; a pinned fingertip stays during forearm and hips drags; curl moves tips towards the palm on both sides; thumb is a cone ball joint. |
| `v611a_test.py` elastic | Elastic 1 moves the spine more than 0; the single slider writes the finger value and the solver value; the soft-limit strength is the slider value at every Elastic. |
| `v611a_test.py` mirror | Left hand move mirrored by the right within the plane built from the thighs; off: right hand moves far less. |
| `v611i_test.py` I2 | Press priority in Puppet hands mode (dot, fingertip, palm, level steps, Home, CONTROLS mode). |
| `v611i_test.py` I3, G4 (FULL only) | Chest, hips, head travel at Elastic 0 / 0.4 / 1 with and without pinned feet; pins exact to 0.1 mm; even response along the slider (0.4 gives 12 to 26 mm). Thresholds are absolute (10.3). |
| `m_test.py` | Finger limits one-sided; pulled fingertip keeps hinge angles in range; Reset then a drag equals a drag from fresh rest. |

### 6.2 Face grab (control by influence)

What the artist sees: hover face or finger skin, a soft area lights up; drag and the grabbed skin point follows the mouse. The prototype also writes a label "control name  NN %" next to the pointer; that label is removed (done in line A, M7: test `U` U2). In Full Body a press on the face drags the whole head; the face parts (jaw, brows, lids) are reachable at lower levels only (5.5).

Rule (`face_grab.Drag`):
- The control's channels (location x/y/z, rotation about local x/y/z, as a rotation vector composed onto the start value) are the unknowns. The Jacobian of the grabbed vertex is measured by finite differences at the press (location step 0.005 of the head height, rotation 0.02 rad) and refreshed by Broyden updates. It is measured again when a step makes the error worse by more than 2 %.
- Damped least squares in the view plane: the rows are projected on the plane normal to the view; columns are normalised so location and rotation cost the same per metre of skin movement; damping `(0.004 * head height)^2`; a step never moves the skin more than `0.15 * head height`; at most 3 iterations per mouse move, tolerance 0.2 mm.
- Channel choice: the 1 or 2 channels that span the view plane best (largest smallest singular value of the plane-projected, normalised pair; rotation counts 0.7). Others stay untouched, so a drag keys few channels. Move prefers sliding when the control can slide (at least two location columns with sensitivity above 0.1 and a singular value above 0.3). Rotate and Twist prefer rotation channels.
- Limits: at most 80 degrees (1.4 rad) per drag; along a location channel at most 4 times the travel its measured sensitivity asks for.
- Relative motion: the target is the grab point plus the mouse's displacement on the view plane through the grabbed point, so the grab never jumps. Fine scales the displacement by 0.25 and can be toggled mid-drag.
- Scale mode: the control's unlocked scale channels times `2^(travel / 200 px)` clamped to 0.1..8 (right or up = bigger). Locked: "cannot be scaled (locked by the rig)".
- Writes only pose bone channels. Cancel restores exactly. Keys: only changed channels, only with Auto key on. One undo step per drag.
- A face control never fights the body: controls the body map names are skipped in the scan.

Acceptance tests: `f_test.py` G3 (face skin offers a face control at automatic level; ON the head dot the body tool has it; Full Body press drags the head, asserted on the dragged joint, with a second aim on lower lip and chin more than 60 px from the head dot; negative control: a press ON the neck dot drags the neck); `c_input_test.py` jaw drag moves the jaw; `look_test.py` (highlight and gizmos).

### 6.3 Fingers (direct grab, CONTROLS mode and non-solver controls)

An elastic pull (`hand_bend.finger_drag`, `MultiDrag`): every finger control under the mouse (tip joint to whole finger, palm) turns a little, the pulled finger most; neighbouring fingers (name-swapped by index, middle, ring, pinky) copy a share `elastic * 0.6^distance`; the palm weighs `0.35 * elastic`. Cap per step 0.35 rad. Used only when the mode is Move and no level is held. Elastic is the same slider.

Dead leaf fold (automap, 7.3): a leaf bone whose total weight is under `DEAD_REL` 0.10 of its parent's, and that is nowhere the dominant bone of a vertex, is folded into its parent. The parent's tip joint is taken at the folded bone's tail.

Acceptance: `v611a_test.py` (dead-leaf, finger joints, tip), `m_test.py` (hinge direction towards the palm), `look_test.py` (default Puppet mode: a hovered fingertip gives a body joint, not a face grab control).

### 6.4 Twist and Rotate on the body

Rotate (Ctrl): the touched point on a section turns the section about its joint like a trackball, with a dead zone `ROT_DEAD_PX` 17 px (times UI scale) so a press near the pivot does nothing. Twist (Alt): turn about the bone axis only. The rotation follows what the mouse does on the screen (`SCREEN_ROT`, on): the grabbed point follows the mouse around the pivot. Maximum angle `MAX_ANGLE` 150 degrees per drag. With Fine (Shift) the dead zone shrinks with the Fine factor (4.1). A press on a joint dot with Ctrl or Alt acts as a touch at the middle of the bone that starts at the dot.

### 6.5 Bendy chains (Bend, Alt + right drag)

What the artist sees: hover shows the whole bendy chain's skin in orange and the part a drag changes in blue on top, with a label "chain  part". Drag: the grabbed skin point follows the mouse, the chain bows.

Rules (`bend2.py`):
- Chains: connected bendy deform bones with the same name stem (a numeric suffix `.001` is ignored). Cached by a fingerprint of the bendy deform bones (name, parent, connect, segments).
- Mechanism per node, decided once at scan time and cached per bones tuple: CURVE (the pose bone's own `bbone_curvein/out x,z`; tied at inner joins so tangents stay continuous), HANDLE (the custom handle bone's x/z location, when the curve properties are driven), TWEAK (the control the DEF bone copies or stretches to, x/z location; used when CURVE saturates, i.e. the turn does not grow with the property: ratio of the turn at 3h and h below 2; or when CURVE is driven and a tweak exists). If none: nothing bends there.
- Parts: start (point in the first third), middle, end (last third), elbow (the join between two chains: both bulge the same way).
- Solve: damped least squares in the view plane on the knob vector, Jacobian by finite differences (step `0.12 * limit`), at most 8 iterations per move, step cap 0.5 of the limit, 1 to 3 line-search steps; `keep_c1` keeps the tangent jump at tied joins under 5 degrees. `at_bound` is set when a knob is at 0.97 of its bound or more.
- Writes only the listed properties. Cancel restores exactly. Auto key keys exactly the changed (bone, path) pairs. One undo step per drag.
- Backspace (`reset_bend_at`): resets what Bend changed on every chain with a score of at least 0.15 at the point (so both arm chains at the elbow): curve properties go to 0, tweak and handle controls go back to the value logged before Bend first touched them. One undo step. If nothing is bent there, Backspace falls through to the joint reset.
- Fallback: if `bend2` raises, the v6.10 single-bone target is used and a counter `S["bend2_fallback"]` rises. A correct build never falls back.

Acceptance tests (`bend_test.py`, one rig per run): grabbed point follows the mouse (miss within 15 % of the drag, with a negative control that zeroes the Jacobian and must FAIL; a bound is accepted only when `at_bound`); the grab decides the expected part; displacement peaks in the right third and the far third moves less; elbow rounding; tangent jump under 5 degrees at tied joins; only the chain's own bones change; Backspace brings the skin back within 0.1 mm; Ctrl+Z after Backspace brings the bend back; Esc restores; Auto key keys the changed properties; no fallback.

Latest results of the Bend test (`bend_test.py`, one rig per run, `BB result` lines): `biped_light` 48 ok and `tube_arm` 32 ok (`v6_11_anim\logs\final_biped_light.txt`, `final_tube_arm.txt`), 0 failed. Other runs of the same test (`v6_11_pfix_keys\logs_bb\t_*.txt`) show 31 to 49 ok, 0 failed per rig (`tube_arm` 31, `biped_light` 43, `body_male` 46 and 49, `biped_heavy` 49, `body_female_real` 49); the count differs between runs. See "Bend honesty" below for what the numbers do and do not show.

Bend honesty (requirement of this spec: do not read "ok" as "solved"). Grabbed point against the mouse, last move of a drag, from the `point follows the mouse` lines:

| Case | Miss of the drag | What the log says | Sources |
|---|---|---|---|
| `body_male`, start of the upper arm | 7.7 mm of 21.0 mm (37 %) | Knob at its bound (`at_bound` True; knobs x/limit -1.0 and -0.46); accepted only because of the bound | `v6_11_anim\logs\final_body_male.txt`; knob row in `v6_11_fix\logs\final_body_male.txt` |
| `tube_arm`, elbow | 22.1 mm of 34.1 mm (65 %) | Knob at its bound; miss per move 10.3, 14.2, 18.2, 22.1 mm | `v6_11_cache\logs\final_tube_arm.txt`, `v6_11_fix\logs\final2_tube_arm.txt` |
| `body_female`, start | 9.7 mm of 18.1 mm (53 %) | FAIL line; `at_bound` flag False; knobs x/limit -0.44 and -0.5; miss per move 5.8, 6.5, 7.6, 9.7 mm | `v6_11_anim\logs\final_body_female.txt`; knob row in `v6_11_fix\logs\final_body_female.txt` |
| `body_male_real`, start | 2.9 mm of 22.2 mm (13 %) | Knob at its bound | `v6_11_anim\logs\final_body_male_real.txt` |
| `body_female_real`, start | 2.5 mm of 20.9 mm (12 %) | Knob at its bound | `v6_11_anim\logs\final_body_female_real.txt` |
| Middle and elbow grabs on the Rigify rigs | 0.0 mm (0 %) | The skin point follows the mouse | `final_biped_light.txt`, `final_biped_heavy.txt` in `v6_11_anim\logs` |

The same drags in repeat runs of the same code often log 0 mm: `body_male` start 0.0 mm of 20.9 or 21.0 mm and `body_female` start 0.1 mm of 18.1 mm (for example `v6_11_anim\logs\run2\final_body_male.txt` and `final_body_female.txt`; the 37 % row appears in 38 log files of the eight folders, the 0 mm row in more than 100). The cause is not found (section 18). The 65 % case on `tube_arm` repeats in every run.

Near the limb ends the chain saturates: more curve property gives little more skin movement. The prototype then steers through the tweak control where one exists. A per-limb strategy for the C++ version is a design item and is not solved here (section 17). The test accepts a miss only when the flag `at_bound` is set (REVIEW_2 B1 fix); the "ok" lines for those cases mean "at the bound", not "followed". Bend solve time is in 9.1.

### 6.6 Reset and Backspace

| Action | Scope | Rule |
|---|---|---|
| Header Reset (`facegrab.reset`) | Every pose bone of the rig | Location 0, rotation identity, scale 1 and bendy curves 0 on unlocked channels, switches and pins stay; solver memory cleared; pins re-planted where the joints end. With Auto key on, every changed bone is keyed. One undo step. Also resets the root or translate control's location. |
| Backspace over face or finger skin | The control under the pointer (or the last moved) | Location, scale and rotation to rest on unlocked channels; keyed with Auto key on. One undo step. |
| Backspace over a body joint | Decided: the joint's rotation and scale. | Line A today: rotation only (quaternion identity, or Euler zeros on unlocked axes). Line C (`v6_11_scalemerge\code\face_bridge.py`, `reset_joint`): rotation, and scale back to 1 on the unlocked axes of the joint's control and of its direct child controls (the Scale rule scaled those to keep their size), only the ones whose scale is not 1, each keyed with Auto key on. Location is reset by neither. Pins stay pins and are re-planted. The joined build `v6_11_final` was not read. |
| Backspace over a bent bendy chain | Only what Bend changed | See 6.5. |
| Sidebar "Reset pose to start" (`puppet.reset_pose`) | Every pose bone | Back to the pose the tool started with. One undo step. |

Rotation modes: AXIS_ANGLE bones are never reset or smoothed (10.2). A quaternion stored as (-1, 0, 0, 0) may never converge when smoothed.

### 6.7 Smooth

What the artist sees: Shift before the press (or the Smooth mode) and drag over a part: it relaxes gradually towards its rest pose, strongest under the brush centre, like sculpting. A thin ring at the pointer shows the brush radius.

Rules (`c_input.py`):
- Rate: 220 px of mouse travel relax a control under the brush centre by 63 % (`RATE_PX = 1/220`). A still mouse changes nothing. A step runs per `STEP_PX` 4 px of travel.
- Radius: on a face or finger area, `FACE_R` 0.30 of the head height (controls weigh in from influence `MIN_W` 0.12); on the body, `BODY_R` 0.10 of the character's bounding box diagonal (weight `(1 - d/r)^2` by distance to the bone segment). Bendy bones in range relax their curves.
- Relax moves each channel the share `a` towards rest: location times `(1 - a)`, scale towards 1, rotation by slerp (quaternion) or times `(1 - a)` (Euler); locked channels stay.
- Pins and locks: a joint with a pin, every joint on the way from it to the root, and a joint with a lock are skipped. A safety net undoes the stroke ("smoothing would move a pin: stroke undone") when a pin moved more than 1 mm anyway.
- Performance: the skin is re-read and the highlight rebuilt every `P_EVERY` 6 steps.
- Commit: one undo step "Puppet: smooth"; with Auto key on, every touched control is keyed (changed or not). Esc or right click restores every touched channel exactly.

Acceptance (`c_input_test.py`): the jaw offset falls monotonically; an arm control is untouched by a jaw stroke; one Ctrl+Z undoes the whole stroke; the Smooth mode without a key works.

### 6.8 Scale (Ctrl + right drag, or Scale mode)

Short form; the full rule is section 12. Gesture: Ctrl + right drag, or the Scale mode with a left drag. Factor: `2^(travel / 200 px)`, clamped to 0.1 .. 8 (`face_grab.py`: `scale_to(min(8.0, max(0.1, 2.0 ** (m_acc / 200.0))))`). On the body: the joint's own control is scaled on its unlocked axes, nothing is solved, the children keep their size, and the solver re-reads the lengths at the next press. On the face: the control's scale channels. Locked scale: a message, no drag. One undo step; Ctrl+Z takes it back. Backspace resets scale (decided; line C does it for the joint and its direct children, line A does not, see 6.6). Tests: `marry_test.py` "Scale mode never pulls" and "Alt + right button scaled a bone" (stale text: it is Ctrl + right now, REVIEW_3 N1).

### 6.9 Contacts over time, Bake, Auto key, undo

Auto key:
- Body drag with Auto key on: the controls the drag wrote are keyed at the current frame on release (key type EXTREME for the animator's own pose keys; keys the tool generates are GENERATED; contact on/off keys are MOVING_HOLD). The bones keyed are selected (option `select_keyed`) so a Dope Sheet with Only Show Selected shows them.
- Face, finger, bend and scale drags: only the changed channels, keyed on release.
- Smooth, Reset: see 6.6 and 6.7.
- Auto key off: nothing is keyed; the pose is just written to the bones.

Contacts (`puppet_v60*.py`, `puppet_v61_live.py`, `puppet_v62_edit.py`):
- With Auto key on, P (or O) at a frame makes a contact: a 0/1 custom property key pair on the bone (`contact`, `contact_rot`, `lock_stop`, `lock_rot`), constant interpolation. Value 1 at frame A, 0 at frame B: the joint is held on frames A to B-1 and free from B. No off key: held to the last key of the rig.
- The plant is the joint's world place on the first frame, read from the animation.
- Live mode (default): a `frame_change_post` handler solves the holds at evaluation time, in the tool and in normal mode, deterministic per frame (from the animator's keys of that frame, never from the previously shown pose). No generated key, no NLA layer.
- Bake (button "Bake holds to the rig"): writes one separate action `<rig> Puppet Contacts` on one NLA track `Puppet Contacts`, combined under the animator's action, in slices from a timer with a progress meter (Esc cancels); keys on whole and half frames where the held joint would be more than `TOL_L` 0.25 mm off. The keys of the layer use LINEAR interpolation (`INTERP` in `puppet_v60_layer.py`); the contact on/off keys on the bone properties are constant (question 9 in section 17 compares this with the decision text). State line: Live (not baked), Baked up to date, Baked out of date. "Remove bake" takes it away.
- The animator's own key inside a contact wins on its frame; the contact is reported as broken by N mm; the key fades into the hold between neighbouring keys over 3 to 12 frames (`H_MIN`, `H_MAX`); nothing else moves on that frame (rule b).
- Hold tolerance `hold_tol_mm` 1.0 mm; blend `hold_blend` 4 frames (the legacy hold fade). Release Blend (default 3) is a different setting: 14.3.
- Other hold methods (rig IK, IK holder with an Empty in the collection `Puppet Contacts`, reduced in-between keys) exist in the prototype; the default mechanism is the layer.

Undo:
- One undo step per completed gesture (drag, stroke, reset, pin toggle, contact action, bend reset), pushed with `ed.undo_push` or by operator flags. Body drags are one step through the operator's `UNDO` flag.
- After any undo or redo: the solver memory is dropped, pins are re-read from the state, the pin-versus-joint check runs at the next tick, skin caches are invalidated, the highlight is rebuilt at the next move.
- Tests: `f_test.py` F5 (Ctrl+Z of a Bend drag is ONE step, skin back within 0.1 mm; two Ctrl+Z in a row walk back to a state saved with Subdivision on, the tool puts its settings back and keeps running; negative control `F_NOGUARD`), `bend_test.py`, `c_input_test.py`.

Animation requirements (live hold precision, release, first key, key scope, scrub, bake times): section 14.

Caveat: live holds exist only while the tool code is loaded. Plain Blender plays the contact property keys and the animator's keys, but not the holds, unless they were baked (see 10.1, M9).

---

## 7. Rig mapping

### 7.1 What the solver needs (the map)

A map (format 2) gives: `armature`; `meshes`; `joints` (name, `parent`, `bone`, `end` = head or tail, `kind` = ball, hinge or tip, `hinge` axis and `range_rad`, `box_rad` limits, `read` = the bone to read instead); `fk` (joint to control bone and gain); `mesh_follow` (deform bone to joint); `pins` (parts and default pins); stage hints (root, trunk, chest, girdle, share groups, `solver.limit_w`); frame (`fwd`, `up`, `lat`). The skeleton is built from data; no joint names are in the solver code.

### 7.2 Where the map comes from

- Plain skeletons: `automap.auto_map` (7.3). Reads bones and skin weights only.
- Rigify bodies: an authored JSON map per rig family (`maps/rigify__biped_light__readorg.json` and the marriage maps used for the `body_*` rigs): deform bones named as joints, FK controls as writers, ORG bones as readers. Finger joints are added in memory by Rigify bone names (`DEF-hand.L`, `f_index.01.L`, `thumb.01.L`, `ORG-*`). This is a per-add-on adapter. The requirement is no such adapter (10.1, M1).

### 7.3 Automap rules (plain rigs)

Rules R1 to R10, each reported with its numbers:
- R1 twist halves: a child is merged into its parent when it is the only deform child, connected, straight, same length within 10 %, has a child, and the joints around are bent at least 3 degrees (`TWIST_DEG` 0.2, `TWIST_NEIGHBOUR_DEG` 3).
- R2 main path: from the root along the child with the biggest subtree to a leaf. R3: limb branches have at least two segments; single leaves on the trunk are folded into their parent.
- R4 chest: the path joint (not the root) with the most limb branches, at least 2, ties towards the head. R5 stages: root, trunk up to the chest, neck joints, girdle (first joint of a branch with 4 or more segments).
- R6 limb classes: paired (a mirror branch exists: limbs with hinge rules), midline (tails: ball joints), other (free chain). R7 hinges: in a paired limb, a joint with rest bend at least `HINGE_DEG` 3 degrees becomes a hinge in the plane of the rest bend; straighter joints get `straight` limits.
- R8 limits by class (degrees, box half-ranges): root 3; spine 50; neck and head (35, 45, 35); girdle 90; limb root (176, 96, 96); end segment (120, 68, 68); tail (50, 57, 50); straight (150, 20, 20).
- R9 pins: a leaf whose tip is on the ground band (3 % of the size) is a foot, pinned by default; `FOOT_BAND` 0.06. R10 size: longest dimension; scale outside 0.25 to 10 m is rescaled to 1.75 m.
- Dead leaf fold (`DEAD_REL` 0.10): see 6.3. The character's yaw from the bones is read, but the frame is otherwise fixed (`forward = [0, -1, 0]`); an object rotated in the scene is handled by transforming into armature space (test `V611A_MOVE_OBJ`), not by the frame (unverified for all rigs).

### 7.4 What is assumed, muted and restored on Mixamo-style control rigs

Assumption: the deform bones of an automap rig are the bones that move the skin and can be written directly. A Mixamo-style control rig breaks that: the deform bones copy `Ctrl_*` bones. The tool mutes exactly this pattern and nothing else (`v611a_plain.py`): a constraint of type COPY_TRANSFORMS (or all-axes COPY_ROTATION) on a deform bone, enabled, influence at least 0.999, REPLACE mix, whose target is the same armature and whose subtarget is another bone that is not a deform bone. Never muted: partial influence (twist bones), Child Of, Armature constraints, IK, limits, copies of a deform bone, anything on a non-deform bone. What was muted is recorded in the armature's custom property `bfa_puppet_muted` (a JSON list of [bone, constraint]); the HUD says it once. Restored on exit, on save (and re-muted after the save), on undo healing and on load of a recovered file. The prototype applies the mute on the "custom/auto" launch path, not on the "plain" path (10.2).

### 7.5 Known rig types and results (final logs, ok / failed per group)

| Rig | Type | Result |
|---|---|---|
| `body_male`, `body_female`, `body_male_real`, `body_female_real` | Rigify, authored map, fingers added | slice A 32 to 33 ok, I 8, marry 11, look 36, merge 12, polish 26, slice C 27, all 0 failed. `body_female`: one Bend failure (53 % miss). |
| `biped_light` | Rigify, light skin | A 4, I 2, marry 5, look 20, polish 26, C 19, BB 48 ok, 0 failed. |
| `biped_heavy` | Rigify, solidified clothes | A 33, I 8, marry 5, look 23, merge 12, polish 26, C 19, 0 failed. |
| `mixamo_light`, `mixamo_male` | Mixamo-style control rig, automap | A 4 / 33, I 2 / 3, look 8, polish 26, C 17, F 4 ok and 1 skipped, 0 failed. No face controls found: no head patch in Full Body. |
| `tube_arm` | Bendy tube, automap | marry 5, look 18 ok and 1 failed ("bend middle: best part is elbow"), polish 25, C 19, BB 32. F: 2 failures (stale check, see 10.3). |

Shared acceptance runner (prototype): `t.sh <rig>` opens a self-quitting window and prints `MT|` lines; groups: `v611a_test` (A), `v611i_test` (I), `marry_test`, `look_test`, `m_test` (merge), `p_test` (polish: Level, Full Body, Ctrl+wheel up and down, Page Down, Home), `c_input_test` (slice C), `bend_test` (BB), `f_test` (F), `r2_test` (exit paths).

Newer test groups (r3; `ok` / `failed` per run, the logs of line A, B and C):

| Group | Result | Sources |
|---|---|---|
| `H` (gestures on five keymap setups, plus a user-keymap section) | `body_male` 132 ok, 0 failed | `v6_11_pfix_input\logsin_h_body_male.txt` |
| `U` (UI trim, Fine, wheel, menu, Esc, first-key hold, Release Blend foot) | `body_male` 37, `biped_heavy` 32, `biped_light` 32, `mixamo_light` 31 ok, 0 failed | `v6_11_pfix_input\logsin_u_*.txt` |
| `L` (Crisp outline) | `body_male` 13 ok, 0 failed | `v6_11_pfix_input\logsin_l_body_male.txt` |
| `K` (scoped keys, hold key, Release Blend, bake; line B) | `body_male`: 18 ok (release) and 12 ok (scoped keys); `mixamo_male` in the last run: 18 ok and 11 ok; the earlier run had 2 and 1 failures | `v6_11_pfix_keys\logs\chain_k3_bash_k.sh_*.txt`, `chain_k4_bash_k.sh_*.txt` |
| `SC` (scale; line C) | 37 to 42 ok per rig, 0 failed | `v6_11_scale\logs\sc_<rig>.txt` |
| `RE` (re-entry) | every rig: cache hit, same controls, `W` difference 0.0 | `v6_11_cache\logs\chain_re_<rig>.txt` |

---

## 8. Visual feedback

| Element | Rule |
|---|---|
| Skin highlight (face, finger, Full Body orphan, sections) | Two styles only (decided): Soft, and Crisp = the fill plus an outline. Vertex alpha carries the influence weight. Soft: opacity = `w^1.2`, no line. Crisp fill: a smoothstep between two thresholds: `k = min(1, 5 t)`, half width `max(0.03, 0.5 (1 - t)^0.55)` around 0.5 (t = Tightness, which stays as a child of Crisp), opacity = mix(Soft, smoothstep, k); alpha is clamped to 1. Crisp outline (line A, `look.py`): a band on the contour where the interpolated weight is 0.5, 1.5 px wide x UI scale x pixel size (`u_line` is the half width 0.75 px times `max(0.2, ui_scale) x max(1, pixel_size)`), anti-aliased, in the patch colour. Its strength is the fill's own factor: hover fade x tint strength x gizmo opacity on body sections, Highlight opacity on face patches. No line where the weight has no gradient (guard `smoothstep(1e-4, 4e-4, fwidth(w))`, so flat 0.5 areas get none). Opacity gain `SKIN_ALPHA` 0.34 times the Highlight setting. Measured (`v6_11_pfix_input\logs\fin_l_body_male.txt`, test `L`, 13 ok, 0 failed): line coverage on a ramp patch 304 px against 270 expected (a 180 px contour x 1.5 px) at UI scale 1.0 and 376 against 405 (2.25 px) at 1.5; on a flat 0.5 patch 0 (the shader without the guard paints 25200 of 25200 px, so the check can fail); a factor of 0.4 gives 0.40 of the line. Not tested: HiDPI (pixel size above 1), Metal, Vulkan. |
| Highlight drawing | Lifted towards the camera by `LIFT_M` 1.5 mm (in view space), a depth-only pass first so only the front-most skin is tinted once. Fade in `FADE_IN` 0.22 s, fade out `FADE_OUT` 0.30 s; a new control cross-fades; the same control updates in place during a drag. Redraws only while something fades. |
| Level colours | Blue (0.20, 0.45, 0.95) for the smallest, mid (0.78, 0.50, 0.62), orange (1.0, 0.55, 0.0) for the broadest and Full Body. Bone Colors option replaces them with the bone's colour. |
| Bend colours | Whole chain skin orange, the part a drag changes blue on top at gain x1.7; under the blue the orange is dimmed to 25 %. |
| Body section tint | Hover tint peak alpha 0.55, fades 150 / 220 ms. Pins red-orange, locks blue (below). Hover and drag colours come from the theme (object selected and object active). |
| Joint dots and marks | Pin location = filled dot, pin rotation = ring, lock stop = filled square, lock rotation = square outline, white casing. Radii at UI scale 1: base 4 px, ring 10.9, outline half side 7.5. Colours: pins orange live (1.0, 0.55, 0.0), ochre red when recorded (0.76, 0.23, 0.10); locks blue (0.16, 0.38, 0.95), purple-blue when recorded (0.33, 0.17, 0.70). |
| Label | No "control NN %" text at the pointer and no icon or flag at the mouse (done in the prototype, M7: the face hover keeps its label in the data, "jaw_master   75 %", and draws no text at the pointer; test `U` U2 in `fin_u_body_male.txt`). Body drags show a status line. Still drawn near the pointer: the Smooth brush ring and the drag line's grab dot (section 17). |
| Drag line | From the grab point (a dot of 5 px radius) to the pointer, width 5 px black and 3 px orange (times UI scale). No glyph at the pointer. |
| Mode bubble | A round bubble, radius 14 px x gizmo size / 80 x UI scale, in the row of the navigation gizmo buttons, directly left of the navigation pill (pill left edge 223 px x scale from the free edge, middle line 21.5 px x scale below the top; with no pill it sits below the headers). Background the pill's grey (0.224). Shows the real header icon (Move, Rotate, Scale, Bend, Twist, Smooth) at about 70 % of the bubble. Lit orange (ring and icon) while a momentary key (Ctrl, Alt, Shift) or a right-button drag holds the mode. Fine is not drawn on it. |
| Level gizmo | Rounded panel (theme tooltip colour, roundness from the theme), 310 x 40 px x UI scale: wedge icon that grows and goes blue to orange (Full Body: body silhouette in orange), blue-to-orange rail with a handle, one tick per control on offer under the pointer, "NN %" text, a pin dot while a level is held. Shown for `SLIDER_HOLD` 1.6 s after a change, with a 0.4 s fade; shown with nothing under the pointer when the header slider moves. |
| Progress | Panel with a bar and "Building Puppet   NN %", centred, below the headers. |
| Smooth brush | A ring at the pointer: black 1.6 px, white 1.0 px, radius in px from the world radius at the skin point. |
| Show Control | The rig's custom shape of the chosen control, 4.5 px black and 2.2 px level colour; with Nearby, ghosts of controls within the radius in white at 28 %. |
| Drawing scope | The extras (bubble, brush ring, drag line) draw only in the tool's own 3D view. The highlight draws in every view of that scene (10.2). |

Panels use the theme (tooltip colours and roundness) and scale with the UI scale (at least 0.8).

---

## 9. Performance

### 9.1 Measured in the prototype

Per mouse move, median (p90; worst), ms, from the `MT| TABLE ... I6` lines (Python, one window run, simulated moves). The same rig gives different values in different runs; every run found is shown.

| Rig | Body drag | Face drag | Sources |
|---|---|---|---|
| `body_male` | 46.4 (49.9; 60.7) and 57.6 (60.1; 71.5) in two runs | 9.6 (10.6; 11.2) and 12.6 (13.6; 15.5) | `v6_11_fix\logs\full_i_body_male.txt`, `v6_11_fix\logs\final_I_body_male.txt` |
| `body_male_real` | 53.6 (62.6; 74.3) | 11.1 (13.4; 22.0) | `v6_11_fix\logs\chain_I_body_male_real.txt` |
| `mixamo_male` | 13.5 (16.5; 24.2), 15.1 (17.5; 28.7) and 16.3 (20.9; 54.5) in three runs | no samples (no face controls) | `v6_11_fix\logs\full_i_mixamo_male.txt`, `final_I_mixamo_male.txt`, `chain_I_mixamo_male.txt` |

Summary: a body drag costs 46 to 58 ms per step on the Rigify bodies and 13 to 16 ms on the Mixamo-style rig (medians). The 25 ms `BUDGET_MS` is a solve budget; the move total is higher because the rig write-back (Rigify) needs several evaluation rounds. Elastic above 0 turns the finite-stiffness problem on for every limb drag, which costs more than the limb-only solve.

Bend drag, solve time per mouse move, median / worst in ms (8 moves per part, `bend_test` `info` lines, "grabbed part" as named):

| Rig | start | middle | end | elbow | Sources |
|---|---|---|---|---|---|
| `body_male` | 20 / 93 | 7 / 28 | 10 / 23 | 7 / 16 | `v6_11_fix\logs\user_custom_rigify__body_male_20261219_042634.out.txt` |
| `body_male` (later run) | 26 / 111 | 7 / 39 | 12 / 27 | 7 / 19 | `v6_11_anim\logs\user_custom_rigify__body_male_20261219_092213.out.txt` |
| `body_male_real` | 11 / 52 | 6 / 36 | 6 / 23 | 6 / 16 | `v6_11_fix\logs\user_custom_rigify__body_male_real_20261219_045529.out.txt` |
| `body_female_real` | 11 / 47 | 7 / 27 | 10 / 75 | 6 / 17 | `v6_11_fix\logs\user_custom_rigify__body_female_real_20261219_050416.out.txt` |
| `biped_light` | 2 / 16 | 2 / 14 | 2 / 15 | 2 / 6 | `v6_11_anim\logs\final_biped_light.txt` |
| `biped_heavy` | 5 / 17 | 5 / 29 | not in this file | not in this file | `v6_11_anim\logs\final_biped_heavy.txt` |
| `tube_arm` | 1 / 2 | 1 / 2 | 1 / 2 | 2 / 5 | `v6_11_fix\logs\final_tube_arm.txt` |

The brief's "7 ms median, worst 42 ms on `body_male`" is half confirmed: the median of the middle part is 7 ms in both runs; the worst is 28 and 39 ms. The start of the upper arm is the slow part (median 20 and 26 ms, worst 93 and 111 ms). A worst of 42 ms appears only in the negative control of the later run, which is not a real drag. `tube_arm` median 1 ms is confirmed; `biped_heavy` 5 ms is confirmed.

Hover rows (`I6`): Smooth step median 0.11 to 1.45 ms (`full_i_body_male.txt`, `chain_I_body_male_real.txt`); Bend hover median 0.13 to 0.24 ms, worst 53.2 ms on `body_male` (the first-use stall, `final_I_body_male.txt`).

Scan: first entry 3.8 to 5.5 s on the four Rigify bodies in the re-entry run (table in 3.2); 3.05 s at best and 13.9 s at worst over 1721 scans. Re-entry 17 to 99 ms, and 185 ms once (section 13). Scrub in a shot and release cost: section 14.

### 9.2 Proposed targets for C++ (proposal)

| Item | Target |
|---|---|
| Body drag, per mouse move | at most 8 ms on a Rigify body (one 120 Hz frame); solver step with the rig evaluated natively, no Python round trip |
| Face / finger drag | at most 4 ms (one depsgraph evaluation of the grabbed vertex's object, not a full mesh read) |
| Hover (any), Smooth step, Bend hover | at most 1 ms |
| Bend drag | at most 4 ms median, using a single-vertex evaluation in the line search |
| Scan | at most 1 s for 800 evaluations (batch the nudges, evaluate only the objects that depend on the control), run on a worker, cancellable, cached per rig and mesh state, invalidated by a fingerprint of the bones and weights |
| Tool start to first hover | first entry at most 1.5 s on a Rigify body, UI alive during the scan; re-entry at most 100 ms (the prototype does 17 to 99 ms, 185 ms once) |
| Memory | `W` is controls x vertices of float32 (about 120 x 14 000 x 4 = 6.7 MB); keep it sparse above that |

---

## 10. Known weaknesses and open questions

### 10.1 Open / mismatch (the code against the decisions)

Status words: open = decided or required, not met; decided = decided, described in the sections named; done = built in the prototype and checked by the test line named; met = met in the prototype (no test line needed).
Lines A, B and C are the code lines of the header of this document. "Done" means done in that line; the joined build was not read.

| # | Decision | Status and what the prototype does |
|---|---|---|
| M1 | Works on ANY rig, no per-add-on adapters | Open, not met. Rigify bodies run on authored JSON maps; finger joints are added by Rigify bone names (`DEF-hand.L`, `f_index.01`, `ORG-`); `v611a_plain` targets the Mixamo control-rig pattern; the face and finger code uses name regexes (`HEAD_NAME`, `FINGER`, `FINGER_RX`); mirror pairs come from L/R name tokens. Only the automap path is rig-agnostic, and it needs the dead-leaf and control-rig rules to cope. |
| M2 | Shift = fine | Done, line A. Body drag with Shift: 0.25 of the plain drag; rotate 0.26, twist 0.27; no jump at the toggles (test `U` G1, `v6_11_pfix_input\logs\fin_u_body_male.txt`, 37 ok). Face, finger and bend drags had it before. |
| M3 | Plain wheel stays navigation | Done, line A. Plain wheel navigates at idle and in body and face drags; Ctrl + wheel does nothing mid-drag and the view stays (test `U` G2 and `H` G2 rows on all keymaps). |
| M4 | One Elastic slider, no bloat | Done, line A. Header, Puppet Options, sidebar, both context menus, Overlays and the pie menu draw none of the removed options; the recorder has a control that catches them (test `U` U1). The fixed values are in 4.4. |
| M5 | Level and Elastic reachable in the right-click menu | Done, line A, over a joint, skin and empty space (test `U` G3, and `H` G3 on all keymaps). |
| M6 | Pen-only use | Open. Modes, Smooth, Twist, Scale, Bend, Fine, Level, Full Body and Reset are header and shelf buttons, so a pen can reach them. Pins need keys P/O/L/J/U or a double-click or the context menu; whether a pen's barrel button gives a right click is not known to the code (unverified). Page Up / Page Down / Home are keyboard-only. The gestures use the right button and modifiers: reachable by header buttons only for a lost gesture (4.1). |
| M7 | Only two highlight styles; no icon or flag at the pointer | Done for the label and the styles, line A: no "control NN %" text (test `U` U2); Crisp has its outline (test `L`, 8). Still near the pointer: the Smooth brush ring and the drag line's grab dot (section 17). |
| M8 | Panels in existing tabs, no new tabs | Met: Tool Shelf "Tools" tab, sidebar "Tool" tab, Overlays sub-panel. |
| M9 | Nothing tool-specific may be required to play the animation | Open. Pose keys are ordinary. Contact holds are solved live by the tool's frame handler and are not seen by plain Blender until baked: with the tool code not loaded and no bake, the held foot drifts 203 mm and the held hand 424 mm from the plant on `body_male` (section 14, A2). Baking adds a second action and an NLA track and took 37 to 118 s on the test shots. Bake-free contacts are Tier 1 design work. Some hold methods add Empties and IK constraints. |
| M10 | (Old brief) scan under 3 s | Not met, and dropped as a claim. First entry 3.6 to 5.5 s on the Rigify bodies, 3.05 s at best of 1721 scans. The re-entry requirement is met (section 13). |
| M11 | (Old brief) body drag about 46 ms | Replaced by measured values: 46 to 58 ms on Rigify bodies, 13 to 16 ms on the Mixamo-style rig (9.1). Bend drag: median 7 ms on the middle part of `body_male`, 20 to 26 ms on its start part. |
| M12 | Mirror | Open. Partner pin has full pin weight, so an asymmetric pose may make the partner fight (review S9). `up` comes from the rest map. Scale mirrors only when Mirror is on (12.4). |
| M13 | Hands default "the puppet way" with a switch to Controls | Met (`puppet_hands`, default PUPPET). The switch sits in Puppet Options, not in the header or shelf. |
| M14 | Level = percentage; 100 % = Full Body; Ctrl + wheel enters and leaves | Met and tested (`p_test`; test `U` G5: leaving by the wheel writes the level once). |
| M15 | Face press in Full Body drags the head | Met (`press_orphan`, tested G3). Not met where the scan finds no face control (Mixamo-style rigs): there is no head patch and the press falls to the nearest dot or section. |
| M16 | "Building Puppet" text | Met. The check is not machine-verified (`m_test` M13 reports "not machine-checked"). |
| M17 | Show Control only in Overlays | Met. |
| M18 | Header content | Met: header as in 4.2, Level and Elastic in the header and in the right-click menu, Fine toggle kept. |
| M19 | Pose Options replaced by Puppet Options | Met by wrapping the header's mode-settings draw. The wrap is removed on exit. |
| M20 | Esc | Done, line A. At idle nothing happens and the tool keeps running (header draws 10 properties, hover answers); in a body or face drag Esc cancels it (test `U` G4). |
| K1 | (new) First key of a never-keyed channel also keys the old value as a hold | Done, line B (14.1). |
| K2 | (new) P keys only the contact, the path to the root and what the hold changed | Done, line B (14.2); untested cases in section 18. |
| K3 | (new) Release Blend | Done, line B, with open points (14.3, section 17). |
| H1 | (new) Navigation wins; per-keymap table | Done, line A (4.1). |

Settled by the project lead on 2026-12-19: gesture set (4.1), UI trim (4.2 to 4.7), scale rule (section 12), re-entry (section 13), animation (section 14).

### 10.2 Known weaknesses and open questions

Taken from the reviews (status as of the last code) and the code. REVIEW_2 items S4 and S5 (stale bend caches; Backspace on driven curves) are fixed in the code but not run (not tested in a window); item 9 and 12 below are partly those.

1. Bend near limb ends saturates on Rigify: the curve properties at ease-0 ends do not grow in proportion. The prototype then steers through the tweak control (TWEAK) where one exists; where none exists the knob hits its bound and the grabbed point falls behind (numbers in 6.5, "Bend honesty"). Open: a per-limb strategy for rigs without tweak controls; a design item for the C++ version.
2. Scale then pose: the main cause is fixed in the prototype (section 12: wide clip, lengths re-read, children keep size). Open items are listed in 12.5.
3. AXIS_ANGLE bones are never reset or smoothed, and `offset()` reads Euler for them; auto key keys the wrong path for them.
4. Re-entry: done in the prototype (section 13: scan kept per rig by fingerprint, 17 to 99 ms, 185 ms once). Open there: two armatures in one scene, File > Open in a window (not tested), and the pose dependence of a reused scan (section 17, question 7).
5. Known gap: tool settings do not show on a duplicated window. This is general Bforartists GUI work, to be done later, not part of this tool's scope. Cause in the prototype (unverified): The prototype keeps one `S["area"]`, one running operator, and draws the header only when `context.area == S["area"]`, so a second 3D view or window has no header and the extras only draw in the tool's view. A native tool-settings region would fix it. In the prototype, the highlight draws in every 3D view of the scene, because the draw handler is added for the whole space type.
6. Fixed in line A (M20): Esc at idle does nothing to the tool; Esc in a drag cancels it. Only an error shows Restart, and only a tool switch restarts.
7. During the first-entry scan all events are swallowed except Esc: no orbit, no zoom while "Building Puppet" shows. A re-entry has no such state.
8. Smooth: a joint's parents are protected (fixed), but the cost is a Python loop over every FK joint and bendy bone per step (coalesced to every 4 px, with a read every 6 steps). Not coalesced to a timer.
9. First-hover stalls in Bend mode were reduced (`prime_weights`), but `_saturates` still evaluates the depsgraph three times per chain end on first use and changes the pose during a hover; `_src` runs a KD-tree loop for solidified meshes. Move both to the end of the scan.
10. Bend drag cost: each move runs up to 8 iterations with up to 3 depsgraph evaluations and a full mesh read each; the measured solve time per move on the real bodies is a median of 6 to 11 ms and a worst of 36 to 111 ms (9.1). Use a single-vertex read in the line search, a relative tolerance and coalescing.
11. A bone rename or an added or deleted bendy bone is handled by the chain fingerprint and `reset_state` at Restart; `LOG` survives and is keyed by `session_uid`. Ties and saturation are measured once per session at the pose of the first drag and go stale after roll or length edits. `STATE["part"]` hysteresis is keyed by chain index and rig name.
12. Backspace on a bendy chain zeroes every curve property of the chain's bones, including values the animator set by hand and driven properties (a driven property reads back its driver's value, so the reset reports a change every time and may try to key it). Skip driven pairs, or reset only what Bend wrote (`LOG`).
13. Keys: the Reset also zeroes the root or translate control, so a shot jumps to the armature origin. Reset with Auto key keys every changed bone including mechanism bones. Reset bypasses the contact write-down (`after_action`).
14. Palm and finger frame: derived from the rig's own frame in armature space (fixed in v6.11). Four-finger hands use the outermost two fingers. Still unverified on palms-forward or palms-up rest poses.
15. Mirror plane is built at the press from the thighs, fallback rest lateral; the character's up comes from the rest map.
16. Elastic curve is provisional (one rig, one 300 mm pull; table in 6.1). Elastic above 0 turns the finite-stiffness problem on for every limb drag, which is slower than the limb-only solve (body drag 46 to 58 ms on Rigify).
17. Scene Simplify and subdivision 0 change what the artist sees while the tool runs (the view shows the unsubdivided mesh). A native tool should read the skin point without changing the scene (the evaluated-mesh API gives the base-level vertex for each displayed point).
18. The tool hides other armatures and the bones overlay while active (default on) and restores them; a crash between leaves hidden objects (they carry a property and are given back at the next load).
19. Right-click default is the context menu; the pie menu setting stays a prototype option. Choose one for the port.
20. The prototype's contact system has three hold methods and a bake; the decision of which one the port keeps (layer, keys, IK) is open.
21. Tool is started by a launcher script. The native tool must start from the toolbar and must work when an animator switches objects or opens a second window.
22. A bug in `look.draw_icon`: the trailing `return True` and the blend reset sit inside a comment, so the function returns None and leaves the blend mode as is. The callers do not check the return value, so it works by luck; do not port it as written.

### 10.3 Test honesty (what the acceptance tests cannot prove)

Still true:
- `m_test` M13 (the "Building Puppet" text) is a note, not a check.
- `v611i_test` I3, I4 and I6 run only with `V611I_FULL=1`; without it they print one skip line (the numbers in 9.1 come from the FULL runs).
- I3 and G4 use an absolute 300 mm pull and absolute travel thresholds; scale them by the character height in the port.
- `f_test` F5 still expects the GPU subdivision preference to be off after the second Ctrl+Z, but the tool no longer writes that preference. The check fails on `tube_arm` for that reason (stale check, not a tool failure; `v6_11_cache\logs\final_tube_arm.txt`).
- `look_test` "bend middle" on `tube_arm` fails: the point the test aims at is classed as "elbow" by the chain rule. Whether the aim point or the rule is wrong is not decided.
- Some hover and bend checks skip when the aim function finds no suitable skin point; the aim uses the implementation's own decision.
- Tests are Python window tests with simulated events in a real window. Simulated events do not pass through Emulate 3 Button Mouse, so that row of the keymap table cannot show an orbit (the test prints SKIP).
- The scale checks in `marry_test.py` and `c_input_test.py` pass whenever the rig locks scale.
- Test `K` K1 on a rig with neither a face nor a bendy bone ends in an `info` line with no check (`mixamo_light`).
- Test `K` S4 compares the keyed list with whole-pose keying and measures the tool-off pose on a biped; it has no quadruped and no carry mode "hang" or "room".

Fixed since r2:
- The `H` test no longer takes the detector's own answer as the expected result: it compares with a hand-written table of what each keymap binds (`H` "the detector's lost gestures ... equal the hand-written table"), and has a user-keymap section with controls that fail with the old reader (`H` S1).
- The Emulate 3 Button rows print SKIP, not ok, for the orbit.
- The Industry Compatible navigation check has an expectation per keymap (no plain middle orbit there).
- Crisp: the `L` test measures the line width at UI scale 1.0 and 1.5 and a flat 0.5 patch.
- The `K` tests carry "PROOF" lines: each fix is switched off and the check must fail.
- The body_female run with six slice A failures (earlier log `final_run_body_female.out.txt`): cause unknown (unverified); the later runs pass.

---

## 11. Suggested order for the C++ port

Principle: port the data and the solver first, with the Python tests as the oracle; then gestures; then the rig reader; then the polish. Keep the prototype running side by side as the reference: run the same `MT|` scenarios against the C++ tool.

| Step | Port | Acceptance (from the Python tests) |
|---|---|---|
| 1 | Skeleton and map data (`skel_gen`), forward kinematics, joint limits, pins and locks, the staged solver with soft limits and Elastic (`solve_puppet`, `solve_priority`) as a library with no UI. | `v611a_test` pins, Elastic and finger checks; `m_test` limits; the `MT\| TABLE I3` rows (chest, hips, head travel within a tolerance of the Python numbers); pin error under 0.1 mm. |
| 2 | Body drag gesture: pick (5.6), surface drag, Move/Rotate/Twist, release, cancel, one undo step, Auto key, the rig write-back (controls written relative to the evaluated pose). | `marry_test`, `c_input_test` body parts, `v611i_test` I2. |
| 3 | Automap and the control-rig mute (and a rig-agnostic replacement for the Rigify maps, M1). | `v611a_test` R-S2 and dead-leaf checks on `mixamo_*`, `tube_arm`; a plain armature with no Rigify names runs the whole body test set. |
| 4 | Face and finger grab: the scan (native, kept per rig by fingerprint, section 13), candidates, levels, Full Body, face drag (Jacobian, damped least squares). | `f_test` G3, `p_test` (Level, Ctrl+wheel up and down, Page Down, Home), `look_test` highlights, `c_input_test` jaw. |
| 5 | Header, shelf, context menu, Puppet Options, Overlays; mode bubble, level gizmo, highlight shader. Native tool-settings region (fixes the duplicated-window report). | `c_input_test` C4 and `m_test` M12/M14/M15 (header content, options popover, shelf, Full Body sync); pixel measurements of the bubble at two UI scales. |
| 6 | Bend (chains, mechanisms), Backspace, Reset, Scale, Smooth. | `bend_test` (with its negative control), `c_input_test` Smooth, `f_test` F4 and F5. |
| 7 | Pins over time: contacts, live holds, bake, Release Blend, scoped keying (section 14). Decide the method (10.2 item 20) and the file footprint (M9); bake-free contacts are Tier 1 design work. | `puppet_v60` / `v61` / `v62` tests of earlier versions (`tests/p60`, `p61`, `p62`, not in this folder, unverified). |
| 8 | Safe exit: undo/redo/save/load healing, one clean-up path, no scene or preference writes. | `v611i_test` I4, `r2_test` (exit paths). In C++ the scene writes should disappear (10.2 item 17). |

Core change or add-on (proposal):

| Part | Where |
|---|---|
| Tool, gestures, solver, scan, highlight shader, header and shelf panels, overlays, undo, Auto key | Core (C++ in `editors/`, `animrig/`, `blenkernel/`): needs the depsgraph, the tool-settings region, the overlay engine, native performance. |
| Bendy-bone steering and Smooth | Core (pose editing). |
| Automap and any rig reader | Core, rig-agnostic. No Rigify names. A Rigify bone-collection reader may be an optional add-on that only supplies hints, never required. |
| Contacts, bake, hold methods | Decide: core operator for the bake; the live handler would need to be native to avoid the "plain Blender does not see it" gap. Until decided, keep it an add-on. |
| Sidebar pin/lock list, notes, test hooks (`MT\|`), launcher, version label | Not ported; the pins list can be a small native panel. |
| DNA | None needed. Pins and contacts may live in custom properties; if stored natively, add versioning and keep files loadable in Blender. |

Sizes (for planning): `puppet_window.py` 210 KB, `solve_puppet.py` 122 KB, `face_grab.py` 71 KB, `puppet.py` 136 KB, `puppet_v57.py` 87 KB, `puppet_v59.py` 63 KB, `bend2.py` 35 KB; the files marked `puppet_v59` and `puppet_v60*` carry the contact history and have several superseded paths (the port should read `puppet_v60.py`, `puppet_v61_live.py`, `puppet_v62_edit.py` only).

---

## 12. Scale rule (verified in `v6_11_scale/code`, merged in line C `v6_11_scalemerge/code`)

### 12.1 What the artist expects

Scaling a limb segment makes that segment bigger (longer and thicker). The segments after it move with its end but keep their size. The solver must then drag the scaled character as it looks, with no offset between the pointer and the skin.

### 12.2 The gesture

- Ctrl + right drag (line A; line C, built on the merged base from before the polish run, still has Alt + right drag), or the Scale mode with a left drag.
- Factor = `2^(travel / 200 px)`, clamped to 0.1 .. 8 (`face_grab.py`: `scale_to(min(8.0, max(0.1, 2.0 ** (m_acc / 200.0))))`). Right or up is bigger.
- The joint's own control is scaled on its unlocked axes (`ScaleDrag.scale_to`). Nothing is solved while scaling.
- Locked scale on every axis: the HUD says "cannot be scaled (locked by the rig)". If the evaluated size of the read bone changes by less than 2 % for a factor that is more than 5 % away from 1, the HUD says the rig ignores the scale (limb in IK?).
- Backspace over a joint resets the scale (decided). Line C: the joint's control and its direct child controls go back to 1 on unlocked axes (6.6).

### 12.3 How the lengths are re-read (`scale_sync.py`, `puppet.py` `refresh_lengths`)

| Item | Value |
|---|---|
| When | At the start of every read of the rig pose (every press without a remembered pose). The remembered pose is dropped as soon as the rig's joints move, which a scale does. |
| Trigger | Any read bone of the map has an evaluated scale: the matrix column norms deviate from 1 by more than 2e-3. Also once more when the scale has just gone (the rest lengths are put back). |
| Re-read | Segment length = the rig's distance between a joint and its parent (scale and inheritance included), as a ratio to the rest length. Segments with a rest length under 1e-4 of the height are skipped. |
| Clip of the ratio | 0.05 to 20 (`CLIP` in `scale_sync.py`). The old default of `refresh_lengths` is 0.5 to 2. |
| Why the clip was widened | The gesture reaches 0.1 to 8, but the old clip (0.5 to 2) cut every segment scaled beyond that range, so the solver's skeleton hung off the bones and the press offset grew. This caused the wrong placement after scaling. The test keeps the old limits as a negative control (`scale_sync.CLIP`). |
| After a change | `lengths_epoch` rises; the solver drops its caches that hold lengths (limb chains, chain reach, inner solvers, frame cache). |
| No scale in the rig | One cheap loop over the read bones, no other effect. |
| Map flag `live_lengths` | Off by default. When on, the map's own refresh runs at every press and `scale_sync` stays out of the way; that path still calls `refresh_lengths()` with the old 0.5 to 2 clip (section 12.5). |

### 12.4 Children keep their size, mirror partner (`hand_bend.ScaleDrag`)

- After the joint's control is scaled, each direct child control is measured: the size is the mean length of the matrix columns of its read bone, before and after. The child control is scaled by the inverse of the growth (measured inverse compensation). At most 2 rounds; a round is skipped when the growth is within 1 % of 1. Rigs differ in what a scaled parent does to its children (Mixamo-style and `biped_light`: the whole rest of the chain grows; Rigify bodies: the hand stays and the shin grows), which is why the rule is measured and not assumed.
- If after 2 rounds a child still differs from its size by more than 3 %, the HUD says the child keeps N % of its size.
- Locked axes of a child stay as they are.
- Mirror partner: the partner joint is scaled with the same factor and the same child rule only when the Mirror option (`puppet_mirror`, default off) is on (`ScaleDrag.__init__` in `v6_11_scalemerge\code\hand_bend.py`: "Mirror on: the partner joint is scaled with it"). With Mirror off the partner is left alone. The partner is found by the mirror pairing of the Mirror feature (`v611a_mirror.partner`).

### 12.5 Results and open items

Measured (`R-SC` test, `body_male`, upper arm and thigh scaled by 1.60; limb lengths read 0.257 to 0.411 m and 0.366 to 0.586 m; `v6_11_scale\logs\final_body_male.txt`):

| Case | Solver skeleton against the rig bones during the drag | Pin foot error |
|---|---|---|
| Before the fix (sync off) | 149.7 mm (hand drag), 141.0 mm (foot drag), 58.0 mm (spine drag) | 0.00 mm |
| After the fix (sync on) | 0.0 mm (hand), 0.1 mm (foot), 0.0 mm (spine); after the drag 0.0 mm | 0.00 to 0.02 mm |

Pointer test (`SC` (a) and (d), lines `pointer miss`, `v6_11_scale\logs\sc_*.txt`, 309 to 348 log lines per case over all rigs and runs, `SC result` 37 to 42 ok and 0 failed per rig): a hand drag after scaling the forearm by 2.5, the forearm by 0.5, the hand by 1.5 or the thigh by 1.5 misses the pointer by 0 or 1 px, with no red line and the model agreeing to 0.0 mm; a fingertip drag with the thigh scaled by 1.5 misses 0 or 1 px. The factors tested are therefore 0.5, 1.5, 1.6 and 2.5. The gesture reaches 0.1 to 8; nothing above 2.5 was run (section 18).

Open (not fixed):

| Item | State |
|---|---|
| Pinned feet plus a scaled thigh: a hips drag misses the pointer | 26 to 30 px on eight rigs (26 `mixamo_male`, 27 `mixamo_light`, 28 `body_male`, 28 `body_male_real`, 29 `biped_heavy`, 29 `biped_light`, 30 `body_female`, 30 `body_female_real`), the hips moved 66 to 68 mm. The same drag with pinned feet and no scaled thigh already misses 10 to 12 px (line `e_base`). Solver and rig agree (0.0 to 0.3 mm), so the cause is not the length model; not diagnosed. Sources: `v6_11_scale\logs\sc_<rig>.txt`, lines `e_hips_pinfeet` and `e_base`. |
| Limbs in IK mode | The rig ignores the scale of the control; the HUD says so. Nothing is done about it. |
| Deform-bone thinning on Rigify rigs | Rig behaviour (a scaled control thins the deform bone). Not a tool fault; documented, not fixed. |
| A scale press on a palm | Can land on a finger section instead of the palm. Open. |
| Non-uniform scale and shear | Not in the length model (only the matrix column norm is read). Unverified in tests. |
| The `live_lengths` map flag | Off by default and no map file in the folder sets it (only the environment variable `PUPPET_LIVE_LENGTHS` does). That path still calls `refresh_lengths()` with the old 0.5 to 2 clip; the port needs one rule only (0.05 to 20, section 12.3). |

---

## 13. Re-entry without rebuild (verified in `v6_11_cache/code/re_cache.py`)

### 13.1 Requirement

People go in and out of the tool often (another tool, Tab out and in). A re-entry must not rebuild the scan, the topology or the weight caches.

### 13.2 Prototype

| Item | Behaviour |
|---|---|
| What is kept | The scan (names, influence matrix `W`, channels, masses), the topology of the skin world (triangles, offsets, names), the head height. |
| Key | The rig object's name. One kept entry per rig. |
| Fingerprint | Four parts: `arm` (bone structure: names, parents, connect, deform, hide, bendy settings, rest head/tail/matrix, bone collections, the rig object's rotation and scale, not its place), `ctl` (per pose bone: rotation mode, locks, custom shape, constraints, drivers, the custom properties that drivers read, collection visibility), `mesh` (per target mesh: counts, group names, rest positions, all vertex weights, modifier stack, shape keys, parent, rotation and scale) and `opt` (the tool's own options the scan reads). |
| Not in the fingerprint | The pose (bone channels), the frame, pins, selection, the object's place. A reused scan is the one measured at the pose of the first entry (or the last rebuild). |
| Rebuild when | Any part differs. Measured: painting a weight (mesh part), renaming a bone (arm and ctl parts). After the rebuild the next entry is a hit again, and the rebuilt result equals a fresh start (same 107 controls, W difference 0). |
| Rigs kept | 4 (`MAX_RIGS`), least recently used goes first. |
| Dropped | On File > Open / New / Revert (a `load_pre` handler). |
| Pins | Survive leaving and re-entering. After a pose made outside the tool each pin is planted again where its joint is now; nothing is pulled back (test P3, P4: distance pin to joint 0.0000). |
| Off switch, debug | `RE_OFF=1` (old behaviour), `RE_VERIFY=1` (every hit also runs a fresh scan and reports the largest W difference). |

Measured (`chain_re_<rig>.txt` in `v6_11_cache\logs`, `RE time` and `RE info` lines; three re-entries per rig; "start" = start to ready):

| Rig | First entry, whole start (ms) | Re-entry start (ms), three runs | Fingerprint (ms; mesh part) | First Bend measuring, first entry / re-entry (ms) |
|---|---|---|---|---|
| `body_male` | 5254 | 85, 76, 76 | 34.0 (26.7) | 1221 / 0 |
| `body_female` | 3841 | 68, 68, 66 | 32.0 (25.9) | 1012 / 0 |
| `body_male_real` | 4070 | 91, 84, 82 | 30.1 (23.8) | 1169 / 0 |
| `body_female_real` | 5544 | 185, 99, 87 | 31.6 (25.3) | 1969 / 0 |
| `biped_heavy` | 803 | 44, 41, 41 | 14.4 (10.2) | 676 / 0 |
| `biped_light` | 53 | 33, 31, 29 | 3.6 (1.1) | 146 / 0 |
| `mixamo_male` | 379 | 51, 49, 45 | 20.5 (18.4) | 0 / 0 |
| `mixamo_light` | 41 | 22, 22, 21 | 2.5 (1.0) | 0 / 0 |
| `tube_arm` | 31 | 18, 18, 17 | 1.6 (1.5) | 2 / 0 |

Re-entry is 17 to 99 ms in 26 of 27 runs; the first re-entry on `body_female_real` took 185 ms (its fingerprint took 99.5 ms that time, 32 ms later). Every re-entry was a cache hit, and the verify switch found the same controls and a largest `W` difference of 0.0 on every rig (line `H1`).

| Quantity | Value | Source |
|---|---|---|
| A pose made outside the tool | Re-entry is still a hit (the pose moved a joint by 373 mm, `body_male_real`); the dots sit on the rig's joints (0.000 mm); a drag after the re-entry works (the pose changed by 1419.7 mm). | `chain_re_body_male_real.txt` P1 to P5 |
| Drag from cache against drag from a fresh scan | Whole pose differs by at most 0.0000 mm (face and body drag). | `chain_re_body_male_real.txt` H4 |
| Pins | Survive leaving and re-entering; after a pose made outside the tool each pin is planted again where its joint is now (distance pin to joint 0.0000). | `chain_re_body_male_real.txt` P3, P4 |

Not tested: two armatures in one scene; File > Open in a window.

### 13.3 For the C++ port

- Keep the same split: arm / controls / meshes / options, so only the part that changed is rebuilt.
- The weights hash dominates the fingerprint in Python (a loop over the vertices, 16 to 24 ms). The comment in the code says that in C++ the vertex-weight array can be hashed in well under a millisecond.
- The pose stays out of the key. The solver and the pins always read the current pose.
- Decide whether the key is the object name or the data (question 7 in section 17).

---

## 14. Animation requirements and behaviour (line B: `v6_11_pfix_keys/code/v611_keys.py`, `v611_release.py`, `puppet_v60.py`, `puppet_v60_layer.py`; shot tests in `v6_11_anim` and `v6_11_pfix_keys\logs\chain_k*_anim.sh_*.txt`)

Requirements are decided; "prototype" says what I could confirm in the code or in a log.

| # | Requirement | Prototype and measurement | Sources |
|---|---|---|---|
| A1 | Live holds stay within 0.05 mm | After a scrub forward, back and with jumps (102 frame changes): worst hold error 0.05 mm on `body_male` (foot, frame 4) and 0.02 mm on `mixamo_male`. With the mouse on the playhead (slow, fast, wiggle, play): no hold error over 1 mm at any redraw, worst 0.05 mm. | `v6_11_anim\anim_out\body_male_log_BU.txt`, `mixamo_male_log.txt` (U1, U4) |
| A2 | Keys alone, played without the tool and without a bake, must be judged | Held joint against its plant over the held frames, `body_male`: foot 203.04 mm (frames 1 to 8), hand 424.11 mm (frames 25 to 36); `mixamo_male`: foot 207.4 mm, hand 441.85 mm. After the bake, in plain Blender: at most 0.17 mm on `body_male` (0.14 mm in the earlier build) and 0.62 mm on `mixamo_male`. These are computed by me from the per-frame joint samples of a reload with the tool code not loaded, and the plants stored with them; the test itself did not print them. | `v6_11_anim\anim_out\vanilla_pre.json`, `vanillaM_MX_pre.json`, `vanilla_AB_baked.json`, `vanillaM_MX_baked.json` (each with its `.contacts.json`); `v6_11_pfix_keys\anim_out\vanilla_AFIN2.json` |
| A3 | Release must not jump; setting Release Blend, default 3 frames, 0 = cut | Done, line B (14.3). On `body_male` the largest per-frame travel of the foot at the release falls from 212.2 mm (cut) to 46.8 mm (3 frames); this test line exists only in line A, whose Release Blend is the polish-run one (before the fixes B1 and B2). | `v6_11_pfix_input\logs\fin_u_body_male.txt` (K3) |
| A4 | First key of a never-keyed channel also keys the old value | Done, line B (14.1). | `v611_keys.py`; `fin_u_body_male.txt` (K1) |
| A5 | Keying scope: only the contact and the chain it needs | Done, line B (14.2). Whole-pose keying wrote 529 to 530 new keys on 54 to 55 bones per action; the shot with scoped keys wrote 479 new keys on 49 bones at the hand release. | `v6_11_anim\logs\anim_runAB.txt`; `v6_11_pfix_keys\logs\chain_k3_bash_anim.sh_body_male_AB.txt` |
| A6 | Scrub speed | Table below. | `v6_11_pfix_keys\logs\chain_k3_bash_k.sh_body_male_REL.txt` (S8) |
| A7 | Bake | Table below. Bake-free contacts are Tier 1 design work (M9). | `anim_run*.txt`, `chain_k*_anim.sh_*.txt` |
| A8 | Where contacts live | Section 17 question 9 (decision text against code). Code today: the on/off keys of `contact`, `contact_rot`, `lock_stop`, `lock_rot` are constant keys on the mapped joint bone's custom property in the animator's action (not on pose channels); the NLA track "Puppet Contacts" holds the baked layer, whose keys are LINEAR on whole and half frames. | `puppet_v60.py`, `puppet_v60_layer.py` |

Scrub speed (frame change with the tool running, ms, median / max; `S8`):

| Frames | `body_male`, first visit | `body_male`, cached | `mixamo_male`, first visit | `mixamo_male`, cached |
|---|---|---|---|---|
| Held by a contact (24 frames) | 130.0 / 450.0 | 11.2 / 12.8 | 82.6 / 283.6 | 5.5 / 5.9 |
| Release window only (5 frames) | 400.0 / 492.9 | 11.0 / 12.9 | 184.8 / 234.7 | 4.5 / 4.7 |
| Free frames (19 frames) | 2.6 / 13.6 | 2.6 / 3.3 | 1.1 / 9.8 | 1.2 / 1.4 |

Sources: `v6_11_pfix_keys\logs\chain_k3_bash_k.sh_body_male_REL.txt` and `chain_k4_bash_k.sh_mixamo_male_REL.txt`. Three more runs of `body_male` (`k_run1.txt` to `k_run3.txt`): held first visit 122.9, 151.9 and 131.7 ms; release-only first visit 417.6, 518.4 and 401.4 ms; cached 10.9 to 14.2 ms. A release frame costs about 3 times a held frame on the first visit (400.0 against 130.0 ms) and the same when cached (11.0 against 11.2 ms). Over a whole scrub (102 frame changes): mean 88.6, median 13.9, max 468.1 ms on `body_male`; mean 44.6, median 11.7, max 210.1 ms on `mixamo_male` (`v6_11_anim\anim_out\body_male_log_BU.txt`, `mixamo_male_log.txt`, U1). Playback frame time of a walk cycle with Release Blend 0 against 3 is not measured (section 17).

Bake time (`bake finished in ... s`):

| Shot | Bake time (s) | Sources |
|---|---|---|
| `body_male`, shot AB | 88.2 (earlier build); 94.4, 117.6 and 101.3 (line B, three runs) | `v6_11_anim\logs\anim_runBU.txt`; `v6_11_pfix_keys\logs\chain_k_bash_anim.sh_body_male_AB.txt`, `chain_k2_...`, `chain_k3_...` |
| `body_male`, other runs of the earlier build | 61.4, 62.2, 79.1 | `v6_11_anim\logs\anim_run2.txt`, `anim_run3.txt`, `anim_runB.txt` |
| `mixamo_male`, shot A | 39.4 (earlier build); 36.9, 41.2 and 43.6 (line B) | `v6_11_anim\logs\anim_runMX.txt`; `v6_11_pfix_keys\logs\chain_k*_bash_anim.sh_mixamo_male_A.txt` |

The layer refuses to run when other NLA tracks exist or there is no active action (`blocked`, `foreign`: it would change the animator's animation by 204 to 398 mm; carried over from r2, not re-measured). Layer parameters: `TOL_L` 0.25 mm, step 0.5 frame, half frames on, `EASE` 0 frames (replaced by Release Blend, 14.3). Auto key keys with key type EXTREME for the animator's own poses; contact on/off keys are MOVING_HOLD; keys the tool generates are GENERATED.

### 14.1 Hold key on the first key (K1; `v611_keys.py`)

Rule (behaviour for the port): when Auto key writes the first key ever on a channel (face control, finger control, bendy curve property, tweak control, or through Smooth), the value the channel had before the gesture is also keyed on the hold frame, so a mouth pulled on frame 37 is neutral on frames 1 to 36 and is not blended from the start of the shot.
- Hold frame = the earlier of the scene's first frame and the earliest key of any curve in the armature's own action slot. Nothing extra is keyed when the new key is on or before the hold frame. (The brief said "the first key of that channel's action slot"; the code takes the earliest key over the rig's own slot, one value for all channels of a gesture. Section 17 question 14.)
- The extra key has key type GENERATED and CONSTANT interpolation (a hold). The animator's own key keeps Blender's interpolation preference.
- "First key ever" is per channel (data path and array index). A channel that has a key already gets only the normal key.
- Channels the gesture did not change get no key at all (neither the hold key nor the current one). Smooth and the Backspace reset hand over every path of a control; only the changed ones are keyed.
- The scan of the action: one KeyBatch per gesture end, reading the first key point of each curve of the rig's own slot (the points are sorted), not every key. Measured: 0.4 ms against 148.3 ms for the old scan on 400 curves of 800 keys; a key of another object sharing the action (frame -10) does not set the hold frame.
- One undo step: the hold keys are written before the undo push.
- Measured (test `U` K1, `fin_u_body_male.txt`): a face control keyed for the first time on frame 20: keys on frame 1 (value 0.0, CONSTANT, GENERATED) and frame 20 (0.0159, BEZIER, KEYFRAME) on the location channel; the control is at its pre-drag value on frames 1 and 19. A channel that already has keys gets no extra key and its frame 1 key is untouched. Test `K` S10 and S11 in `v6_11_pfix_keys\logs\chain_k3_bash_k.sh_body_male_S4_KEYS.txt`, each with a PROOF line that fails when the fix is switched off.
- Not tested: driven channels, rigs with NLA only (no active action), "Only Insert Needed", keying sets, a channel with keys on only some array indices (section 18).

### 14.2 What P keys (K2, scoped keying; `puppet_v60.py`)

Pressing P (contact on) or the off press keys: the contact on/off key on the mapped joint bone's custom property; the controls from the pinned joint up to the root of the solve, with that limb's pole controls; plus every control that the hold solve changed (the pose on screen before the switch against the held pose, value difference above 1e-6, `_with_changed`). An ON press solves nothing and adds none. The list does not come from the topology alone: what the solve wrote is keyed.

| Press (`body_male`, frame 16) | Bones keyed, scoped | Whole pose | Tool off: pinned joint against the pose seen | Tool off: worst other joint | With the path only (no diff step) |
|---|---|---|---|---|---|
| Foot pin, off press | 5 | 53 | 0.00 mm | 0.00 mm (hips) | 4 bones; rest of the body 0.10 mm off (toe end) |
| Hand pin, off press | 25 | 53 | 0.00 mm | 0.00 mm (hips) | 9 bones; rest of the body 11.20 mm off (head end) |

Source: `v6_11_pfix_keys\logs\chain_k3_bash_k.sh_body_male_S4_KEYS.txt` (`K` S4; 12 ok, 0 failed). `mixamo_male`: 11 ok, 0 failed in the last run (`chain_k4_bash_k.sh_mixamo_male_S4_KEYS.txt`; the earlier run `chain_k3_...` had 1 failure). The check passes when the tool-off difference is within the whole-pose result plus 1.0 mm; the PROOF line shows it fails with the path-only list. The narrow list has no deform or helper bone. Not tested: a quadruped, carry mode "hang" and "room" (they move controls that are not on the path), section 18.

### 14.3 Release Blend (K3; `v611_release.py`, `puppet_v60_layer.py`)

Rule: a contact that has an off key (frame b) holds the joint on frames a to e (e = b - 1). With Release Blend N (default 3, property range 0 to 24, 0 = a hard cut) the pose on the N free frames after e is the animator's pose mixed with the held pose, per control:
- `pose(t) = animator(t) + w * (held(t) - animator(t))`, with `w = 1 - (t - e) / min(N + 1, kc - e)` for e < t < kc, where kc is the first key frame after e of any channel of that control. From kc on, `w = 0`: the animator's own key wins from that key on. With no later key, `w = 1 - (t - e) / (N + 1)` (N = 3: 3/4, 2/4, 1/4 on e+1 to e+3, 0 from e+4).
- A key on the off frame itself (kc = e + 1) stays a cut: `w` is 0 there.
- `held(t)` is the solve of frame t as if the contact still held (its range stretched to t, the plant unchanged). Quaternions are mixed by normalised linear blend. The other contacts that hold at t get one more solve from the blended pose, because a blend of two exact poses is not exact (up to 0.4 mm measured on a foot, per the code comment).
- Frames inside a contact are untouched. Fractional frames use the same formula.
- Live solve and bake use the same function (`release_solve`, called from `solve_at`).
- Storage: the length is a property of the armature object (`puppet_release_blend`), mirrored from the Release Blend property on every change and at every bake, and adopted back when a file is opened. Each bake records the length it was made with (`rec["rel"]`). The length is part of the bake's up-to-date signature, together with the animator's keys up to e + 1 + N (a bake made with another length reads "out of date").
- Bake groups: contacts whose start is at most one frame after the last frame another contact writes (its end plus its release window) share one group, so one group's clearing and neutral keys do not delete another's release keys. Clearing uses the length that was baked (the larger of the old and the new length).
- Where the setting is: the sidebar contacts box (Release Blend). Puppet Options keeps Hold tolerance and Blend in / out (the legacy hold fade, default 4, range 0 to 12); the two are different settings (question 10).

Measured (all line B unless said otherwise; `chain_k3_bash_k.sh_body_male_REL.txt` and `fin_u_body_male.txt`):

| Check | Result |
|---|---|
| Foot release, Release Blend 0 against 3 (`body_male`, release on frame 9) | Largest per-frame travel 212.2 mm against 46.8 mm; hold inside the contact 0.054 mm; frames outside the window as with a cut (46.5 mm both). Line A, test `U` K3. |
| Two contacts, left foot 10 to 20 and right foot 23 to 35, N = 3 (B1a) | Bake against live view on frames 18 to 26: worst joint 0.01 mm of the left leg, right foot 0.03 mm. With the fix switched off the left foot is 50.5 mm off (worst joint 50.6 mm). |
| Animator keys inside a release window (B2) | Live: 71 controls keyed on a release frame keep the keyed value exactly (difference 0.00); frames before the key still blend. Bake: 42 controls play their own values in plain Blender (largest difference 2.68e-4, limit 1e-3). Fix off: 0.224. |
| Lowering N from 6 to 3 and re-baking (B1b) | The last key is 39.0, the same as a fresh bake of 3; fix off: 42.0. |
| Length stored in the file (B1c) | After a reload with the property back at its default 3 and the saved length 6, the saved length 6 is used; a bake of another length reads out of date; back to 3 reads up to date. |
| Hand and fingertip released on the same frame, N = 0 against 3 (`HF`, `body_male`, release on frame 21) | Per-frame travel of `hand_L` 162 mm against 39, 54, 71 and 88 mm over frames 21 to 24; fingertip 170 mm against 42, 57, 73 and 89 mm. (REVIEW_3 reported an unequal step of 256 mm on one frame; it is not reproduced in these lines and was not analysed, question 12.) Source: `chain_k3_bash_k.sh_body_male_HF.txt`. |

Cost: table "Scrub speed" above. A release frame costs about 3 times a held frame on first visit and the same cached; REVIEW_3 S8 asked for a playback measurement, which does not exist.

### 14.4 Bake and key-frame protection

- Bake (button "Bake holds to the rig"): writes one separate action `<rig> Puppet Contacts` on one NLA track `Puppet Contacts`, combined under the animator's action, in slices from a timer with a progress meter (Esc cancels); keys on whole and half frames where the held joint would be more than `TOL_L` 0.25 mm off. State line: Live (not baked), Baked up to date, Baked out of date. "Remove bake" takes it away.
- The animator's own key frame is left as the animator made it only if it already holds the plants within 0.1 mm (`PROTECT_MM`) and, with the old layer visible, within 0.2 mm (`PROTECT2_MM`); the live solve skips a frame within 0.1 mm too. Otherwise the frame is solved. These numbers were chosen so that the bake does not stall (REVIEW_3 P3); the port must not copy them (section 16).
- Measured effect of that tightening, shot AB of `body_male`: one key frame that the old 1 mm rule kept as the animator made it is now solved, with a pose change of 0.52 mm at the largest joint (frame 13). `chain_k3_bash_anim.sh_body_male_AB.txt`, line "TOL key frames". The shot in that log has four body contacts (foot_L 1 to 8, foot_R 1 to the end, foot_L 17 to the end, hand_R 25 to 36) and one fingertip contact, not two as in the brief (section 18).
- Hold tolerance (`hold_tol_mm`, 1.0 mm) and the legacy blend belong to the reduced-key hold method; the default mechanism is the layer.

---

## 15. To check (all 21 points resolved)

Each point of the r2 list with its answer. "Moved" says where the open part went: section 17 (open questions for the port) or section 18 (unverified).

| # | Point (r2) | Answer | Where |
|---|---|---|---|
| 1 | Mirror partner scaled? | Only when Mirror (`puppet_mirror`) is on; with Mirror off the partner is left alone. Confirmed in the code of line C. | 12.4; question 6 |
| 2 | Scale clip on the `live_lengths` path | The path uses the old 0.5 to 2 clip. The flag is off by default, and no map file in `v6_11_scalemerge` sets it (only the environment variable `PUPPET_LIVE_LENGTHS` can). The port needs one rule, 0.05 to 20. | 12.5 |
| 3 | Scale factors above 1.6 | Run: forearm 2.5 and 0.5, hand 1.5, thigh 1.5, and 1.60 in the R-SC test; pointer miss 0 or 1 px, model agrees 0.0 mm. Nothing above 2.5 was run (the gesture reaches 8). | 12.5; 18 |
| 4 | Hips drag, pinned feet, scaled thigh | 26 to 30 px on eight rigs, not 28 px for one. Without a scaled thigh the same drag already misses 10 to 12 px. Cause not diagnosed. | 12.5; question 4 |
| 5 | Elastic table against the old spec | The table in 6.1 is the one with the shape curve (`G4`, `v6_11_fix\logs\user_custom_rigify__body_male_20261219_004012.out.txt`; the same values 18.7 and 18.8 mm at 0.4 in later `I3` rows). The older rows (34.6 mm at 0.4, `final_I_body_male.txt`) come from before the curve. The curve stays provisional. | 6.1; question 22 |
| 6 | Bend drag numbers 7 / 42 / 1 ms | 7 ms median (middle part, `body_male`) and 1 ms (`tube_arm`) confirmed; 42 ms not (28 and 39 ms; 42 ms is a negative control). The start part is slower: median 20 and 26 ms, worst 93 and 111 ms. | 9.1 |
| 7 | Bend shortfalls 37 % / 65 % / 9.7 of 18.1 mm | Confirmed with their drag lengths (7.7 of 21.0, 22.1 of 34.1, 9.7 of 18.1 mm). The same drags log 0 mm in many repeat runs; cause not found. | 6.5; 18 |
| 8 | Re-entry 17 to 99 ms | 17 to 99 ms in 26 of 27 re-entries on nine rigs; once 185 ms (first re-entry on `body_female_real`). | 13.2 |
| 9 | Pose dependence of a reused scan | No number exists. A re-entry after a pose made outside the tool is a hit and drags equal a fresh scan to 0.0000 mm, but the scan itself is the one measured at the first-entry pose. | question 7; 18 |
| 10 | Cache key is the object name | Unchanged. Renamed rigs, same-named rigs, two armatures in one scene and File > Open in a window are not tested. | question 7; 18 |
| 11 | Animation numbers 203 / 424 / 0.17 / 0.63 mm, scrub 90 to 180 / 13 ms | 203.04 and 424.11 mm reproduced (computed from the sample files); 0.17 mm found, 0.63 mm not (0.62 mm found); scrub: cold held frame median 123 to 152 ms, cached 11 ms, whole scrub median 13.9 ms and mean 88.6 ms. "90 to 180" as such is not in the logs. | 14 |
| 12 | Release Blend against `hold_blend` | Two different settings in the prototype: Release Blend (default 3, 0..24, sidebar) and the legacy Blend in / out (default 4, 0..12, Puppet Options). | 14.3; question 10 |
| 13 | First key at the shot start (A4) and key scope (A5) | Both exist in line B (`v611_keys.py`; `puppet_v60.needed_controls` and `_with_changed`). | 14.1; 14.2 |
| 14 | "Constant hold keys in an NLA track" | Code: constant property keys in the animator's action; the NLA track holds the LINEAR baked layer. Which one the decision means is the maintainer's. | question 9 |
| 15 | Header content | Settled: Level and Elastic in the header and in the right-click menu; the Fine toggle stays. Built in line A. | 4.2 |
| 16 | Crisp highlight | Fill plus an outline built (line A). Tightness stays as a child of Crisp; whether it should stay is not decided. | 8; question 18 |
| 17 | Fixed values of removed settings | Confirmed in the code: soft limits 0.5 (applied at tool start), solver Puppet, carry mode rigid, step budget 25 ms (35 ms with constraint-driven controls), release cap 250 ms, vertex budget 60 000, right-click = context menu. | 4.4 |
| 18 | Gesture swap | Built (Ctrl + right = Scale, Alt + right = Bend); per-keymap table measured. | 4.1 |
| 19 | Backspace scale reset | Line A: rotation only. Line C: rotation and the scale of the joint and its direct children. Joined build not read. | 6.6; question 5 |
| 20 | REVIEW_2 S4 / S5 (stale bend caches, Backspace on driven curves) | Both fixes are in the code of every line (`bend2.py`: LOG keyed by session id; driven pairs skipped). No test with a driven bend curve exists; the Bend test runs without drivers. | 18 |
| 21 | Old spec claim "bend drag about 7 ms" | Same point as 6: confirmed for the middle part only. | 9.1 |

---

## 16. What the C++ port must not copy

From REVIEW_3 (P1 to P9) and from the Python code. "Prototype" says what the Python does and what state it is in after the fix runs.

| # | The prototype does | Why not | Do in C++ |
|---|---|---|---|
| P1 | Gesture detection by scanning named keymaps of the keyconfig at tool start and about once a second (`v611_gestures.scan`). | A scan is a guess about what the user's keymap does, and it needs a timer. The first version read the preset and missed the user's edits. | Put the gestures into the tool keymap as normal items, so users see and resolve conflicts in Preferences. Or test the user configuration (`wm->userconf`) for each item, with "any" modifiers handled. |
| P2 | `puppet.context_press`: a modal that takes a whole right press and waits for the release (now with pass-through, a timeout and a threshold). | It was a stuck-viewport risk, and it eats right-drags on the Blender keymaps. | Use the standard click handling and `WM_event_drag_threshold`, or a CLICK item that runs before the mode keymap. |
| P3 | `PROTECT_MM = 0.1` and `PROTECT2_MM = 0.2` mm, chosen so the bake does not stall. | They are tuning values; the protection decision depends on the layer written so far. | Decide protection from the raw pose only, or with hysteresis. |
| P4 | Release Blend as a recursive `solve_at` wrapper that temporarily swaps `c.cons`, and `EASE` as a module global set inside `build()`. | Hidden state; a bug source (the first version let two contacts wipe each other's release keys). | Pass the release window explicitly; store the length in the file, per contact or per rig. |
| P5 | All settings on the window manager (Release Blend, Hold tolerance, Blend in / out). | They are never saved with the file. They change what the bake writes. | Keep them in the file. (The prototype mirrors only Release Blend to an armature property.) |
| P6 | `needed_controls`, a guess from the skeleton of which controls the hold needs. | The topology does not know what the solve wrote (a hand press left the head 11.2 mm off with the path only). | Key the controls the solve actually wrote, measured as a before and after difference. |
| P7 | `KeyBatch`: a Python scan of the action and setting the property to write a key. | Slow and fragile. | Insert the hold key directly with `animrig` key insertion at a given value; look up the slot's channelbag; use the f-curve range. |
| P8 | Fine as a "virtual mouse" in Python, with the dead zone counted in raw pixels. | The dead zone ate the slowed travel until it was scaled by hand. | Use the same precision handling as transform (`T_PRECISION`) and apply it after the dead zone. |
| P9 | The Crisp outline in a Python-built shader, with the width tied to `ui_scale` and a hand guard for zero gradients. | The first version painted whole triangles at a weight of exactly 0.5 and ignored the fades. | Keep the per-pixel `fwidth` contour, guard zero gradients, take the line's alpha from the fill's own factor, and use `UI_SCALE_FAC` (it includes the pixel size). |
| X1 | A modal returning `RUNNING_MODAL` together with `PASS_THROUGH` for events it wants the view to see. | Measured: the wheel never reached the view. | Return plain `PASS_THROUGH`. |
| X2 | Scene Simplify set to 0 while the tool runs, so the point reader sees the base mesh; muted constraints; hidden other armatures. | Writes to the user's scene; a crash leaves them behind. | Read the base mesh point through the evaluated-mesh API; no scene writes (10.2 item 17). |
| X3 | `look.draw_icon`: the trailing `return True` and the blend reset sit inside a comment. | It works by luck. | Do not port as written. |
| X4 | Three hold methods, a bake and a sidebar dump of options. | Superseded paths. | Port `puppet_v60.py`, `puppet_v61_live.py`, `puppet_v62_edit.py` only (section 11). |
| X5 | Rig-specific maps and name regexes (`HEAD_NAME`, `FINGER`, Rigify bone names). | They break the "any rig" requirement (M1). | A rig-agnostic reader; Rigify hints at most as an optional add-on. |

---

## 17. Open questions for the port

Numbered; the numbers are quoted in other sections.

1. Rig-specific maps (M1): what replaces the authored Rigify maps and the name regexes, so that the tool works on any rig. Only the automap path is rig-agnostic today.
2. Bend near the limb ends saturates (the grabbed point ends 37 % or 65 % short, 6.5). Which per-limb strategy does the port use where no tweak control exists? The start part of the upper arm is also the slow one (median 20 to 26 ms).
3. On a hinge-mapped elbow (`biped_light`, `biped_heavy`, `mixamo_light`) a view-axis Ctrl rotate on the forearm goes into the upper arm and not into the forearm control: upper-arm control 11.1 deg and forearm control 0.3 deg on `biped_light` (11.5 and 0.6 deg on `mixamo_light`; `body_male` 6.1 and 3.3 deg), same drag, 6 px. Is that the wanted behaviour for a hinge? (`v6_11_pfix_input\logs\fin_u_*.txt`, `U` G1.)
4. A hips drag with pinned feet misses the pointer by 10 to 12 px with no scale and by 26 to 30 px with a scaled thigh, while the solver and the rig agree. What is the cause, and what miss is acceptable?
5. Scale: factors from 2.5 to 8, non-uniform scale and shear, a press on a palm, limbs in IK. And Backspace: reset rotation and scale of the joint and its direct children (line C), or also location? Which joints? The joined build must be checked.
6. Mirror: the partner pin has full pin weight, so an asymmetric pose may fight. Scale mirrors only when Mirror is on: confirm that is wanted.
7. Re-entry cache: key by object name or by the data? Renamed rigs, same-named rigs, two armatures in one scene and File > Open in a window are untested. A scan made on a posed first entry is reused; the difference to a scan at rest has no number.
8. Contacts still need a bake for playback without the tool (M9): foot 203 mm and hand 424 mm off on `body_male` without it. Tier 1 design work: how do contacts play without a bake or a tool handler?
9. Where do contacts live? The decision text says constant hold keys in an NLA track. The code keeps constant on/off keys on the bone's custom property in the animator's action and the baked layer (LINEAR keys) in the NLA track. Which does the decision mean: the property keys, the layer, or a future design?
10. Release Blend: where is it stored (per contact, per rig, in the file; the prototype uses an armature property), what is the default (3) and the maximum (24 in the prototype), and does the legacy "Blend in / out" go away? A user cannot tell which of the two acts on contacts (REVIEW_3 N7).
11. Release Blend costs about 3 times a held frame on the first visit (400.0 against 130.0 ms on `body_male`). The playback frame time over a walk cycle with N = 0 and N = 3 was never measured.
12. REVIEW_3 reported an unequal step (256 mm) when a hand and a fingertip release on the same frame. The `HF` lines show 162 mm and 170 mm cuts and 88 mm and 89 mm at the largest with N = 3; the 256 mm case was not analysed.
13. Key-frame protection in the bake: which rule replaces the 0.1 and 0.2 mm tolerances (P3)? The tight rule solves one more key frame in shot AB (0.52 mm); nothing measures how far the rest of the body moves on newly unprotected frames.
14. First-key hold frame: the code uses the earliest key of any curve in the rig's own slot. Should it be per channel? Driven channels, NLA-only rigs, "Only Insert Needed" and keying sets are untested.
15. P key scope: the prototype keys the path plus the changed controls; the port should key what the solve wrote. A quadruped and carry mode "hang" and "room" are untested.
16. Gesture storage (P1) and the legend: Ctrl + wheel is horizontal pan in the Blender and Bforartists keymaps and does nothing in drags here (REVIEW_3 N4); list it as lost in the legend. Emulate 3 Button Mouse cannot be seen by simulated events: who tests it by hand?
17. Right drag without a modifier does nothing on the Blender keymaps (accepted). Whether a pen's barrel button gives a right click is unknown (M6).
18. Highlight: is the Smooth brush ring and the drag line's grab dot allowed near the pointer (M7)? Does Tightness stay under Crisp? Flat 0.5 areas get no line (accepted).
19. A face press in Full Body on rigs with no face control (M15) falls to the nearest dot or section.
20. Blender's own Pose context menu is not reachable while the tool runs, because the tool's menu replaces it also over empty space. REVIEW_3 S2 suggested a "Pose menu" entry in the empty-space menu; it is not built.
21. Tool settings do not show on a duplicated window (general Bforartists GUI work; a native tool-settings region would fix it).
22. The Elastic curve is provisional (tuned on `body_male` with one 300 mm hand pull).
23. A plain wheel during a body drag re-solves with the same drag plane, so the dragged joint may jump on zoom even with the mouse still (REVIEW_3 N3); the face drag claims no jump. Not measured. Pick one behaviour.
24. Esc during a drag cancels and a right press cancels; both work in the prototype. Confirm that a right press must cancel (it is not a Blender habit).
25. Port targets in 9.2 (first entry 1.5 s, body drag 8 ms) are proposals; the prototype is at 3.8 to 5.5 s and 46 to 58 ms.

---

## 18. Unverified

Each item says what is missing.

### 18.1 Not tested or not checked

| # | Item | What is missing |
|---|---|---|
| 1 | Twist with Emulate 3 Button Mouse | The orbit is not visible to simulated events. The detector's prediction (lost) matches the hand-written table; a hand test with a real mouse is missing. |
| 2 | HiDPI (pixel size above 1), Metal, Vulkan | No such display or back end was available. The line width formula includes the pixel size; it was measured only at pixel size 1.0. |
| 3 | Two armatures in one scene; File > Open in a window with the cache; renamed rig; two rigs with the same name | No test. |
| 4 | Hold keys on driven channels, on rigs with NLA only, with "Only Insert Needed", and with keying sets | No test; REVIEW_3 did not look. |
| 5 | A quadruped and carry mode "hang" / "room" for the P key scope | No such rig in the test set. |
| 6 | Undo and redo of the Backspace straighten with Auto key off | The fix is in the code (`face_bridge.py`, REVIEW_3 S3); no test line exercises it. |
| 7 | REVIEW_2 S4 / S5 (stale bend caches; Backspace on driven bend curves) | Fixed in the code; no test with a driver. |
| 8 | Scale factors from 2.5 to 8, non-uniform scale, shear, a press on a palm | No test. |
| 9 | Difference between a scan at rest and a scan reused from a posed first entry | No number measured. |
| 10 | Why the 37 % (`body_male`) and 53 % (`body_female`) bend shortfalls appear in the main run and not in repeat runs | The cause was not found; only the counts of the log files were. |
| 11 | A pen's barrel button as right click | No pen test. |
| 12 | REVIEW_3 N3 (jump on zoom in a body drag) and N5 (header Fine button not lit by Shift in a body drag) | Not re-checked in the code or a test. |
| 13 | The joined build (`v6_11_final`) | Not read; the three code lines were never run together in the logs I read. |
| 14 | The rest of the capitalised constants of sections 5 to 8 | Re-read in code: those named in 3.2, 5.2, 5.3, 6.1 to 6.4, 6.7, 7.3, 8 for `SEC_THR`, the nudges, `DEDUPE_COS`, `PICK_*`, `DEFAULT_MASS`, `DOT_PX`, `HOVER_PX`, `PICK_PX`, the `RK_*` and `PRI_*` values, `PIN_HARD`, `QUIET_S`, the `GUARD_*` values, the Elastic curve, `HYPER`, `CURL`, `THUMB_CONE`, the Smooth constants, `ROT_DEAD_PX`, `MAX_ANGLE`, `SKIN_ALPHA`, `LIFT_M`, the fades, `TOL_L`, `H_MIN`, `H_MAX`, `DEAD_REL`, `FOOT_BAND`, the twist and hinge degrees, the face-drag steps, damping and tolerance, the Bend step, iteration count, hysteresis and bound, and the defaults of the properties in 4.2, 4.4 and 4.5. Carried over from r2 without a new read: the other numbers in 5.3, 5.4 (the 20 % elbow zone, the 0.2 chain weight), 6.2 (80 deg, factor 4), 6.5 (step cap 0.5, 5 deg tangent jump), 6.6, 7.3 (limit table, 10 % and 3 deg rules, 3 % band), the pixel and colour numbers of 8 (bubble, gizmo, dots, drag line, ring) and the UI-scale clamp 0.8. |
| 15 | The "two-contact shot" of the brief | The shot in the log (AB) holds four body contacts and a fingertip contact; the brief's shot may be another one. |
| 16 | Release jump at the release frame for the hand without the blend | The brief's 450 mm is the drag distance in shot A, not a measured jump. Measured instead: 162 mm and 170 mm per-frame travel (`HF`). |
| 17 | The bake layer's refusal numbers "204 to 398 mm" and the "playback without the tool" for any rig other than the two measured | Carried over from r2; not re-measured. |

### 18.2 Numbers of r2 and of the brief that were changed or removed

| Number | What happened | Reason |
|---|---|---|
| Scan "3.5 to 8.0 s in older logs" | Replaced by 3.05 / 3.50 / 13.9 s (best / median / worst of 1721 scans) | The old range is not in the logs of these folders. |
| Scan "3.7 to 4.0 s" | Replaced by the table in 3.2 (3.84 to 5.54 s whole start on four bodies) | One rig only had been quoted. |
| "770 to 810 evaluations, 107 to 120 controls" | 768 to 814 and 107 to 121 | Re-read in the `FG scan` lines. |
| Re-entry "17 to 99 ms" | Kept for 26 of 27 runs; 185 ms added | One run was slower. |
| Bend drag "worst 42 ms" on `body_male` | Removed; 28 and 39 ms instead | 42 ms appears only in a negative control. |
| Bend "knobs at their bound" for `body_female` | Changed to "bound flag False, knob -0.5" | The log row says so. |
| Brief's release "jump 216 mm (foot) / 450 mm (hand)" | Removed | These are drag distances of the shot; measured jumps are 212.2 mm (cut) and 46.8 mm (blend). |
| Brief's "0.63 mm" after the bake on `mixamo_male` | 0.62 mm | The sample files give 0.62. |
| Brief's "scrub cold frame 90 to 180 ms" | Replaced by medians 123 to 152 ms (held) and 400 to 518 ms (release only) | "90 to 180" is not in the logs. |
| Bake "39 to 78 s" | 36.9 to 117.6 s | Re-read in the logs. |
| Brief's "25 deg into the upper arm, 0.3 deg forearm" on `biped_light` | 11.1 deg and 0.3 deg | The log of the 6 px drag says 11.1 deg. The 25 deg is not in the logs I read. |
| "26 to 29 px" pointer miss | 26 to 30 px | `body_female` and `body_female_real` give 30. |
| "Body drag 54 to 58 ms" | 46 to 58 ms | A second run of `body_male` gave 46.4 ms. |
