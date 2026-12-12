# Puppet Pose (window v6.5): try it by hand

A full-body pose tool for Pose Mode. You drag a joint or the **skin**, the body follows like a puppet. A **contact** says "this joint stays where it is from frame A to frame B, both held" (a foot on the ground, a tentacle tip on a wall). Nothing here was tried in a real window yet (everything was tested headless): tell me what looks wrong. <!-- RV63 (finding 20) -->

## Start (one PowerShell window per command; your own Bforartists is not touched)

```
<work>/window/v6_5\launch_user_window.ps1 -Launch <work>/window/v6_5\scenes\launch_tentacle_wall.json
<work>/window/v6_5\launch_user_window.ps1 -Launch <work>/window/v6_5\scenes\launch_biped_steps.json
<work>/window/v6_5\launch_user_window.ps1 -Rig plain
<work>/window/v6_5\launch_user_window.ps1 -Rig rigify
```
With the C++ solver, for example these two (add `-Native 1` to any of the four above; about 3x faster drag on light rigs; `-Native shadow` = Python answers and C++ runs beside it, differences go to `logs\native_*.log`):
```
<work>/window/v6_5\launch_user_window.ps1 -Rig plain -Native 1
<work>/window/v6_5\launch_user_window.ps1 -Launch <work>/window/v6_5\scenes\launch_tentacle_wall.json -Native 1
```
`-Native 0` (the default) is the start as before. `-NativeDir`, `-NativeShim`, `-NativeBoot` point at the reviewed build, shim and boot script (defaults are set). <!-- V64 (item 2) -->
Fresh copies go to `v6_5_window\session`. Auto key is **off** at the start: turn it on to make contacts. Add `-DryRun` to only print the command.

## What changed since v6.4 (v6.5): the gizmo look and where its settings live

Drawing and settings only: the solver, the pins and the contacts behave exactly as in v6.4. <!-- V65 -->

1. **Sizes.** The pin dot and the lock square are the same size now (about 11 px across at UI scale 1). The outer rotation ring and the outer lock outline are about 16 % smaller, with the same line weight. Everything scales with the UI scale, which already contains your screen's pixel size (on a HiDPI screen the marks were twice too large before the review patch). <!-- RV65 (finding 3) -->
2. **Colours.** Pins (the dot AND the rotation ring): **orange** while only live, **ochre red** once recorded. Locks (the square AND the outline): **blue** while live, a **slightly purpler, darker blue** once recorded (darker like the recorded pin, so the two stay apart also for colour-blind eyes). <!-- RV65 (finding 4) --> Only the shape tells location from rotation. The bone tints follow: blue = bone from a locked joint, orange = bone from a joint with a rotation pin.
3. **Hover and drag use your theme.** Pre-highlight (joint and skin section) = the theme's *selected* colour; the part you drag (line, dragged joint, dragged section) = the theme's *active* colour. Change the theme and the next redraw follows. The colour shows as a soft glow around the joint; the joint dot itself stays white, so **a filled orange dot is always a pin** and an orange ring always a rotation pin. <!-- RV65 (finding 4) -->
4. **Smooth edges.** Dots, rings and squares are drawn with a 1 px soft edge (no more jagged large marks).
5. **Softer hover.** The joint and the skin section fade in (150 ms) and out (220 ms) together, with a lower peak. A 16 ms timer runs only while a fade moves; nothing redraws when idle.
6. **Overlays > Puppet.** Pose Mode, the *Armature Overlays* popover (the pose icon next to Overlays), section **Puppet**: *Show gizmos* (master; the rest folds away when off), *Gizmo opacity*, *Show puppet skeleton*, *Highlight sections*, *Tint strength*, *Fade in*, *Fade out*, *Show contact labels*. The sidebar keeps the tool settings and one line: "Display settings: Overlays > Puppet".
   * The section shows only on the puppet's armature, in Pose Mode, with the Puppet Pose tool. *Tint strength* greys out while *Highlight sections* is off. <!-- RV65 (finding 8) -->
   * Blender's own **Overlays** switch (the main one in the header) now hides the puppet gizmos too, like the rig bones. <!-- RV65 (finding 6) -->
   * *Show gizmos* off (or *Gizmo opacity* 0): nothing is drawn, but the tool still drags and pins. The status bar then ends with "(puppet gizmos hidden: Overlays > Puppet)", and the sidebar's Joint line still follows the mouse. <!-- RV65 (finding 9) -->
   * These settings last for the session (all 3D views share them) and are back to their defaults at the next start; they are not saved in the file. <!-- RV65 (finding 11) -->

Please look at: is the pin dot clearly **orange** (not yellow) and the lock square clearly **blue** (not sky blue)? Before the review patch a real viewport would have shown them much lighter (the pictures could not show it). <!-- RV65 (finding 1) --> Do the dot and square read as one size? Is the hover now calm (try Fade in / out 0 and 400)? Can you tell the hover glow from a pin at a glance? Is the recorded lock still blue enough for you? Does the Puppet section sit well in the Armature Overlays popover?

## What changed since v6.3 (v6.4)

1. **Right-click is a context menu now, not a pie.** Click (press and release, no drag) the right button on a **joint dot** or on the **skin** and a normal drop-down menu opens at the mouse **when you let go** (not on the press). Its title line is the joint's name (plain text, the joint you clicked, also on the skin; shown once, RV64 finding 2). If the mouse moves more than 3 pixels between press and release, Blender counts it as a drag and orbits instead (the drag threshold of this window's own fresh settings). An entry that is on (a pin or lock that is set) is drawn as a filled, highlighted row. Then, with separators: *Pin location, Pin rotation, Lock stop (bend limit), Lock rotation, Lock joint* | *Key contact here (location), Key contact here (rotation), End contact here* | *Remove contact, Remove all contacts on this joint, Remove all contacts (n)* | *Clear this joint, Clear all*. Same entries, same words, same greying with the reason in brackets, same status line, one undo step each as in the pie. <!-- V64 (item 1) -->
2. **Right-drag no longer triggers anything.** With the context menu the tool takes no right-button press at all: a right press-and-drag is left to Bforartists (orbit, as everywhere else). Only a click opens the menu. Right-click on empty space is not taken either: Bforartists' own right-click answers (in Pose Mode its Pose context menu). <!-- V64 (item 1) -->
3. **The setting.** Sidebar > Puppet > **Right-click**: *Context Menu* (default) or *Pie Menu*. With *Pie Menu* the v6.3 pie behaves exactly as in v6.3 (it opens on the press, so a right-drag over a joint or the skin does not orbit; that is the "too triggering" part, now your choice). The hint line in the viewport follows the setting; the status bar line follows at your next mouse move in the 3D view (RV64 finding 4). The setting is per session (back to Context Menu at the next start); for tests, start with the environment variable `PUPPET_RMB=pie` (or `menu`). A native version would put this in Preferences > Keymap (the tool's right-click entry) or in the tool's settings; here it is only a panel setting. <!-- V64 (item 1) -->
4. P / O / L / J / U (and X, C, double-click) work as before.
5. **Launcher: `-Native 0|1|shadow`** (see above): the C++ solver switch of the v6.2 native launcher. <!-- V64 (item 2) -->

To go back to the pie: sidebar > Puppet > Right-click > Pie Menu.

## What changed since v6.2 (v6.3)

1. **Ctrl-drag (rotate) follows your mouse on the screen.** The bone turns about the view direction through its joint by the angle your mouse sweeps around that joint, so a clockwise mouse is a clockwise bone, from every camera (front, back, top, three-quarter). On a **joint dot** the bone that starts at that dot swings about the dot. On the **skin** the pivot is the joint at the start of the bone you touched. Near the joint (about 17 px) nothing turns until the mouse is outside it, then it carries on from there: no jump. Pressing without moving changes nothing.
2. **Alt-drag (twist) has one direction from every side.** Moving the mouse across the bone drags the near side of the bone along with it. When the bone points at you, a clockwise mouse is a clockwise twist.
3. **Right-click menu on a joint (the pie in v6.3, a context menu since v6.4): contacts are explicit.** In the pie: south-west box: *Key contact here (location)*, *Key contact here (rotation)*, *End contact here* (this frame is the last one held: pressed on frame 5 the label reads `1-5`, the foot is free from frame 6; on a contact's last frame it says it already ends there). south-east box: *Remove contact*, *Remove all contacts on this joint*, *Remove all contacts (n)*. They work whatever Auto key says. **P / O over a joint inside a contact do the same, Auto key on or off**: after its first frame they end it on this frame, on its first frame they remove it (the status line says "it started on this frame"). An entry that cannot act is greyed and says why in brackets. Each is one undo step and the status line says what was keyed or removed, with the frames. <!-- RV63 (findings 20, 21) -->
4. **Look.** The contact label is only the frames (`12-30`, or `12-` when it has no end); its presence says the contact is recorded. The joint hover highlight is smaller, white and soft and fades in and out (about 135 ms); the drag line is white with a black edge too (no orange or yellow left, so they cannot be mistaken for the pins). A pin or lock that is only live keeps its colour; once it is keyed it is drawn shifted: location pin orange -> red, rotation pin blue -> purple, locks green -> dark green. A mark is "recorded" only when a contact key holds the frame you are on. <!-- RV63 (findings 30, 31, 34) -->
5. **Graceful limits (experiment, OFF).** The solver has a switch for a softer hand-over at a bone limit. It did not beat v6.2 on every pull, so it is off. To compare: start with `-Graceful` (see below). Details and numbers in `FIX_REPORT_V6_3W.md`.

To compare the old rotate mapping: set `PUPPET_ROT_MAP=0` in the environment before starting.

Start with the experiment on: `launch_user_window.ps1 -Rig plain -Graceful` (sets `PUPPET_TUNING=1` and `PUPPET_GRACEFUL=1` for that window only).

## What changed in v6.2 (kept)


1. **Your own key wins on its frame, and nothing else moves.** In normal mode (I key, Auto key, Dope Sheet, Graph Editor) rotate or move a bone that is inside a contact and key it. What you see when you let go is what stays: the bone exactly as keyed, every other bone as before. If your key moves the held joint off its contact, the viewport line and the sidebar say so: *"your key at frame 27 breaks the contact by 47 mm (puppet mode plants it again)"*. You decide: keep it, or pose that frame in puppet mode to plant it again. Before, the bone swung back (v6.1) or the rest of the body moved 0.2 s after the key (v6.2 before the review). <!-- RV62 (finding 1) -->
   * Around your key your change fades in and out up to the neighbouring keys of that bone (at most 12 frames), so it moves like your own curve. <!-- RV62 (finding 1) -->
   * Move the key in time, delete it, undo it, save and reload: the edit follows the key. A pose you make **with the puppet** on that frame makes the frame the puppet's again.
   * While you drag a bone in normal mode the tool does nothing to the scene (no jitter). Without a key the pose goes back to the animation on the next frame change, as Blender does for any unkeyed pose.
2. **The bake never sits between you and your keys.** While you work (puppet mode or normal mode) the bake layer is **off** and the puppet solves live from your raw keys. The bake is switched **on only while the file is written** (File > Save), so the saved file plays the holds in plain Blender; right after the save it is off again. The state line says whether the file on disk holds an up-to-date bake.
3. **State and pie fixes.** An F-curve modifier added after a bake turns the state to "out of date". A bake that had nothing to write (CloudRig, the tube) now says "nothing was needed". Pressing "Pin location" on a joint inside a contact now ends it (or removes it on its first frame), with Auto key on or off. <!-- RV63 (finding 21) -->

## Live and Bake in five lines

* **Live**: the puppet solves the hold at every frame you look at. Your keys and the contact keys are the only truth.
* The state is shown in the sidebar (box "Contacts and locks") and as one line in the viewport: *Live: not baked*, *Baked: up to date*, *Baked: out of date*.
* **Bake holds to the rig** writes the holds into an NLA layer (progress meter, Esc cancels). It stays off in your session and is switched on only while you save.
* Change a key or a contact after a bake: "out of date". Saving then writes a file that does **not** hold the contacts in plain Blender: bake again first.
* Checkbox **Bake when leaving puppet mode** (off): bakes when you switch tool or mode.

## Known rough edges

* Only a real window shows the menu, the pie, the sidebar, the progress bar, the timing of the 0.2 s tick and real modal transforms. All were tested through the same functions the window calls.
* After you key a bone inside a contact in normal mode the contact gives way on that frame (it fades back in towards your neighbouring keys). Normal mode is plain Blender: to keep a foot planted while you change a leg, pose it in puppet mode. <!-- RV62 (finding 1) -->
* The edit rule only applies to keys you made inside a contact. A contact added later over old keys still overrides them (the status line tells you).
* The list of your edits lives in memory and in the rig object, so it is also in the autosave and in Save a copy. <!-- RV62 (finding 5) -->
* On a rig that already has other NLA tracks, Live works but the bake is refused with a message.
* The joint hover only fades out while the mouse is over the 3D view. Move straight from a joint to the sidebar, the header or another editor, or switch tool or mode, and that joint stays highlighted until the mouse is back over the view (as in v6.4). <!-- RV65 (finding 12) -->
* The window shadows these keys while the tool is on: LMB double-click, Ctrl+LMB, Alt+LMB, P, O, L, J, U, X, C, and the right-button CLICK (Context Menu setting) or right-button PRESS (Pie Menu setting). <!-- V64 (item 1) -->

## What to tell us

Right-click a joint and the skin: does the menu open where you expect, is the right-drag orbit back, is the menu too long or in the wrong order? Is the Pie Menu setting something you want to keep? <!-- V64 (item 1) --> Please also tell us if a right-click on a joint ever opens **no** menu, the **Pose** context menu, or **two** menus, and if a normal right-click often turns into a small orbit instead (then the 3-pixel drag threshold is too tight for you). The title at the bottom left of the viewport now says v6.5. <!-- RV64 (findings 1, 6) -->

Rotate a bone of a held leg or tentacle in normal mode, with Auto key on: does it stay, and does nothing else move when you let go? Is the "breaks the contact" line clear, and is puppet mode the place you would go to plant it again? <!-- RV62 (finding 1) --> Is the state line clear about what is in the file?

Details and numbers: `FIX_REPORT_V6_5W.md` (v6.5), `FIX_REPORT_V6_4W.md` (v6.4), `FIX_REPORT_V6_3W.md`, `FIX_REPORT_V6_2W.md`. Tests: `tests\p65` (new), `tests\p64`, `tests\p63`, `tests\p62`, `tests\p61`.
