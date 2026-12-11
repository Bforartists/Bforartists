# FIX REPORT v6.4 (window): right-click is a context menu, pie stays as a setting, C++ solver switch in the launcher

> **Note added when publishing.** The text below is the builder's report, written before the independent review ([`review/REVIEW.md`](review/REVIEW.md)). What the review changed or corrected: (1) the menu title row is drawn once (the label the builder added under the popup title was removed, so the builder's check C1 "one plain label" now fails by design: 55 of 56 pass on the patched code, raw logs; the "56 checks each, 0 failed" below is the delivered code); (2) `puppet.pie_action` no longer says "pie" in its label and tooltip (the "Doubts" at the end); (3) the status line follows the setting at the next mouse move; (4) the viewport title says v6.4; (5) the review settled the keymap question by reading the event code and replaying 54 right-button cases over the real key configuration (54 of 54), which the builder could not do headless. The code in `code/` is the patched state. In this published copy the launcher's `-NativeDir`, `-NativeShim` and `-NativeBoot` are required parameters (no defaults), see [`EDITS.md`](EDITS.md). **Hands-on: none recorded at staging time; nothing was seen in a real window.**

## Overview

The animator found that the right-click pie of v6.3 triggered too easily (the tool took the right-button press, so a right-drag over a joint or the skin opened a pie instead of orbiting) and asked for a plain context menu like the one the Motion View path points got, with the pie kept for later as a user choice. v6.4 adds exactly that: a right-button **click** (press and release without drag) on a joint dot or on the skin opens an ordinary drop-down menu at the mouse (title = joint name, then the same entries, order, words, icons, greying reasons and operator as the v6.3 pie, one undo step each). A right press-and-drag is no longer taken by the tool at all. A sidebar setting **Right-click: Context Menu (default) / Pie Menu** (env `PUPPET_RMB=menu|pie` for tests) switches back to the untouched v6.3 pie. The launcher got the optional C++ solver switch (`-Native 0|1|shadow`) copied from the v6.2 native launcher. The solver is unchanged: only `code\puppet_window.py` differs from v6.3 (15 tagged hunks, `V64 (item 1)`), no other code file changed.

## For the animator

* Right-click on a joint dot or on the skin: a menu opens under the mouse. Top line is the joint's name. Then pins and locks (Pin location, Pin rotation, Lock stop, Lock rotation, Lock joint), a line, contacts (Key contact here (location), Key contact here (rotation), End contact here), a line, removing (Remove contact, Remove all contacts on this joint, Remove all contacts (n)), a line, Clear this joint, Clear all. Entries that cannot act are greyed and say why in brackets, exactly like the pie did. The status line says what happened; one Ctrl+Z undoes one entry.
* The menu acts on the joint under the mouse when you clicked (also when you clicked the skin: the joint of that skin section), even if the mouse has moved over another joint when you pick the entry.
* Right-drag does nothing of its own any more: it orbits as in the rest of Bforartists. Right-click on empty space is not taken by the tool: Bforartists' normal right-click answers (in Pose Mode that is its Pose context menu).
* If you prefer the pie: sidebar > Puppet > Right-click > Pie Menu. With it, everything is as in v6.3 (the pie opens on the press, so right-drag over a joint or skin does not orbit). The setting is per session (starts as Context Menu).
* P / O / L / J / U / X / C and double-click work as before.
* Launch with the C++ solver: `launch_user_window.ps1 -Rig plain -Native 1` (see TRY_ME.md).

Where a native version would put the setting: Preferences > Keymap (the tool's right-click entry) or the tool's own settings. Only the panel setting is built here.

## Technical details

Everything is in `code\puppet_window.py` unless noted (line numbers of v6.4; each hunk has a `V64 (item N)` why-comment; the pie code is not deleted or edited except one poll):

| What | Where |
|---|---|
| `HINT_MENU`, `RMB_DEFAULT` (from env `PUPPET_RMB`, default MENU), `rmb_mode()`, `hint_text()` | 54-64 |
| status line and overlay hint follow the setting | 756, 1433 |
| property `PuppetW5Props.right_click` (enum MENU / PIE) | 1132-1133 |
| sidebar row (plain label "Right-click" + expanded enum, no icon) | 1174 |
| tool keymap: new `puppet.context_open` on RMB **CLICK**; `puppet.pie_open` stays on RMB PRESS | 1539-1540 |
| `PUPPET_OT_pie_open.poll` now also needs setting == PIE (invoke untouched) | 1634 |
| `draw_context_menu(layout, C, jn)` | 1652-1676 |
| `PUPPET_OT_context_open` (poll: setting == MENU; same pick as the pie: dot first, then skin; empty space returns PASS_THROUGH; stores `C.pie_joint`; `wm.popup_menu(title=joint name)`) | 1679-1696 |
| class registration tuple | 1699 |

Design points:
* Event path. In MENU mode no right-button PRESS item matches (the pie item's poll is false), so the press passes through and a drag becomes Bforartists' own `CLICK_DRAG` (`view3d.rotate`, Bforartists.py line 10); the tool keymap has no RMB CLICK_DRAG item. Only the CLICK reaches `puppet.context_open`. In PIE mode the CLICK item's poll is false, so nothing is added to the v6.3 event flow.
* The menu is a popup (`wm.popup_menu`) with the joint name as title, not a `bpy.types.Menu` class, because a registered Menu cannot carry a per-click title (its `bl_label` is fixed at registration; the title is shown by Blender as the popup header). Entries are the same operator as the pie, `puppet.pie_action` (`bl_options` has UNDO), with `.what` and `.joint` set, so the stored joint is used, not the hover.
* Entries: operators carry the pie's built-in icons (`PIE_ICON`); the title is a plain label/popup title without icon; there are no sub-menu folders.
* Empty space: `PASS_THROUGH` from the CLICK item. Bforartists.py line 6405 (keymap "Pose") has `wm.call_menu VIEW3D_MT_pose_context_menu` on RMB CLICK, so in Pose Mode that menu opens. Whether the tool's keymap is asked before the Pose map for the same event can only be seen in a window.
* Launcher (`launch_user_window.ps1`): parameters `-Native 0|1|shadow`, `-NativeDir`, `-NativeShim`, `-NativeBoot` with the v6.2 defaults; for Native != 0 `--python <native_boot.py>` goes before the window script, env `PUPPET_NATIVE*`/`PUPPET_SHIM`/`PUPPET_NATIVE_CODE`/`_LOG`/`_BUDGET=none` are set and restored (`PUPPET_RMB` also restored); `-Native 0` removes those variables, the command line is identical to v6.3 (checked with `-DryRun`). The `-Graceful` switch of v6.3 is kept. Launch JSON `label` strings are unchanged; the `notes` text now says "context menu".

### Measurements (all headless, `bforartists.exe -b --factory-startup -t 1`, on copies; raw output in `tests\out\p64_*`, `tests\out\rv64_*`, copy with logs in `tests\p64\raw`; script list `tests\p64\run_p64.sh`)

1. `t_ctx.py` on biped steps and tentacle wall: **56 checks each, 0 failed.**
   * Event path (the tool keymap with RMB PRESS / CLICK / CLICK_DRAG as Blender sends them, the operators' own `invoke`): press on dot taken by nobody; click on dot and on skin opens the popup with the joint name as title and stores the joint; click on empty space returns PASS_THROUGH with no popup; 12 right press-and-drags (dot / skin / empty x 4 vectors) invoke no operator, open nothing and leave pins, contacts, joint and every animator key unchanged; a 2 px wobble is still a click; the keymap's only RMB items are CLICK -> context_open and PRESS -> pie_open; letters P O L J U X C and double-click still bound.
   * Setting = Pie at run time: press on dot and on skin opens the pie through `PUPPET_MT_pie` (no popup), no click follows, empty space passes the press through; hints change with the setting.
   * Menu draw: one title label (no icon), exact order with 3 separators, all entries have icons, all use `puppet.pie_action` with the stored joint. Menu and v6.3 pie show identical entries (text, icon, pressed, greyed, operator values) at 6 frames x 3 joints (contact joint, free joint, end point) x Auto key on/off (36 combinations, 0 differences). Greying reasons checked at: before the contact, first frame, inside, after, joint without contact, end point.
   * Every entry through the REAL `bpy.ops.puppet.pie_action` with Auto key off and on (16 cases each: all 13 entries, plus Pin location / Pin rotation / Lock joint on a free joint): returns FINISHED; changed pins/contacts/keys where it should; **one `ed.undo` restores contacts, stored pins and every f-curve key** in all 32 cases per scene; no entry pushes an undo step of its own (headless Blender does not push the operator's UNDO step, so the test pushes the one step by hand and counts the tool's own pushes: 0); status line text present.
   * Animator keys: no existing key on a `pose.bones` channel was changed or removed by any entry. Entries that act on a contact write the tool's own contact keys and, as in v6.3 (`key_seen_pose`), new EXTREME keys of the seen pose at the frame (e.g. 250 channel rows on the biped when ending a contact with P, Auto key off). That is v6.3 behaviour and is shared with the pie (same function).
   * Round trip puppet -> normal -> puppet after END_CONTACT, KEY_CONTACT_LOC, REMOVE_CONTACT, PIN_LOC: worst joint difference **0.0 mm** on both scenes (7 frames each).
2. Setting = Pie reproduces v6.3: `t2_pie.py` (47 checks) plain / rigify / tentacle with `PUPPET_RMB=pie` against the same script on the v6.3 code: identical results and identical info strings (the same 3 old v6.1 expectations fail in both: "pie has the 7 entries without a contact", "End contact here (Auto key OFF)...", "after the end frame no contact entries"; they are out of date since v6.3, not related). `pie63.py` (all contact entries, reasons 1-3) on steps: JSON identical between v6.4 (pie) and the v6.3 code.
3. `run_hl.sh plain` / `rigify` vs `tests\out\rv63p_final_*` (headless_*.json): plain **0 differences** in 183 boolean/string leaves (3 leaves exist only on one side: `dist/jump/tick_ms_series[5]` of one flick, a wall-clock tick count). Rigify: 3 differences, all "pending" flags: `3b_cancel_while_pending/rows/hand_R free, 2 ticks/pending_at_cancel` True->False, `3b_.../all_were_pending` True->False, `10_detail/head flick/pending_at_end` True->False, plus 3 series entries of `hand_R 1200 mm free` present on one side only. A second v6.4 rigify run differs from the first in the same kind of leaves (9 of them: `foot_R flick/pending_at_end`, series lengths, `all_were_pending` back to True), so these are wall-clock noise. Numeric leaves differ in 254 (plain) / 298 (rigify) places (timing-budget dependent; the run-to-run noise is of the same size); the round-trip numbers `10_worst_return_error_mm` are equal (plain 0.0067 mm, rigify 0.2014 mm) and `8_worst_rig_moved_by_the_switch_itself_mm` is 0.0 in both. `rigify 10_immediate_joint_mm/head flick` 34.67 mm (v6.3) vs 0.00097 mm (v6.4) is the same pending-at-release effect.
4. Launcher: `-DryRun` for `-Rig plain` (native 0: command identical to v6.3, with the native line printed), `-Rig plain -Native 1`, `-Rig rigify -Native 1`, `-Launch biped_steps.json -Native shadow`: command lines contain `--python ...native_boot.py` before `launch_user.py` only for 1 / shadow. No window was started.
5. `tests_headless.py` plain with `PUPPET_NATIVE=1` through `native_boot.py` (`tests\p64\run_native.sh`; shim line "mode 1 (native rvs_patched 1.0-step1, budget none)"): exit 0, native answered 13194 of 13206 solves, 12 fallbacks to Python ("unsupported: tol=None (the v3 stop rules)"). Against v6.4 Python on the same file: 234 boolean/string/missing leaves compared, 70 differ, **64 of them are wall-clock series/"pending" leaves** (native is faster, so ticks and pending states differ) and 6 are `16_release_stopped_early/...stopped_early` True->False (the release finishes inside the cap with the faster solver). No other boolean or string differs (`tests\p64\native_vs_python.txt`).
6. Panel/keymap probe (`t_panel_km.py`): the sidebar draws with a "Right-click" label followed by the `right_click` enum row; the classes and operators are registered; the registered tool keymap in the key config ("3D View Tool: Pose, Puppet Pose") really holds `puppet.context_open RIGHTMOUSE CLICK` and `puppet.pie_open RIGHTMOUSE PRESS`; the real operator poll is False without a 3D view (no exception).

### What could not be simulated headless
The popup itself, Blender's click-versus-drag decision (emulated with a 3 px threshold in `ev64.rmb`; the real threshold is the user's drag-threshold preference), which keymap handler (tool map, Pose map, 3D View map) sees the event first, and what Bforartists does with the passed-through events.

### Not tested / cannot be judged without a window
* That the popup opens at the mouse, shows the joint name as its header and looks right (spacing, icons, greyed text, the depress look of pressed entries in a menu).
* That a real right-drag orbits and a real click opens the menu (needs the tool keymap to be consulted before the Pose and 3D View maps for these events, as for the v6.3 PRESS item; only the PRESS case was ever tried in a window, and v6.3 itself had not been tried in a window).
* That a click on empty space really shows the Pose context menu (keymap line cited, not seen).
* Pie Menu mode in a real window (tested only through the same functions the window calls).
* The hint line and the status line text in the viewport after changing the setting (the status line is written once per hover start: after changing the setting it updates when the mouse next re-enters the tool).
* Drag-threshold preference values other than the default; touch / tablet right-click.
* Native solver in a real window (headless only, with the shim).

### Doubts
* Popup title: `wm.popup_menu(title=...)` is chosen over a `Menu` class so the title is the joint name; if Bforartists draws popup titles differently the first line may look different (only a label is the alternative).
* `puppet.pie_action` still says "pie" in its label and tooltip text ("Act on the joint the pie menu was opened on"); entries show their own text, so only the operator tooltip is affected.
* The scratch folder `tests\out\p64_dbg` (a debug run of the undo behaviour) could not be removed (the delete was refused); it holds no results. `tests\p61\__pycache__`, `tests\p64\__pycache__` and `tests\p64\logs` (empty) are also left.
