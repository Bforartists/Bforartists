# Review of window v6.4: right-click context menu

The review was done headless only (`bforartists.exe -b --factory-startup -t 1`), on copies of every rig and scene. No window was opened. v6.4 turns the right-click pie into a plain context menu, as the animator asked, because a right-drag over a joint opened the pie instead of orbiting. The pie stays behind a sidebar setting. **Verdict: ready to try in a window, once the small review patch is in.** The right-click design (the tool takes only the CLICK, never the PRESS) is correct for Bforartists' real keymap. I checked it against the C event code and the real key configuration. It cannot be proven without a window, but nothing I found blocks it. The patch fixes four small faults: the joint name showed twice at the top of the menu, the tooltip and undo name still said "pie", the status bar kept the old hint after you switched the setting, and the viewport title still said v6.2. The solver is untouched. All other results equal v6.3.

## 🎬 For the animator

**What changed in v6.4**
- **Right-click on a joint dot or on the skin opens a normal menu.** It opens when you **let go** of the button, not on the press.
- **The menu, top to bottom:**
  - Title: the joint's name, with no icon.
  - Pin location, Pin rotation, Lock stop, Lock rotation, Lock joint.
  - A line, then: Key contact here (location), Key contact here (rotation), End contact here.
  - A line, then: Remove contact, Remove all contacts on this joint, Remove all contacts (n).
  - A line, then: Clear this joint, Clear all.
- **An entry that is on** (a pin or lock that is set) is drawn as a filled, highlighted row.
- **An entry that cannot act** is greyed and says why in brackets, for example "(no contact on frame 12)".
- **Each entry is one Ctrl+Z.**
- **Right-drag orbits again,** also when it starts on a joint or on the skin.
- **Right-click on empty space** opens Bforartists' own Pose context menu.
- **Sidebar > Puppet > Right-click:** *Context Menu* (default) or *Pie Menu*. *Pie Menu* is exactly v6.3. You can switch at any time, with no restart.

**What the review patch changes**
- The joint name appears once at the top of the menu, not twice.
- The undo step is called "Puppet joint menu entry" (Edit > Undo History). It used to say "pie".
- After you switch the Right-click setting, the status bar hint updates at your next mouse move.
- The viewport title says v6.4, not v6.2.

**What to try first**
1. Right-click a hip, a knee and a hand dot, then the skin of a thigh. Check the title shows the joint you clicked.
2. Right-drag starting on a joint. It should orbit and open nothing.
3. Right-click empty space. The Pose context menu should open.
4. Switch to Pie Menu, right-click a joint, switch back.

**Warnings**
- **Nobody has seen this in a window yet.** The event order was checked by reading Blender's C code and replaying it over the real keymap. Tell us at once if a right-click on a joint shows **no** menu, the **Pose** menu, or **two** menus.
- **The click must be still.** If the mouse moves more than 3 pixels between press and release, Blender counts it as a drag and orbits a little instead. 3 px is Bforartists' default, and the test window uses fresh settings.
- **A "pressed" entry looks like a highlighted row.** In a menu, Blender draws a pressed entry with the same fill as a selected row. Tell us if that reads as "on" or only as "hovered".

## 🔧 Technical findings

Line numbers refer to the delivered `code\puppet_window.py` (v6.4) unless marked "patched".

### Finding 1: the right-button event path works with Bforartists' real keymap (no change)

**What the builder could not see.** In `-b` mode Blender never loads the Python keymaps (`wm.cc:451-458`, `WM_keyconfig_reload` skips `G.background`). The builder's own probe (`tests\out\p64_panel\panel_km.json`) therefore read an **empty** "Pose" and "3D View" map and had to quote `Bforartists.py`. My probe `scripts\t_rv64.py` calls `bpy.utils.keyconfig_init()` first, as a window does at start.
- Factory preference `active_keyconfig` = **"Bforartists"**. The launcher uses `--factory-startup` with its own settings folder, so this is the keymap the window gets.
- Dump of every RIGHTMOUSE item: `out\km_dump_init.json` (the start sequence) and `out\km_dump_Bforartists.json` (the preset alone). For plain right-button items the two are identical.

**Handler order** (C code):
1. Window modal handlers (none while no drag or bake runs).
2. Region handlers, in the order they are added: gizmos, then the **tool keymap** (`area.cc:2250-2258`, `ed_default_handlers` runs before `view3d_main_region_init`, `area.cc:2437-2444`), then Paint maps … **Pose** (`space_view3d.cc:375`) … Object Non-modal, Frames, 3D View Generic, **3D View** (`space_view3d.cc:463`).
3. Window maps "Window" and "Screen".

**Click and drag rules** (`wm_event_system.cc:3810-3958`):
- A PRESS that any handler takes cancels both the CLICK and the CLICK_DRAG.
- An unhandled PRESS arms both.
- Past the drag threshold, Blender sends one CLICK_DRAG and then no CLICK. The threshold is `drag_threshold_mouse` × UI scale, tested **per axis** (`wm_event_query.cc:405-431`).
- Otherwise the release becomes a CLICK at the **press** position.

**Plain right-button items in the real keymap that can act in Pose Mode** (`out\fin_rv64_steps\rv64.json`, `rmb_items_in_chain`):

| keymap | item | value |
|---|---|---|
| 3D View Tool: Pose, Puppet Pose | `puppet.pie_open` (poll: setting = Pie) | PRESS |
| 3D View Tool: Pose, Puppet Pose | `puppet.context_open` (poll: setting = Menu) | CLICK |
| Pose | `wm.call_menu VIEW3D_MT_pose_context_menu` | CLICK |
| 3D View | `view3d.rotate` | CLICK_DRAG |
| Window, Screen, 3D View Generic, Frames, Object Non-modal | none | - |

The other right-button PRESS items (Paint Curve, Image Paint, Curves, …) belong to keymaps whose C poll is false in Pose Mode.

**Answers**
- **(a) PRESS on a joint, setting = Menu.** No handler takes it, so CLICK and drag stay armed. On release the CLICK reaches the tool keymap **before** the Pose map. `context_open` returns FINISHED, so the Pose menu never sees it. **One menu, ours.** Both menus cannot open: a FINISHED handler stops the list.
- **(b) Right-drag.** `view3d.rotate` on CLICK_DRAG in "3D View" (`Bforartists.py:10`, confirmed in the loaded keymap). This is orbit, from a joint, the skin or empty space.
- **(c) Empty space.** `context_open` returns PASS_THROUGH. The Pose map's `wm.call_menu` on CLICK opens **VIEW3D_MT_pose_context_menu**.

**Replay over the real data.** `t_rv64.py` K1 walks the real merged keymaps in the C order:
- real polls and `invoke` for the puppet operators;
- 54 cases: Menu → Pie → Menu switched live × dot / skin / empty × moves (0,0), (2,-2), (3,3), (4,0), (0,-40), (40,25).

**Result: 54 of 54 as expected, on both scenes.**
- Menu: a still click on a joint or the skin opens our menu with the clicked joint. On empty space, the Pose menu opens. Any drag orbits.
- Pie: the PRESS on a joint opens the pie (no click follows, no orbit). Empty space is as in Menu.

**Small points**
- The builder's `ev64.rmb` measures the move as a straight-line distance over 3 px. Blender tests each axis, so a (3,3) wobble is still a click. My replay uses Blender's rule.
- The merged tool keymap holds the items in **reverse** order (`wm_keymap.cc:623-629`, `BLI_addhead`). This does not matter here: the PRESS and CLICK items never match the same event.

**Alternatives considered.**
- A PRESS item that opens only over a joint would bring back the press-drag problem the animator reported.
- A small modal that waits for the release would copy what Blender already does with CLICK.
- **The CLICK design is the Bforartists convention:** nearly every context menu in `Bforartists.py` is on CLICK (the exceptions are the Animation Channels and Curves edit menus, on PRESS), the Pose one included.

**Motion View** (`motion_view/__init__.py:218`, version 4 of the add-on) puts `motion_view.path_menu` on RMB **PRESS** in the add-on "3D View" map, with a poll that is true only over a path point. Its notes say every round was tried by hand in a window, but no report names the right-click menu itself. That design means a right-drag starting on a path point does not orbit. v6.4's CLICK design avoids this.

### Finding 2: the joint name showed twice (fixed)

`wm.popup_menu(title=...)` (`:1695`) already draws the title row and a separator (`interface_region_menu_popup.cc:493-509, 522-524`). `draw_context_menu` added the same name again as a label (`:1657`).
- Patch: the label is removed (patched `:1664`) and the docstring is updated.
- The builder's check `C1 title: ONE plain label` now fails by design (it tests the old layout). My M1/M2 checks the popup title instead: joint name, icon NONE, no second label.

### Finding 3: the tooltip and undo name said "pie" (fixed)

`PUPPET_OT_pie_action` (`:1614`):
- `bl_description` is now "Act on the joint the right-click menu was opened on".
- `bl_label` is now "Puppet joint menu entry". The label is also the undo step name.
- The idname is unchanged, because the pie and the menu share this operator.

### Finding 4: the status bar kept the old hint (fixed)

The hover writes the status line only once (`C.status_set`, `:755-756`). After a switch of the setting, the old hint stayed until a drag ended.
- Patch: an `update=` callback `_rmb_changed` clears the flag (patched `:67-69`, property patched `:1140`).
- The viewport hint was already right: it redraws from `hint_text()` (`:1433`).
- Test H1 passes. On the delivered code it fails, as expected.

### Finding 5: the menu itself (no change)

| check | result | how |
|---|---|---|
| entries, order, 3 separators | 13 entries, all `puppet.pie_action` with the clicked joint | M3; builder C-series re-run, 54/55 (only the finding 2 check fails) |
| same entries, texts, greying and pressed state as the v6.3 pie | 36 combinations, 0 differences | builder C-series re-run on the patch |
| greyed entry keeps its reason visible | yes: the reason is part of the row text. Disabled menu rows draw text at half alpha (`interface_widgets.cc:3555-3564`). The tooltip itself gives no reason | code |
| pressed entry | drawn with the menu's "selected" fill (`UI_SELECT_DRAW`, `interface_widgets.cc:3574-3579`) | code; see warning |
| icons | title without icon; no sub-menu folders (M4); entries keep the pie's icons | M1, M4 |
| one undo step per entry, no extra pushes | yes, 32 cases per scene | builder D1/D1b re-run on the patch |
| animator keys never changed | yes | builder A4/D4 re-run |
| acting joint = joint under the press, also on the skin, also after the mouse moves | yes | K1 (CLICK at the press position), S2 |
| stale joint | the popup draw runs once, synchronously (`_bpy_types.py:329-350`), and every row stores `.joint`. A joint name no longer in the rig returns FINISHED without an exception (S1) | S1, S2 |

### Finding 6: the viewport title said v6.2 (fixed)

`TITLE` (`:42`) is shown in the status bar and the overlay title. It now says "v6.4, right-click menu".
- The two scene launch files still have the label "(v6.2)" (`scenes\*.json`). These are data files and were not changed.

### Finding 7: the setting, Pie = v6.3, live switch, unregister

- **Pie = v6.3.** `t2_pie.py` (plain, Rigify, tentacle) and `pie63.py` run on the patch with `PUPPET_RMB=pie`. Their JSON is **byte-identical** to the builder's v6.3-code baselines (`tests\out\p64_base63_*`). Script: `scripts\p64_all.sh`; outputs `out\fin_pie_*`, `out\fin_pie63`.
- **Live switch.** K1 switches Menu → Pie → Menu in one session without re-registering. All 54 cases pass, because both polls read the property on every event.
- **Unregister** (U1-U3):
  - 0 puppet items remain in the default and add-on key configurations, where `register_tool` writes.
  - 0 app handlers, timers, draw handles, classes or the WM property remain.
  - Blender's **merged** user copy of the tool keymap stays in `wm.keyconfigs.user`: 14 items. This is upstream behaviour: `WM_keyconfig_update_ex` rebuilds user keymaps only from defaultconf keymaps (`wm_keymap.cc:2012-2034`), and `unregister_tool` deleted that one. The tool is gone, so nothing reads the copy.
  - Registering again gives 14 + 14 items, not doubled.

### Finding 8: standard regression

**Round trip** puppet → normal → puppet after End contact, Key contact, Remove contact and Pin location: **0.0 mm** on both scenes. `run_hl` round-trip keys: plain 0.0067 mm and Rigify 0.2014 mm, equal to v6.3. `8_worst_rig_moved_by_the_switch_itself_mm` = 0.0.

**`tests_headless.py` against `tests\out\rv63p_final_*`** (`out\hl_compare.txt`, script `scripts\cmp_hl.py`):

| comparison | bool/str leaves | differ | which | one side only |
|---|---|---|---|---|
| plain v6.3 → v6.4 + patch | 186 | 1 | `10_detail/foot_R flick/pending_at_end` | 6 (tick series length) |
| Rigify v6.3 → patch, run A | 210 | 0 | - | 12 (tick series) |
| Rigify v6.3 → patch, run B | 210 | 1 | `10_detail/head flick/pending_at_end` | 12 |
| **Rigify run A vs run B (same code)** | 210 | 1 | `head flick/pending_at_end` | 6 |

The only flags that differ are "pending" flags and tick series. They also differ between two runs of the same code, so they are wall-clock noise. Numeric leaves differ in 250-324 places in every pair, including A vs B: these are timing-budget numbers.

**Native (`PUPPET_NATIVE=1` through `native_boot.py`, as the launcher does)**:

| rig | exit | solves | answered by C++ | answered by Python | bool/str leaves that differ from Python |
|---|---|---|---|---|---|
| plain | 0 | 12 646 | 12 634 | 12 (tol=None) | 21 |
| Rigify | 0 | 10 998 | 10 986 | 12 (tol=None) | 22 |

- **What the differences are.** All 21 / 22 are timing flags:
  - "pending" flags: 1-2 flick, 6 in `16_…/pending_before_release`, 9 in `3b_cancel_while_pending`;
  - 6 `stopped_early` flags in test 16, True → False: the faster solver finishes the release inside the cap.
  - No other boolean or string differs.
- **The 12 Python solves.** All 12 come from test 13, `13_old_solver_step`. It calls the old v3 solver with `tol=None`, which the C++ build refuses (`puppet_solver.hpp:454`, the shim then lets Python answer). The window never uses that solver. The native-solver review counted the same 12 and 0 fallbacks in the drag sessions (the native-solver step 1 review, `REVIEW.md:155-157`). **Acceptable.**
- **One limit of the test.** With C++, test 16's `forced_flag_true` turns False, so the forced "stopped early" path is not exercised.

**Variety rigs and scenes** (`reg\scripts\var.py` from the v6.3 review, `scripts\var_all.sh`): ARP, Mixamo, CloudRig, Rig Creator, quadruped, tube, wall, steps.
- All 8 start with **0 errors**.
- Every value equals the v6.3 review's final run: joint drag, skin drag, pin set/clear, live hold, bake hold, rows changed after Remove bake.
- The steps scene's mid joint moves 2.95 mm of 50, because a contact holds it. That was the same in v6.2 and v6.3.

### Finding 9: launcher (no change)

`scripts\launcher_test.ps1`, log `out\launcher_test.txt`:

| case | result |
|---|---|
| `-DryRun`, `-Native 0/1/shadow` × plain, rigify, steps, wall (12) | command printed, 0 files written, caller environment identical. `native_boot.py` comes before `launch_user.py` only for 1 and shadow |
| `-Native 0` command vs the v6.3 launcher (4) | identical after normalising the folder name and time stamp |
| real path of a **copy** of the launcher (in `review\launch_copy`) with `PUPPET_BFA_EXE=whoami.exe`, `-Native 0/1/shadow` | the caller environment (sentinels in PUPPET_RMB, PUPPET_NATIVE, TEMP) is identical afterwards. No Bforartists started |

A `PUPPET_RMB` set in the caller's console is passed on to the window. The TRY_ME describes this as the test switch, so it is intended.

### Patch

- `code_patch\puppet_window.py` (full file) and `code_patch\puppet_window.py.diff`: 5 hunks, each tagged `RV64 (finding N)`. No solver file is touched.
- `code_patch\TRY_ME.md` and `.diff`:
  - the menu opens on release;
  - the 3 px drag rule;
  - how pressed entries look;
  - the status bar timing;
  - "Same four" now reads "for example these two";
  - what to report.

**Re-run on the patch:**
- `t_rv64` 67/67 on both scenes. On the delivered code, 3 fail: M2, H1, H3, findings 2-4.
- builder `t_ctx` 54/55 on both scenes (C1 fails by design, finding 2).
- builder `t_panel_km` exits 0.

## 🧪 Not tested

- **Anything in a real window:**
  - that the CLICK really reaches the tool before the Pose map;
  - the popup position and look;
  - how a pressed entry looks in the menu;
  - a real orbit after a right-drag;
  - the Pose context menu on empty space;
  - Pie Menu in a window.

  All of these were derived from the C code and replayed over the real keymap data. No real event went through the window manager.
- Gizmos under the mouse (for example the navigation gizmo) take events before the tool. Not replayed.
- Drag threshold other than 3 px, HiDPI scale, tablet pen right-click, emulate-3-button mouse, "Blender" or right-click-select keymaps.
- The C++ solver in a real window.
- A rig change while the menu is open (only the "joint no longer in the rig" call was tested).
