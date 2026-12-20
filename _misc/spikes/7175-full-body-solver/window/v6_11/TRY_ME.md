# Puppet Pose (window v6.11): try it by hand

One pose tool for Pose Mode. You hover the skin or a joint dot, the part that will move lights up, and you drag: the body, a face control, a finger or a bendy bone follows the mouse. A **pin** keeps a joint where it is, a **contact** keeps it there from frame A to frame B (a foot on the ground). The tool has been driven by simulated mouse and key events in a real window; nobody has judged it by hand yet. Please tell us what looks or feels wrong, on which rig, with which gesture.

Windows and PowerShell. The launchers start a **separate** Bforartists window with its own settings folder and a fresh copy of the rig file. Your own Bforartists is never touched.

## Before the first start

1. A Bforartists build 5.3.0 (Blender 5.4.0 Alpha core). Tell the launcher where it is, in the same PowerShell window:
   ```
   $env:PUPPET_BFA_EXE = "<full path of your bforartists.exe>"
   ```
   If `bforartists.exe` is on your PATH you can skip this.
2. The rig files (not part of this folder, see [`NOT_INCLUDED.md`](NOT_INCLUDED.md)). Put them in one folder with the names `body_male.blend`, `body_female.blend`, `body_male_real.blend`, `body_female_real.blend`, `biped_light.blend`, `biped_heavy.blend`, `mixamo_light.blend`, `mixamo_male.blend`, and tell the launcher:
   ```
   $env:PUPPET_RIGS = "<folder with the rig files>"
   ```
   Without it the launcher looks in a `rigs` folder next to the scripts.
3. For `tube_arm`: build the file once with `bforartists -b --factory-startup --python make_tube_arm.py -- maps\tube_arm.blend`.

## Start (one PowerShell window per line)

```
.\try.ps1 -List                      the rig names
.\try.ps1 -Rig body_male             Rigify body with face and fingers: the main test rig
.\try.ps1 -Rig biped_light           light Rigify biped, simple hands
.\try.ps1 -Rig mixamo_male           game skeleton on the body mesh, finger bones
.\try.ps1 -Rig tube_arm              bendy tube arm: the Bend test
.\try.ps1 -Rig body_female -DryRun   only prints what it would start
```
The other names: `body_female`, `body_male_real`, `body_female_real` (heavier meshes), `biped_heavy`, `mixamo_light`.

Any other prepared file, with an automatic map:
```
.\launch_user_window.ps1 -Blend <file.blend> -Map auto -Label "my rig"
.\launch_user_window.ps1 -Launch <launch.json>
```
`-Launch` reads a small json file with `blend`, `map`, `armature`, `label`, `notes`, `fk_start`, `default_pins` (paths in it are relative to the file; see `maps\launch_tube_arm.json`). `-Map <map.json>` takes a rig map (the ones in `maps\`). `-FkStart` is for a Rigify file stored in IK: it starts in FK rest.

The launcher sets up the scene (armature in Pose Mode, **Puppet Pose** tool selected, Puppet panel open in the sidebar, view framed) and prints `PUPPET READY`. Working copies go to `session\`, logs to `logs\`. Auto key is **off** at the start: turn it on to make contacts and keys.

## The gestures

| Gesture | What it does |
|---|---|
| **Drag** | Move. Body: the solver pulls the joint, or the section by the point you touched. Face and finger: the control under the mouse follows the skin point. |
| **Ctrl-drag** | Rotate (trackball). On the body the section turns about its joint. |
| **Alt-drag** | Twist, about the bone axis. |
| **Ctrl + right drag** | Scale the part under the mouse. The children keep their size. |
| **Alt + right drag** | Bend a bendy chain (a bowed arm or leg). |
| **Shift held before the press**, then drag | Smooth: relax a part towards its rest pose, like a sculpt brush. |
| **Shift** during any drag | Fine: a quarter of the mouse travel. No jump when you press or let go. |
| **Ctrl + wheel** | Level: the size of what you grab, smallest to broadest. At the top it enters **Full Body**. Does nothing during a drag. |
| **Plain wheel** | Always navigation, also during a drag. |
| **Right click** (press and release) | The tool's menu: Level, Elastic, pins, locks, contacts, clear. Also over empty space. |
| **Double-click** | Pin the location of the joint or part under the mouse. |
| **Esc** or **right button** during a drag | Cancel. Everything the drag wrote is put back exactly. |
| **Ctrl+Z** | Blender undo (one step per gesture). |

Keys (no modifiers; the mouse is over a joint or a part, also while a drag is held):

| Key | Meaning |
|---|---|
| **P** | Pin location |
| **O** | Pin rotation |
| **L** | Lock stop (the influence does not pass this joint) |
| **J** | Lock rotation (the joint stays rigid) |
| **U** | Lock joint (stop and rotation together) |
| **X** | Clear this joint's pins and locks |
| **C** | Clear all pins and locks |
| **R** | During a skin drag: trackball rotate while held (same as Ctrl) |
| **Backspace** | Reset what is under the mouse: face or finger skin: that control to rest; a body joint: its rotation, and the scale of that joint and of its direct children; a bent bendy chain: straightens what Bend changed |
| **Home** | Automatic level (Full Body off) |
| **Page Up / Page Down** | Level up / down, like Ctrl + wheel. Page Down also leaves Full Body |

With **Auto key on**, P and O on a frame also make a **contact**: the joint is held from that frame on. Make a contact on a joint, move on in the timeline, and use *End Contact* in the right-click menu on the frame where it must let go: that frame is the first free one. An open contact holds to the end of the animation. Contact keys show as small hold keys in the Dope Sheet. The sidebar box *Contacts* lists them and has **Bake holds to the rig** (needed to play the holds without the tool) and **Release Blend** (frames a joint takes to go back to your pose when a contact ends, default 3, 0 = a cut).

Header, left to right: Move, Rotate, Scale, Bend, Twist, Smooth, Fine, Level (with Auto and Full Body), Reset, Elastic, and **Puppet Options** on the far right (Hands: Puppet or Controls, Mirror, Pose X-Mirror, Auto key, keys and bake settings, Drag by surface, Rotate section, Hide rig bones). Highlight look, gizmo options and Show Control are in the viewport Overlays, in the *Puppet* part of the Armature overlays popover.

## Which gestures work on which keymap

Navigation wins: when your keymap or Preferences > Input uses the same button and modifiers to move the view, the tool leaves that gesture alone, it vanishes from the hint line and the sidebar legend shows it as not live. The header button for that mode still works. The tool checks the keymap when it starts, when the preference changes, and about once a second while it runs, so a change you make in Preferences is seen without a restart.

| Gesture | Bforartists | Blender, left-click select | Blender, right-click select | Industry Compatible | Emulate 3 Button Mouse on |
|---|---|---|---|---|---|
| Move, Rotate, Scale, Smooth, Fine | on the mouse | on the mouse | on the mouse | on the mouse | on the mouse |
| Twist (Alt + left) | on the mouse | on the mouse | on the mouse | **header only** (Alt + left orbits) | **header only** |
| Bend (Alt + right) | on the mouse | on the mouse | on the mouse | **header only** (Alt + right zooms) | on the mouse |
| Right click: tool menu | yes | yes | yes | yes | yes |
| Ctrl + wheel: Level | yes | yes | yes | yes | yes |
| Keys P, O, L, J, U, X, C, Backspace, Home, Page Up / Down | yes | yes | yes | yes | yes |

Checked with simulated events on `body_male` (132 checks, 0 failed). Emulate 3 Button Mouse is not visible to simulated events: the "Twist stays on the header" entry follows the preference and still needs a try by hand. On the two Blender keymaps a right press is taken by a small helper so the tool's menu opens on the release; a right *drag* without a modifier then does nothing (on the Bforartists keymap it orbits).

## Experimental switches

The normal start needs none of them.

Launcher switches (add them to any `try.ps1` or `launch_user_window.ps1` line):

* `-NoSoftLimits` starts with the old whole-body solver only (no "gives way in order" solve).
* `-ExactSolve` uses the slower exact version of the soft limits solve. Same poses (within a thousandth of a millimetre); only useful to compare speed.
* `-Native shadow|1` with `-NativeDir`, `-NativeShim`, `-NativeBoot` is for a C++ solver experiment that is **not** part of this folder; without those three it stops with a message.
* `-DryRun` only prints. `-SelfTestSeconds N` is for the test runners: the window quits itself after N seconds.

Environment variables (set them in the PowerShell window before the launch line):

| Variable | Effect |
|---|---|
| `PUPPET_BFA_EXE` | full path of `bforartists.exe` |
| `PUPPET_RIGS` | folder with the rig files |
| `PUPPET_RMB=pie` | the pie menu on right click instead of the menu (no setting on screen for it) |
| `PUPPET_FLIP_GUARD=0` | switch off the flip guard (it limits a joint step over 60 mm) |
| `PUPPET_ROT_MAP=0` | the old mapping of Ctrl rotate and Alt twist (not following the mouse on the screen) |
| `PUPPET_HELPER_W=<number>` | weight of the helper targets in Ctrl and Alt skin drags, default 0.0005 |
| `PUPPET_RV61_EXACT=0` | held frames solved with a time budget (the old behaviour) |
| `PUPPET_RV62_RULE=a` | the older rule: the body is solved again around a key you set inside a contact |
| `PUPPET_RV_BUDGET=<seconds>` | solve time per slice when contacts are written, default 0.5 |
| `PUPPET_LIVE_LENGTHS=1` or `0` | limb lengths re-read live (default off; a map can set `live_lengths`) |
| `PUPPET_L1_ROOT=0` | a thigh or collar drag is not treated as a limb drag by the soft limits solve |
| `V611_NO_FINGERS=1` | do not add finger joints to the map of a Rigify body |
| `FG_ARMATURE`, `FG_SHOW`, `FG_TOP` | face scan: armature name, hidden bone collections to include (comma list), head height |
| `RE_OFF=1`, `RE_VERIFY=1` | switch the re-entry cache off, or check each rebuilt scan against a fresh one |
| `PUPPET_TUNING=1` | lets the solver read its other `PUPPET_*` tuning variables. With the default launch these are hidden from the window on purpose |

Hidden settings (not on screen; in the Python console of the window: `bpy.context.window_manager.puppet_w5.<name> = ...`):

| Name | Default | Meaning |
|---|---|---|
| `soft_limits` | 0.5 | 0 = the whole body follows at once; 1 = it gives way in order, hips first |
| `solver` | `PUPPET` | `OLD` = the first solver |
| `carry_mode` | `rigid` | what a free arm does when the hips or chest move: `rigid`, `hang`, `room` |
| `budget_ms`, `release_cap_ms` | 25, 250 | solve time per mouse move, and for the final solve on release |
| `vertex_budget` | 60000 | meshes with more vertices get no section tint |
| `right_click` | `MENU` | `PIE` for the pie menu |
| `key_whole_pose` | off | P and O key every control of the rig (the old behaviour) instead of only what the contact needs |
| `contact_method` | `AUTO` | `KEYS`, `HOLDER`, `RIG_IK`: force one way of holding contacts (for tests) |

The test runners take their own variables (`V611A_ONLY`, `V611I_ONLY`, `V611I_FULL`, `V611SC_ONLY`, `V611SC_FULL`, `U_PARTS`, `K_PARTS`, `H_CONFIGS`, `ANIM_SHOT`, and so on); read the first lines of each `*.sh` and of the matching `code/*_test.py`.

## Things to test

1. **Hover and grab (`body_male`).** Move the mouse over the face, the hands, the forearm. Does the lit part match what moves when you drag? Switch the look between Soft and Crisp in Overlays > Puppet.
2. **Level.** Hover the face and turn Ctrl + wheel: small controls first, then broader, then Full Body. Is it clear which level you are on? Can you always get out again (Ctrl + wheel down, Page Down, Home)?
3. **Fingers and hands.** Pull a fingertip: the hand and arm should follow. Try Hands: Controls in Puppet Options.
4. **Pins.** Pin a foot (P over it) and drag the other hand and the hips. The foot stays. Double-click also pins.
5. **Rotate, twist, fine.** Ctrl-drag and Alt-drag on a forearm and a thigh. Press Shift in the middle of a drag: the speed drops to a quarter without a jump.
6. **Scale.** Ctrl + right drag on a forearm, then drag the hand: does it land under the mouse? Backspace over the joint resets it.
7. **Bend (`tube_arm` or `biped_light`).** Alt + right drag on the upper arm, near the shoulder, in the middle and near the elbow. Backspace straightens. Where does the grabbed point not reach the mouse?
8. **Smooth.** Hold Shift, press and scrub over a posed arm.
9. **Menu and options.** Right click on a joint, on skin and on empty space. Open Puppet Options.
10. **Contacts (Auto key on).** Pin a foot on frame 1, key a hand pose on frame 30, play. End the contact on frame 20 and look at the step. Change Release Blend. Bake and play in a plain Bforartists.
11. **Other keymaps.** In Preferences > Input choose Industry Compatible, or turn on Emulate 3 Button Mouse: do Twist and Bend show as not live, and do the header buttons still work?
12. **Leave and come back.** Pick another tool and pick Puppet Pose again: the second start should take a fraction of a second.
13. **Speed.** Which rig and which drag feels slow? A drag step takes 46 to 58 ms on the Rigify bodies in the tests.
