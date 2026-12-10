# Puppet Pose (window edition v5.9, contacts): try it by hand

A full-body pose tool for Pose Mode. You drag a joint **or the skin** of the character; arms, shoulders, spine and legs follow like a puppet. Pins (P / O) hold parts in the world, locks (L / J / U) keep a joint rigid.
New in v5.9: **contacts**. A contact says "this joint is stuck in place from frame A to frame B" (a foot on the ground, a hand on a wall, a tentacle tip on a wall). It lives in the **same animation** as your keys. There are no Bake / Hold / Go back / Refresh buttons any more: the in-betweens are kept true by themselves. Nothing has been tried in a real window yet: drawing, sidebar layout, mouse feel and the timers are tested with stand-ins only. Tell me what looks wrong.

## How to start

One PowerShell window per command (your own Bforartists is not touched).

```
<work>/window/v5_9\launch_user_window.ps1 -Launch <work>/window/v5_9\scenes\launch_tentacle_wall.json
<work>/window/v5_9\launch_user_window.ps1 -Rig plain
<work>/window/v5_9\launch_user_window.ps1 -Rig rigify
```

The first one opens the **tentacle wall** scene with the animation already in it (60 frames: the tip touches the wire wall at frame 15, stays on it while the base moves in until frame 40, curls off until frame 55). You get a fresh copy in `v5_9_window\session`, in Pose Mode, tool **Puppet Pose** selected, sidebar tab **Puppet** open. Auto key is **off**: turn it on to make contacts. `scenes\tentacle_wall_plain_blender.blend` is the same scene without any trace of the tool, to open in plain Blender.

## One track

The rig's own animation is the only animation. The puppet has no pose of its own: it reads the rig every time you press. A contact adds **two kinds of keys to the same animation**, nothing else:

* the **contact keys**: a 0/1 property called `contact` (`contact_rot` for a rotation pin) on the bone the joint belongs to, constant interpolation. You see it in the Dope Sheet under that bone, next to its rotation keys. 1 at the frame you pressed P, 0 at the frame you pressed P again.
* the **small diamonds**: the in-betweens inside the contact (and 4 frames after it), written by the puppet so the joint does not slide. They are ordinary keys of type "Generated".

## Make a contact in 3 steps

1. Turn **Auto key** on and go to the frame where the joint touches.
2. Press **P** with the mouse over the joint (press **O** to hold its rotation as well). A contact key "on" is written at this frame.
3. Go to the frame where it lets go and press **P** again. A contact key "off" is written there. The joint is held on every frame from the first to this one, then eases back to the animation over 4 frames (sidebar: *Ease out*).

Without Auto key, P and O work as before: a pin that holds the whole time and writes nothing.

## Edit on either side: it stays true

* **On the rig** (tool not needed): in normal Pose Mode move or rotate any control and key it, change the hips / root key, delete or move keys in the Dope Sheet or Graph Editor, drag the contact's "off" key to a later frame. A moment after you let go (nothing happens while a transform is running or while the animation plays) the status bar shows *updating contacts 12/40* and the small diamonds are made again, the frames around the playhead first.
* **In the tool**: pose, key, pose, key as before. After the release the contact follows.
* Both ways at once, as often as you like. Ctrl+Z undoes your edit together with the in-betweens that belonged to it (the in-betweens are checked again after every undo / redo).

What the contact does with your keys:

* The place the joint holds is **not stored anywhere**. It is where the joint is on the first frame of the contact, as your keys give it. Change the pose on that frame (either side) and the whole contact moves with it.
* A key of yours **inside** the contact that would pull the held joint away is corrected in place (it stays your key) and the status line says how far: *"L foot contact: your key on frame 14 was adjusted 23 mm to keep the contact"*. If you delete the contact, or move its end so that the frame is no longer held, your original value comes back.
* A small diamond you edit by hand (value or handle in the Graph Editor) becomes **your** key at the next check and is respected.
* If the joint cannot reach its place (the base moved too far away) the contact gives way smoothly and says so: *"it cannot reach the plant on frames 25-31 (up to 951 mm short)"*.
* The hips / root key is **yours**: the contact does not drag the root along. Only when the leg alone is a few millimetres short the root may give up to 5 % of the character height (the status line says so).

## What the small diamonds are (the sidebar legend says the same)

diamond = your key, small diamond = contact in-between (automatic), contact row = stuck on / off. After a drag with Auto key on, the pose bones the tool keyed are selected, so a Dope Sheet with *Only Show Selected* shows them (sidebar: *Select the bones I keyed*; it does not change how the tool picks joints).

## Remove a contact

Click the **X** next to it in the sidebar list *Contacts*, or delete its two keys in the Dope Sheet (the row `contact` under the bone). At the next check the in-between keys of that contact disappear; **your** keys are not touched and, if a key of yours was corrected, it goes back to the value you keyed. The animation is plain interpolation again. With the add-on removed the file plays back identically (all of this is ordinary keys). *Rebuild all* (sidebar) is only for emergencies.

## The sidebar

*Contacts* list (joint, frames, "up to date" / "updating", method in small grey text, X to delete), the checkbox **Keep contacts up to date** (on), **Ease out (frames)**, **Select the bones I keyed**, **Rebuild all**, the legend. The tool chooses by itself how a contact is held, you never choose: *rig IK* (the rig's own IK limb, when it is in IK on those frames), *IK holder* (a 2-3 bone chain on a normal armature: one empty in the collection `Puppet Contacts` + one IK constraint), *in-between keys* (everything else: long chains such as tentacles, generated rigs in FK, linked rigs). Everything a method added is removed when the contact's keys are deleted.

In the 3D view a contact shows as the pin marker plus its frame range (`contact 15-40`); while you scrub inside it the marker stays at the plant.

## Keys (tool active, mouse over the 3D view)

| what | how |
|---|---|
| Pull a joint / the skin | left drag on its dot / on the skin |
| Rotate the section | Ctrl (before or during the drag) or R |
| Twist | Alt |
| P / O | PIN location / rotation on the joint under the mouse (with Auto key on: a contact) |
| L / J / U | LOCK stop / rotation / joint (always timeless) |
| X / C | clear this joint / clear all (timeless pins; contacts are deleted from the list) |
| Esc or right mouse | cancel the drag (exact) |
| Ctrl+Z / Ctrl+Shift+Z | undo / redo |

## Known rough edges

* The refresh works in slices from a timer. On the tentacle a frame takes about 14 ms; on a Rigify or mixamo biped **one frame alone takes 70-170 ms to solve** (the rig IK / IK holder methods are instant), so there the UI can stall for a tenth of a second per slice and a 30-frame contact takes 2-7 seconds to catch up. The frames next to the playhead come first.
* In-between keys sit on whole frames (and on half frames where the joint would drift): between them the held joint can still be up to 0.8 mm (tentacle) to 3 mm (biped) off. The IK holder and rig IK hold at any time inside a frame (0.001-0.1 mm).
* The in-between keys also bend the curves right next to the contact a little (Blender solves all handles of a curve together): on the tentacle the animation before the contact can differ by up to 14 mm and after it by up to 23 mm. Deleting the contact gives the plain curves back exactly.
* A limb of a Rigify rig that is in **FK** is not switched to IK by the tool (not built): it gets in-between keys. A contact that follows a moving object (a platform, a prop) is not built either.
* Locks (L / J / U) no longer have frame ranges.
* After the contact ends the joint eases back over 4 frames; if it slid far from the animation meanwhile, the last frames move faster than the animation itself (about 15 % on the tentacle, more on bipeds). Raise *Ease out*.
* Not tried in a real window: GPU drawing (markers, text), sidebar layout, the real timer and depsgraph handler, the modal operator with Ctrl / Alt held.
