# Puppet Pose (window edition v6.0, animation round): try it by hand

> **State after the independent review (10 Dec):** the review patch is in `code\` and the two scenes were made again with it. For this hands-on only the **Layer** method is offered: "How contacts are held" and "Merge contacts into my keys" are hidden. After each release the window answers in under a second and finishes the rest of the hold in the background. Where this text below says otherwise, this note wins. Details: `review\REVIEW.md`.


A full-body pose tool for Pose Mode. You drag a joint **or the skin**; the body follows like a puppet. A **contact** says "this joint stays where it is from frame A until the frame before B" (a foot on the ground, a hand on a wall, a tentacle tip on a wall). Nothing here has been tried in a real window yet: drawing, the right-click menu, the badges, double-click and the sidebar were only tested with stand-ins and headless calls. Tell me what looks wrong.

## Start (one PowerShell window per command; your own Bforartists is not touched)

```
<work>/window/v6_0\launch_user_window.ps1 -Launch <work>/window/v6_0\scenes\launch_tentacle_wall.json
<work>/window/v6_0\launch_user_window.ps1 -Launch <work>/window/v6_0\scenes\launch_biped_steps.json
<work>/window/v6_0\launch_user_window.ps1 -Rig plain
<work>/window/v6_0\launch_user_window.ps1 -Rig rigify
```
Fresh copies go to `v6_0_window\session`. Auto key is **off** at the start: turn it on to make contacts.

## The workflow in six steps

1. **Pose, key, pose, key** in puppet mode with Auto key on. Your poses are keyed as **Extreme** keys (large diamond with a ring in the Dope Sheet).
2. **Hold a joint**: double-click it (or press P over it, or right-click > Pin location). With Auto key on this keys a contact **on** at this frame. Pose on: the joint stays put.
3. **Let it go**: double-click / P on the same joint at the frame where it should be free. That frame gets the **off** key: the joint is held on the frames before it and is yours again on that frame. Press on the first frame of a contact: the contact goes. Press on a frame in the middle: it ends there.
4. **Leave the tool** (normal Pose Mode): fix keys, edit curves, change timing and spacing, add breakdowns. The puppet changes **nothing** here, whatever you do.
5. **Come back** to the tool: the contacts show their new times and places (the place is the joint on the contact's first frame). If your edits made the joint move during its contact, the Contacts list says "loose by N mm" and the animation is left alone.
6. Carry on posing. Your earlier key poses stay as you made them; only the contacts around the frame you pose are made again.

## What the puppet does by itself, and what it never touches

By itself, **only after your own puppet action** (a drag released with Auto key on, a pin switched, "Rebuild all"): it makes the contacts around that frame true. It chooses how by itself and says it in small grey text in the Contacts list: *rig IK* (not built in this round: such limbs use the next ones), *IK holder* (one Empty in the collection `Puppet Contacts` and one IK constraint per contact; long chains such as the tentacle use IK over the whole chain), *in-between keys* (few keys that keep the joint within the tolerance, default 1 mm), or, **by default now**, a separate **layer** (an NLA track `Puppet Contacts` under your action; your own keys stay sparse and untouched). Sidebar: *How contacts are held* (Layer / IK when possible / In-between keys), *Contacts hold* (rebuild after puppet actions and on entering the tool / also after edits in normal mode / manual), the button *Contacts hold: on/off* (compare your raw keys with the held result) and *Merge contacts into my keys* (before an export). Switching a contact on or off also keys the pose you see on that frame (Extreme) so the animation continues from the plant.
It never changes anything in normal mode, never when you play, scrub or edit keys, and never your Extreme keys, except a key of yours that a *new* contact makes impossible (then the status says which frame moved and by how much).

## Keys in the Dope Sheet

large diamond with ring = your puppet pose (Extreme) - small diamond = automatic (Generated) - contact row = stuck on / off (on the bone, `contact`; locks: `lock_stop`, `lock_rot`).
After a drag the pose bones the tool keyed are selected and all other keys are deselected except the new pose keys, so retiming is easy. Whether this build's Dope Sheet shows custom-property rows of an unselected bone is not tested: if the contact row is missing with *Only Show Selected* on, select the bone (it is selected after a drag) or switch the filter off.

## Retiming and breakdowns in normal mode

* **Retime** (select keys of the frames, move them in the Dope Sheet): select the **pose keys and the contact keys** of those frames (box-select all channels of the rig). With *IK holder* the influence keys sit in the same action and move with them (nothing else to select; the Empty is fixed in the world and needs no keys). With *in-between keys* the small diamonds must be selected too. With the *layer* the layer is a separate action: it stays at the old frames until you come back to the tool (it is made again on entering, setting below).
* **Breakdown** inside a contact: with the IK holder the hold stays (0.001 mm on the tentacle test); with in-between keys the joint drifts until the next puppet action (up to 119 mm in the test) and the Contacts list says "loose by N mm" when you come back.

## Mouse first (new, not tried in a window)

Drag: pull. Ctrl-drag: rotate. Alt-drag: twist. **Double-click**: pin. **Right-click** on a joint or skin: menu (Pin location, Pin rotation, Lock stop, Lock rotation, Lock joint, Clear, Clear all, and for a joint with a contact: End contact here / Remove contact). Hover on a joint: a row of four small badges (pin location, pin rotation, lock stop, lock rotation) and an x; click one to toggle it. Setting: *Show click badges*. Letter keys still work: P O L J U X C.

## Known rough edges

See `FIX_REPORT_V6_0.md` (what is not met). Short list: the rig IK switch from FK is not built (an IK start works); Spline-IK for long chains is not built; the layer takes about 4 s per write-down on a biped (a whole contact group is rebuilt each time); the live-evaluation experiment is hidden and not in the sidebar; the layer method is a measured alternative, not the default; undo/redo sessions and the six variety rigs were not re-run; in-between keys on a biped take 30-40 s to write for a long contact (Python solve, 15-70 ms per frame).
