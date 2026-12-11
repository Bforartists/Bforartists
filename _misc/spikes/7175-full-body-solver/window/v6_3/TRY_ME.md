# Puppet Pose (window v6.3): try it by hand

A full-body pose tool for Pose Mode. You drag a joint or the **skin**, the body follows like a puppet. A **contact** says "this joint stays where it is from frame A to frame B, both held" (a foot on the ground, a tentacle tip on a wall). Nothing here was tried in a real window yet (everything was tested headless): tell me what looks wrong. <!-- RV63 (finding 20) -->

## Start (one PowerShell window per command; your own Bforartists is not touched)

```
<work>/window/v6_3\launch_user_window.ps1 -Launch <work>/window/v6_3\scenes\launch_tentacle_wall.json
<work>/window/v6_3\launch_user_window.ps1 -Launch <work>/window/v6_3\scenes\launch_biped_steps.json
<work>/window/v6_3\launch_user_window.ps1 -Rig plain
<work>/window/v6_3\launch_user_window.ps1 -Rig rigify
```
Fresh copies go to `v6_3_window\session`. Auto key is **off** at the start: turn it on to make contacts. Add `-DryRun` to only print the command.

## What changed since v6.2 (v6.3)

1. **Ctrl-drag (rotate) follows your mouse on the screen.** The bone turns about the view direction through its joint by the angle your mouse sweeps around that joint, so a clockwise mouse is a clockwise bone, from every camera (front, back, top, three-quarter). On a **joint dot** the bone that starts at that dot swings about the dot. On the **skin** the pivot is the joint at the start of the bone you touched. Near the joint (about 17 px) nothing turns until the mouse is outside it, then it carries on from there: no jump. Pressing without moving changes nothing.
2. **Alt-drag (twist) has one direction from every side.** Moving the mouse across the bone drags the near side of the bone along with it. When the bone points at you, a clockwise mouse is a clockwise twist.
3. **Right-click pie on a joint: contacts are explicit.** South-west box: *Key contact here (location)*, *Key contact here (rotation)*, *End contact here* (this frame is the last one held: pressed on frame 5 the label reads `1-5`, the foot is free from frame 6; on a contact's last frame it says it already ends there). South-east box: *Remove contact*, *Remove all contacts on this joint*, *Remove all contacts (n)*. They work whatever Auto key says. **P / O over a joint inside a contact do the same, Auto key on or off**: after its first frame they end it on this frame, on its first frame they remove it (the status line says "it started on this frame"). An entry that cannot act is greyed and says why in brackets. Each is one undo step and the status line says what was keyed or removed, with the frames. <!-- RV63 (findings 20, 21) -->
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

* Only a real window shows the pie, the sidebar, the progress bar, the timing of the 0.2 s tick and real modal transforms. All were tested through the same functions the window calls.
* After you key a bone inside a contact in normal mode the contact gives way on that frame (it fades back in towards your neighbouring keys). Normal mode is plain Blender: to keep a foot planted while you change a leg, pose it in puppet mode. <!-- RV62 (finding 1) -->
* The edit rule only applies to keys you made inside a contact. A contact added later over old keys still overrides them (the status line tells you).
* The list of your edits lives in memory and in the rig object, so it is also in the autosave and in Save a copy. <!-- RV62 (finding 5) -->
* On a rig that already has other NLA tracks, Live works but the bake is refused with a message.
* The window shadows these keys while the tool is on: LMB double-click, Ctrl+LMB, Alt+LMB, RMB, P, O, L, J, U, X, C.

## What to tell us

Rotate a bone of a held leg or tentacle in normal mode, with Auto key on: does it stay, and does nothing else move when you let go? Is the "breaks the contact" line clear, and is puppet mode the place you would go to plant it again? <!-- RV62 (finding 1) --> Is the state line clear about what is in the file?

Details and numbers: `FIX_REPORT_V6_2W.md`. Tests: `tests\p62` (new), `tests\p61` (kept).
