# Puppet Pose (window v6.2, your edit wins): try it by hand

A full-body pose tool for Pose Mode. You drag a joint or the **skin**, the body follows like a puppet. A **contact** says "this joint stays where it is from frame A until the frame before B" (a foot on the ground, a tentacle tip on a wall). Nothing here was tried in a real window yet (everything was tested headless): tell me what looks wrong.

## Start (one PowerShell window per command; your own Bforartists is not touched)

```
<work>/window/v6_2\launch_user_window.ps1 -Launch <work>/window/v6_2\scenes\launch_tentacle_wall.json
<work>/window/v6_2\launch_user_window.ps1 -Launch <work>/window/v6_2\scenes\launch_biped_steps.json
<work>/window/v6_2\launch_user_window.ps1 -Rig plain
<work>/window/v6_2\launch_user_window.ps1 -Rig rigify
```
Fresh copies go to `v6_2_window\session`. Auto key is **off** at the start: turn it on to make contacts. Add `-DryRun` to only print the command.

## What changed since v6.1

1. **Your own key wins on its frame, and nothing else moves.** In normal mode (I key, Auto key, Dope Sheet, Graph Editor) rotate or move a bone that is inside a contact and key it. What you see when you let go is what stays: the bone exactly as keyed, every other bone as before. If your key moves the held joint off its contact, the viewport line and the sidebar say so: *"your key at frame 27 breaks the contact by 47 mm (puppet mode plants it again)"*. You decide: keep it, or pose that frame in puppet mode to plant it again. Before, the bone swung back (v6.1) or the rest of the body moved 0.2 s after the key (v6.2 before the review). <!-- RV62 (finding 1) -->
   * Around your key your change fades in and out up to the neighbouring keys of that bone (at most 12 frames), so it moves like your own curve. <!-- RV62 (finding 1) -->
   * Move the key in time, delete it, undo it, save and reload: the edit follows the key. A pose you make **with the puppet** on that frame makes the frame the puppet's again.
   * While you drag a bone in normal mode the tool does nothing to the scene (no jitter). Without a key the pose goes back to the animation on the next frame change, as Blender does for any unkeyed pose.
2. **The bake never sits between you and your keys.** While you work (puppet mode or normal mode) the bake layer is **off** and the puppet solves live from your raw keys. The bake is switched **on only while the file is written** (File > Save), so the saved file plays the holds in plain Blender; right after the save it is off again. The state line says whether the file on disk holds an up-to-date bake.
3. **State and pie fixes.** An F-curve modifier added after a bake turns the state to "out of date". A bake that had nothing to write (CloudRig, the tube) now says "nothing was needed". Pressing "Pin location" on a joint inside a contact with Auto key off now tells you what to do (End contact here / Remove contact, or turn Auto key on).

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
