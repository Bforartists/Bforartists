# Puppet Pose (window v6.1, live holds): try it by hand

> **Note added when publishing (state after the review and a first hands-on; it wins where the text below says otherwise).** The text below is the builder's, written before the review. (1) The review found that a key made in normal mode on a held limb inside a contact springs back to the hold 0.2 s later (68 mm on the tentacle, 226 mm on the biped thigh). Until that is fixed (the next round works on it): pose that limb in puppet mode, or end the contact there first (pie: End contact here). (2) With the review patch the flip guard is less eager (constant 20 instead of 12) and pie entries that cannot work on an end point are greyed; on an existing animation the first visit of a held frame costs 0.1 to 0.4 s, later visits are instant (a few ms). (3) "Nothing here was tried in a real window yet" is out of date: a first hands-on exists, see `README.md`, section 2.

A full-body pose tool for Pose Mode. You drag a joint or the **skin**, the body follows like a puppet. A **contact** says "this joint stays where it is from frame A until the frame before B" (a foot on the ground, a tentacle tip on a wall). Nothing here was tried in a real window yet (everything was tested headless): tell me what looks wrong.

## Start (one PowerShell window per command; your own Bforartists is not touched)

```
<work>/window/v6_1\launch_user_window.ps1 -Launch <work>/window/v6_1\scenes\launch_tentacle_wall.json
<work>/window/v6_1\launch_user_window.ps1 -Launch <work>/window/v6_1\scenes\launch_biped_steps.json
<work>/window/v6_1\launch_user_window.ps1 -Rig plain
<work>/window/v6_1\launch_user_window.ps1 -Rig rigify
```
Fresh copies go to `v6_1_window\session`. Auto key is **off** at the start: turn it on to make contacts.

## What changed since v6.0

1. **Dragging on the skin works again.** It was broken since v5.8 by one line that had slid into a comment (a press on the skin never found a joint to drag and was cancelled).
2. **Right-click opens a pie menu** (on a joint or on the skin). The hover icons are gone. The pie acts on the joint you right-clicked, even if the mouse moved over another joint before you clicked an entry. Entries: Pin location, Pin rotation, Lock stop (bend limit), Lock rotation, Lock joint, Clear this joint (with a small "Clear all" under it), and, when a contact holds the joint on this frame, End contact here and Remove contact. Pressed entries look pressed. Double-click still pins; the letter keys P O L J U X C still work.
3. **Holds are Live.** Contacts are solved while you scrub or play. Nothing is written into your action, no layer, no generated keys.
4. **Bake only when you ask.** See below.
5. Small things: the chest pulled straight back with the hips pinned no longer pops (a jump is shown as at most 40 mm per mouse step); a pin switched on with later key poses says so in the status line; Ctrl (rotate) and Alt (twist) also work when you press on a joint dot; Rigify IK poles that you did not key are no longer moved by the tool.

## Live and Bake in five lines

* **Live**: the puppet solves the hold at every frame you look at, in puppet mode and in normal mode. Your own keys and the contact keys are the only truth.
* The state is always shown in the sidebar (box "Contacts and locks") and as one line in the viewport: *Live: not baked*, *Baked: up to date*, *Baked: out of date*. Plain Blender and exports do **not** see Live holds.
* **Bake holds to the rig** writes the holds into an NLA layer, in small steps with a progress meter (Esc cancels). Needed before export or before opening the file in plain Blender.
* Change a key or a contact after a bake: the state turns "out of date", the layer is switched off and Live takes over again (never both). **Remove bake** takes the layer off.
* Checkbox **Bake when leaving puppet mode** (off): when you switch tool or mode and the holds are not baked, they are baked then. Never while you pose.

## Known rough edges

* The sidebar and the pie were only drawn into recording stand-ins headless. Real spacing, icons and the progress bar need your eyes.
* Live costs about 6-40 ms per frame that has a contact to solve (numbers in the report). Playback is not at full speed on a heavy rig.
* If you key only one bone of a held chain in normal mode, the other bones are solved again each time; keying the same one bone again and again can creep by about 0.5 mm per round. Keying the whole pose is stable.
* With an up-to-date bake Blender stores keys you make in normal mode relative to the layer (its own NLA rule). On the two prepared scenes this changed no frame by more than 1.1 mm (the layer there is small); a bake with big offsets could change more. When in doubt press Remove bake (or check that the state line says Live) before you edit keys in normal mode.
* On a rig that already has other NLA tracks, Live works but the bake is refused with a message.
* Between the last held frame and the first free frame a bake fades the hold out over one frame; Live ends it at once (whole frames are identical).
* The window shadows these keys while the tool is on: LMB double-click, Ctrl+LMB, Alt+LMB, RMB, P, O, L, J, U, X, C.

## What to tell us

Does the pie feel right (slots, size, labels, the joint it acts on)? Is the state line clear? Do you notice the Live cost while scrubbing and playing? Does skin dragging feel like v5.9? Any entry that did something other than its name.

Details and numbers: `FIX_REPORT_V6_1W.md`. Tests: `tests\p61`.
