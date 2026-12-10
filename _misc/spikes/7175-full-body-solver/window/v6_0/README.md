# Puppet Pose window edition v6.0 ("animation round") and its independent review (tracker task #7175)

Research prototype in Python, not a Bforartists feature. This folder is the sixth step of the window tool record in [`../README.md`](../README.md): the version that keeps **contacts over time** (a foot on the ground from frame A to frame B) in an animation, held on a hidden layer, with the mouse used first. It runs on solver kit v6.1 ([`../../kit/v6_1/`](../../kit/v6_1/FIX_REPORT_V6_1.md)). The builder's fix report is [`FIX_REPORT_V6_0.md`](FIX_REPORT_V6_0.md); the independent review is [`review/REVIEW.md`](review/REVIEW.md); the text for a hands-on try is [`TRY_ME.md`](TRY_ME.md). Index of all rounds: [`../../PUPPET_ROUNDS.md`](../../PUPPET_ROUNDS.md).

Three levels: [1. Overview](#1-overview), [2. For artists](#2-for-artists), [3. Technical details](#3-technical-details).

**State: no hands-on result is recorded yet for this version.** Everything below was measured headless (Bforartists 5.3.0 (Blender 5.4.0 Alpha core), background mode, copies of the scenes and rigs). Drawing, the sidebar, the right-click menu, the badges, a real double-click and the mouse feel were tested with stand-ins and headless calls only.

## 1. Overview

Version 5.9 of the window tool kept contacts alive with a background refresh that changed the animation behind the animator's back. Version 6.0 turns that around: the puppet writes only after the animator's own puppet action (a drag released with Auto key, a pin switched), and in normal Pose Mode, on playback and while scrubbing it changes nothing. A contact is two keys on the bone (on, and off on the first free frame); the pose that holds the joint in place during the contact is written to a hidden NLA layer called `Puppet Contacts`, so the animator's own action stays sparse and as keyed. Mouse-first controls were added: double-click pins, right-click menu, click badges on hover. The builder measured the hold of a contact on the tentacle test scene over whole frames at 0.0008 mm (IK holder), 0.10 mm (Layer) and 0.84 mm (reduced in-between keys) and reported what was not built. The independent review found that, as delivered, the default Layer method broke the central promise (on the prepared biped scene the shown animation differed from the animator's keys by 328 to 332 mm on frames with no contact, and a first contact on a rig that already has an NLA track moved the whole animation by up to 398 mm), and that the window froze for 1 to 39 s after a pose. The reviewer wrote a patch of four files (every changed line marked `# RV60 (finding N)`); with it the findings 1 to 12 are patched (finding 3 as a prototype) and the result is "ready with warnings". The `code/` folder here is the patched state plus two hand-over edits (the method choice is hidden in the sidebar, the launcher sets the chest hold to 0.01). Still open: contacts that cannot be met on an existing animation, a Rigify IK pole that moves, a flip when the chest is pulled straight back, and everything only a real window can show.

## 2. For artists

### The workflow this version promises

| Step | What you do | What the puppet does |
|---|---|---|
| 🖱️ 1 | Pose, key, pose, key in puppet mode with Auto key on | Your poses are keyed as **Extreme** keys (large diamond with a ring in the Dope Sheet) |
| 📌 2 | Double-click a joint (or P, or right-click, Pin location) to hold it | With Auto key on: a contact **on** key on that frame. The joint stays put while you pose on |
| 🔓 3 | Double-click the same joint on the frame where it should be free | That frame gets the **off** key: held on the frames before it, yours again on that frame |
| 🎞️ 4 | Leave the tool (normal Pose Mode): fix timing, curves, spacing, add breakdowns | **Nothing.** The puppet changes nothing in normal mode, on playback or while scrubbing |
| 🔁 5 | Come back to the tool | The contacts show their new times and places (re-read from your keys). If your edits made the joint slide during its contact the list says "loose by N mm" and the animation is left alone |
| ➡️ 6 | Carry on posing | Earlier key poses stay as you made them; only the contacts around the frame you pose are made again |

### What is new in v6.0

| | New | Where |
|---|---|---|
| 🔑 | Contacts are **keys on the bone**: property `contact` (on/off) and `contact_rot`, locks `lock_stop` and `lock_rot`, constant interpolation. They move with the other keys when you retime | [`TRY_ME.md`](TRY_ME.md) |
| 🧅 | The hold lives on a **hidden NLA layer** `Puppet Contacts` (track and action), so your own keys stay sparse; playback needs no add-on (0.0 mm difference in plain Blender) | section 3.3 |
| ➡️ | **One-way rule**: puppet to normal, never back; no timer or handler rewrites your animation | section 3.2 |
| 🔁 | **Re-entry**: times come from the keys, the place is the joint's place on the contact's first frame, markers match to 0.0 mm (the review: 0.0 to 0.45 mm) | review, "Re-entry" |
| 💎 | **Extreme keys** for the poses you make, Generated for what the tool adds; keys of a switch show the pose you saw | [`TRY_ME.md`](TRY_ME.md) |
| 🖱️ | **Mouse first**: double-click pins, right-click menu (Pin location, Pin rotation, Lock stop, Lock rotation, Lock joint, Clear, Clear all, End contact here, Remove contact), hover badges, Ctrl-drag rotates, Alt-drag twists (the review: on skin drags only; on a joint dot they do nothing) | section 3.10 |

### What the review found, in plain words

![Layer effect outside contacts](review/pictures/rv60_1_layer_outside_contacts.png)
*Biped steps scene: how far the hidden layer pulls the shown pose away from your own keys. Red: as delivered (328 to 332 mm from frame 22 on, where no contact is). Blue: with the review patch.*

- 🚫 **As delivered: not ready.** The Layer method stored your keys "minus the layer" and the layer kept acting after a contact ended. Removing all contacts moved your key poses by up to 332 mm. After the patch: key poses after removing every contact move 0.0 to 0.8 mm on the two prepared scenes and on four of the six blind cases (the review text says "5 of 6"; a correction note was added to it). In the other two your own keys are not changed either, but a frame shows something else once the contacts are gone: on a frame where you posed only one foot while the other foot was held, that held foot follows your in-between keys again (up to 88 mm); and after "unpin, pose, P again" the new contact has no end, so it held the foot over your last key pose, which comes back when the contact is removed (243 mm). Section 3.3 has the numbers.
- 🧱 **A first contact on a rig that already has NLA tracks moved the whole existing animation** (398 mm on the plain biped, 204 mm on Rigify deform bones). Without other NLA tracks the first contact changes nothing (deform bones 0.006 mm or less). The patch keeps the contact but does not hold it when other NLA tracks are present, and says so in the status line.
- ⏳ **The window froze after a pose**: 1.2 to 8.8 s on the test scenes, 25 to 39 s for a first pin on a foot of an existing animation. With the patch the window answers in 0.64 to 0.93 s and a timer finishes the rest in short slices.
- 🖱️ **The click badges could not be clicked** (0 or 1 of 5 reachable). Patched: 5 of 5.
- 🦵 Several "pin off" cases pulled the joint back or deleted a later contact's end. Patched.
- ⚠️ **Hands-on warning:** after a release with Auto key the window is busy for under a second, then works in the background for seconds more (30 to 50 s on an open contact of the plain biped); there is no progress display.

![Key poses after removing every contact](review/pictures/rv60_2_keyposes_after_removal.png)
*After removing every contact: how far the key poses moved from what you saw. Red as delivered, blue with the patch. The two blue bars that stay large (overlap, unpin) are explained in section 3.3.*

![Click badges reachable with the mouse](review/pictures/rv60_4_badges.png)
*Click badges reachable per joint, hover rule replayed on a stand-in camera.*

### What the patch changed

- ✅ The puppet keys your pose as it is (the layer is muted while keying), the acted frame keeps exactly the pose you saw, and the layer is neutral one frame before a contact and on the first free frame.
- ✅ Fast write-down: per-frame cache, nearest frames first, the window answers after a budget of 0.5 s, a timer finishes the rest in 0.15 s slices.
- ✅ Contact switch rules fixed (off in the middle of a contact, unpin on the off-key frame), loose notes shown after every write-down, undo repairs what the timer wrote, badges reachable.
- ✅ With other NLA tracks, a pushed-down or switched action, or tweak mode: nothing wrong is written; the status line says why.
- 🙈 Hand-over edits (not part of the review patch): the sidebar choice "How contacts are held" is hidden, so only the Layer method is offered (the IK and in-between-key methods were found unsafe for a hands-on, finding 15); the launcher sets `PUPPET_CHEST_HOLD_W=0.01`.

### What is still open

- Holds that cannot be met are common when contacts are added to an existing animation (tentacle 57 to 88 mm; biped steps after a 108 mm root move 100 to 108 mm). With the patch they show as "loose by N mm".
- Rigify: an un-keyed IK pole value moved by 47 to 149 m on a contact switch (not patched).
- Pulling the chest skin straight back with the hips pinned can flip the body (single jumps of 744 to 1494 mm on some rigs); a guard prototype exists but is not in the patch.
- Normal-mode edits inside a contact leave a stale hold until you come back to the tool (18 to 372 mm in the review's cases); your action is never touched.
- Not built: rig IK with an automatic FK to IK switch, Spline IK for long chains, objects that follow a moving anchor.
- Everything that needs a real window (see sections 3.9 and 3.10).

![Builder: tip distance to the plant per frame](pictures/v60_tip_distance_per_frame.png)
*Builder's tentacle wall test (delivered code): tip distance to the plant, four methods, log scale. The shaded frames are held. These plots come from the builder's run, before the review patch.*

![Builder: keys per method](pictures/v60_keys_written.png)
*Keys written per method on the tentacle wall (builder's run).*

![Builder: key map per bone](pictures/v60_key_map_per_bone_and_method.png)
*Which keys land in the animator's action: Layer 0 generated keys, IK holder 3, in-between keys 867 (builder's run).*

![Builder: shape difference](pictures/v60_shape_difference.png)
*How far the held shape is from the puppet's own per-frame solve (builder's run).*

![Write-down seconds](review/pictures/rv60_3_writedown_seconds.png)
*Seconds per write-down: red as delivered (frozen), dark blue until the window answers with the patch, light blue until the timer has finished (review run).*

## 3. Technical details

### 3.1 Files

| Path | Content |
|---|---|
| `FIX_REPORT_V6_0.md` | builder's report: ten-line model, items 1 to 11, tables A, B, 8, method L, cost model, the second pass (`# V60b`), what is not met |
| `TRY_ME.md` | text for the hands-on, with a note at the top for the state after the review (that note wins where the text below it says otherwise) |
| `KIT_FILES.txt`, `KIT.md` | kit files run (kit v6.1) and which published file each omitted copy equals |
| `code/` | window code, patched state: `puppet_window.py` (window, mouse first, sidebar), `puppet_v60.py` (contact keys, re-entry, switches, write-down trigger, timer), `puppet_v60_build.py` (rebuild of contacts, methods M3), `puppet_v60_ik.py` (method choice, IK holder, M1 stub), `puppet_v60_layer.py` (layer method L), `puppet_v60_live.py` (hidden live-evaluation experiment). Other files of the work folder's `code/` equal published files (`KIT.md`) |
| `launch_user_window.ps1`, `launch_test_window.ps1`, `run_*.sh` | launchers and headless runners; paths were replaced by environment variables (`PUPPET_WORK`, `PUPPET_RIGS`, `BFORARTISTS`); the launcher sets `PUPPET_CHEST_HOLD_W` to 0.01 when it is not set |
| `scenes/` | `tentacle_wall.py` (builds the tentacle test scene), `launch_*.json` (launch files); no Blender files |
| `tests/` | builder's scripts (`p60/` tA to tL and s1 to s8, `scripts/`, `rv/`, runners) and result tables (`out/`) |
| `review/REVIEW.md` | independent review: verdict, findings 1 to 18, speed, kit v6.1, regression, recommendations, not tested; one dated correction note (blind cases, section 3.3) added when publishing |
| `review/scripts/` | the reviewer's scripts; raw output is in `review/out/` (JSON tables, `*_orig` as delivered, `*_patch` with the patch, `final_*` final runs) |
| `review/code_patch/*.diff` | the review patch as four diffs (the full patched files are the ones in `code/`) |
| `review/kit/KIT_RESULTS.md`, `review/reg/REG_RESULTS.md` | the two separate test runs of the review: kit battery and regression |
| `review/kit/scripts/`, `review/reg/scripts/` | their scripts (battery, feel, flip guard prototype `flip.py`, tables; regression drivers); three kit harness files equal published files and are listed in `KIT.md`. Their raw output is not published |
| `pictures/`, `review/pictures/` | 4 plots of the builder, 4 of the reviewer |
| `NOT_INCLUDED.md`, `EDITS.md` | what was left out; what was edited when copying |

Which run a result file comes from: `tests/out/` holds the builder's runs before the review patch, except `tests/out/rv60_final_plain` and `rv60_final_rigify` (the final headless run on the patched code; see 3.8). Some of its folders (for example `ta`, `tb`, `tc_*`, `plain_v59`, `rigify_v59`) are older v5.9 results kept from the folder this version was copied from (file dates; several equal `window/v5_9` files, see `KIT.md`). `review/out/` is the reviewer's own measurements (`*_orig` delivered code, `*_patch` and `final_*` patched code). The pictures in `pictures/` come from the builder's run, the pictures in `review/pictures/` from the reviewer's.

To start a hands-on from the work folder one needs the scene files and rig files, which are not published (`NOT_INCLUDED.md`); `scenes/tentacle_wall.py` and `review/scripts/mkscenes.py` build the two prepared scenes from the tentacle rig and the plain biped, as in the earlier window folders. The review's recommendation is to hand over the scenes made again with the patch (`mkscenes.py`), not the delivered ones, because the delivered scene files carry keys stored "minus the layer".

### 3.2 The contact model (builder, items 1 to 7)

1. One way: puppet to normal after the animator's own action; nothing runs in normal mode or on playback. v5.9's depsgraph handler, timer, scan and "your key was adjusted" are gone; the write-down runs only from `Drag.finish` and `Core.toggle`. Acceptance (`tests/p60/tA.py`, `tB.py`, builder): rotate and key one bone with the tool inactive, 0 other curve values differ, tentacle (4 methods) and plain biped (3 methods).
2. A contact is keys of a property on the bone: `contact`, `contact_rot`; locks `lock_stop`, `lock_rot`; constant interpolation. Held frames A to B-1; **B, the off key, is the first free frame** (v5.9 held through B inclusive, which caused the pin-off bug); no off key: held to the last key.
3. The plant is not stored: it is the joint's world place on frame A, re-read on entry (marker vs joint 0.0 mm on the tentacle, all methods, also after a retime of +6 frames; layer 0.005 mm).
4. On entry nothing is written to any action. The Contacts list shows the method (grey) and "loose by N mm" (max distance from the plant over the range, if more than 0.5 mm).
5. The method per contact is chosen by one function (`Engine.choose_method`): rig IK limb (M1, stub: not built, falls to M3); else armature editable, no other IK, chain free: M2 IK holder (2 to 3 bones plain, 4 and more long chains); else M3 in-between keys. `MECHANISM = "LAYER"` makes everything the layer method (L).
6. A write-down rebuilds contacts whose range contains or borders the acted frame, those just switched, those overlapping them in time, and (L) those whose raw keys changed.
7. Keys made by posing in the puppet: Extreme; tool keys: Generated. After a write all keys are deselected except the new pose keys.
8. Decision of the second pass ("what you see is what is keyed"): switching a contact on or off keys the pose seen on that frame as Extreme keys. The review made this the whole visible pose (finding 7).
9. Item 6 pin-off matrix (builder, `tests/out/tD`): before (30), first (34), middle (38), last held (41), at the off key (42), after (45); the review found two cases that failed (findings 5 and 8) and patched them.

### 3.3 The layer method (L) and the rule the review established

Storage: the action `<rig> Puppet Contacts` (fake user, slot named after the object) on one locked NLA track `Puppet Contacts`, strip Replace / Nothing, directly under the active action, which is set to Combine (the previous blend type is remembered in an object property and restored when the last contact goes). Maths (builder, measured): location and Euler offset = T minus U; quaternion final = layer times animation, so offset = T times U inverse; scale T / U; the strip must be Replace (with Combine on the strip the layer had about 1 % effect). Axis-angle bones are skipped. Visible pose against the puppet's solve: 0.018 mm in later builds on the tentacle (target 0.01 mm, not met: float32 quaternions).

The review showed that two faults together broke the promise (finding 1): keys written while the layer is present are remapped by Blender's NLA keyframe remapping and stored as "the pose you see minus the layer offset on that frame", and the layer did not return to neutral when the off-key frame was one of the animator's own key frames (`setdefault` kept the protected offset, constant extrapolation carried it to the end of the strip). **The rule that prevents it** (patched):

1. The puppet keys the pose with the layer **muted** (`puppet_v60_layer.raw_keying`), so Blender has nothing to remap against.
2. The acted frame keeps exactly the pose the animator saw at the release or switch (`core.seen_snap`).
3. Any other key frame keeps the animator's own keys if they hold the contact, else the pose as shown, else it is solved (the contact wins).
4. The layer is neutral **one frame before a contact and on the first free frame**, always.

Measured (review, as delivered): 52 of 99 layer curves ended off neutral on the biped steps scene; shown pose against your own keys 328 to 332 mm on frames 22 to 32; key poses after removing every contact 122 to 332 mm (frames 8 to 32); blind scenes on the plain biped layer effect outside contacts 20.6 / 33 / 82.9 mm, key poses after removal up to 205 mm; Rigify overlap 19.3 mm. With the patch: biped steps key poses after removal 0.0 to 0.5 mm, layer outside contacts 0.7 mm or less, 0 layer curves off neutral; tentacle 0.0 to 0.1 mm; blind row / first / root / rot 0.3 / 0.4 / 0.0 / 0.8 mm (as delivered 81.5 / 205.1 / 0.6 / 0.5 mm); Rigify 0.0 mm (except frame 17); repeat write-down 0 values everywhere.

The six blind cases on the plain biped, largest change of a key pose after removing every contact (from `review/out/blind`, delivered code, and `review/out/final_blind`, patched; `review/out/blind_patch` has the same patched numbers; these are the bars of the picture `rv60_2`):

| Blind case | As delivered | With the patch | Frame of the patched maximum |
|---|---|---|---|
| row (two contacts in a row on one foot) | 81.5 mm | 0.3 mm | 9 |
| first (contacts from frame 1, open at the end) | 205.1 mm | 0.4 mm | 7 |
| root (hips pinned) | 0.6 mm | 0.0 mm | |
| rot (rotation contact on a hand) | 0.5 mm | 0.8 mm | 20 |
| overlap (two feet overlapping) | 103.7 mm | **87.7 mm** | 17 (all other key frames 0.6 mm or less) |
| unpin (contact 34 to 42, then P again on 42 and the foot posed) | 192.0 mm | **243.4 mm** | 50 (all other key frames 0.1 mm or less) |

The review text says "5 of 6"; it is 4 of 6, and a dated correction note was added to `review/REVIEW.md`. What the two large numbers are (read from the review's tables, `review/scripts/blind.py`): in both, removal changed none of the animator's own keys (only the contact keys were removed), and the number equals what the layer added on that frame just before removal. It is the hold the contact gave, measured against a pose the contact itself held, not a change of the keys.

- *Overlap, frame 17:* the left foot was posed on 17 while the right-foot contact (8 to 22) held. The kit keys only what a drag changes, so the rest of the body on 17 is in-between; the hips pose on 19 then moved the shown pose on 17 by 44.8 mm, and the hold solved that frame again. Without the contacts, frame 17 shows the keys as they are. This is the review's "sparse keying" note in finding 1 (Rigify: 84.0 mm with the patch, 11.6 mm as delivered on that frame). What an animator sees: a frame where only one foot was posed while the other was held changes when a nearby frame is posed, and after removing the contacts the held foot on that frame no longer stays planted (the tables give the largest joint change, not which joint it is).
- *Unpin, frame 50:* with the patch, P again on the off-key frame 42 starts a new contact (finding 8). It has no off key, so it holds the posed foot to the last key (50) and overrides the key pose on 50 that was set before it (finding 16: by design, to be said in the status line). What an animator sees: posing the foot on 42 also changes the pose on frame 50 (by up to 226 mm in this case), and removing the contacts gives the frame 50 pose back as keyed. As delivered the 192.0 mm on frame 42 is finding 8 itself: the contact ran on from 34 to the end, and the repeat write-down before the removal pulled the posed foot back toward the old plant (218 mm).

Neither case is a write-down fault, but the promise "removing the contacts gives back exactly what you saw" holds only on frames where the puppet keyed the whole pose and no open contact overrides a later key.

### 3.4 The sliced write-down (finding 3, prototype)

Profile (review): open contact 62 solves times 560 ms (the pin is far from the raw pose: 988 polish calls, 28 of 35 s); near poses 29.5 ms per solve. The solve of a frame depends only on its inputs (the animator's pose there, pins, locks, protection), so a per-frame cache keyed by an input hash is exact. Frames are solved nearest to the acted frame first; after 0.5 s (`LAY.BUDGET_S`) the window gets control back and a timer finishes the rest in 0.15 s slices, never during a drag, playback or a modal operator; the whole group is rewritten from complete per-frame data (no partial clearing, which was the cause of the builder's partial rebuild failing, 12.9 mm on frames 16 to 21; from the code, not re-run). Result against a full rebuild from scratch: 0.0 mm tentacle, 0.045 mm biped steps, 0.15 mm open contact.

| Case | Delivered (frozen) | Window answers (patch) | Rest finished by the timer |
|---|---|---|---|
| tentacle wall | 1.2 to 1.3 s | 0.67 to 0.69 s | 0.7 to 0.9 s in 3 to 4 slices |
| biped steps | 3.7 to 3.9 s (cache alone 1.4 to 1.9 s) | 0.75 to 0.9 s | 2.4 to 4.3 s, slices 0.42 s or less |
| plain biped, open contact (first pin on a foot) | 25 to 39 s | 0.64 to 0.93 s | 31 to 48 s, slices up to 1.2 to 1.6 s |
| Rigify | 1.4 to 8.8 s | no figure in the review | no figure in the review |

The hold near the playhead right after the answer: tentacle 0.93 mm or less, biped steps 0.4 to 26 mm (quarter frames come last), open contact 0.14 to 10.7 mm. `PUPPET_RV_BUDGET=0` before the launcher gives the exact, blocking write-down. Not done: probing half frames near the playhead first, a warm start, cheaper far solves.

### 3.5 Findings 1 to 15 (review numbers)

| # | Severity | Finding | Numbers | Patched? |
|---|---|---|---|---|
| 1 | must fix | Layer: keys stored "minus the layer", layer acts after the contact ends | 328 to 332 mm on frames 22 to 32; key poses after removal up to 332 mm; retime 28.3 mm to 0.0 mm | patched |
| 2 | must fix | First contact changes an existing animation when the rig has NLA tracks | 397.9 mm / 10.8 deg plain, 203.6 mm Rigify deform bones; no NLA tracks: 0.006 mm or less | patched (contact kept, not held, with other NLA tracks) |
| 3 | must fix | Window frozen after each puppet action | 1.2 to 1.3 s tentacle, 3.7 to 3.9 s biped steps, 1.4 to 8.8 s Rigify, 25 to 39 s first pin | patched as a prototype (answer 0.64 to 0.93 s) |
| 4 | must fix | Rigify: a switch keyed all 27 controls | 27 bones at both switch frames | patched, then superseded by 7 |
| 5 | must fix | "Off" in the middle of a contact deleted a later contact's end | keys {3:1, 15:1, 40:0} lost the scene's contact 15 to 40; now [3,12) and [15,40) | patched |
| 6 | must fix | A hold that fails was not reported | 57 to 88 mm off with no note; now "loose by 76 mm" (tentacle), 109 / 108 mm (biped steps) | patched |
| 7 | must fix | The switch keyed only the joint's chain; the start frame drifted | pops into contacts 31 to 74 mm, now 0.0 to 4.1 mm; cost: one full key column per switch (plain overlap: 1380 Extreme keys) | patched |
| 8 | must fix | "Unpin here, pose, P again on the off-key frame" pulled the joint back | 118 to 131 mm at frame 42, repeat 218 to 231 mm; now [34,42) and [42, ...), holds 0.22 / 0.23 mm | patched |
| 9 | should fix | "Also after edits": the timer used the old place | entry said "loose by 97 mm"; now marker 0.018 mm | patched |
| 10 | should fix | Undo did not take back what the timer wrote | shown pose 79 to 116 mm off after Ctrl+Z; now holds 0.22 to 0.25 mm | patched |
| 11 | must fix | Click badges cannot be reached | 0 to 1 of 5 at scale 1, 0 at 1.5; now 5 of 5 | patched |
| 12 | should fix | `_playing()` reads `bpy.context.screen` (None from a timer) | not provable headless | patched (any window's screen) |
| 13 | should fix | Rigify: an un-keyed IK pole moved by a contact switch | 47 to 149 m (`thigh_ik_target.R`); deform bones differ 0.07 to 0.17 mm | not patched |
| 14 | should fix | Holds that cannot be met are common on existing animation | tentacle 57 to 88 mm; biped steps 100 to 108 mm; axis-angle bones 20 to 77 mm; locked rotation turned 0.14 to 2.55 deg | not patched (now shown as "loose by N mm") |
| 15 | should fix | "IK when possible" and "In-between keys" not safe for a hands-on | IK: repeat changes 26 values (2.4 mm), removal leaves key poses 22 to 89 mm off; in-between keys: 1.4 to 33 s, holds up to 42.8 mm, repeat changes 454 to 716 values (83.5 mm), 456 mm after removal with NLA tracks | not patched; hidden by the hand-over edit |

Warnings in the review (16 to 18): an open contact overrides every later key pose (198 mm at frame 40 in the blind "first" case; by design, to be said in the status line); removing contacts leaves the switch keys (190 added keys on biped steps, by the decision "what you see is what is keyed"); normal-mode edits leave a stale hold until you come back (rotate and key 79 to 97 mm, retime 18 to 108 mm, scale x1.5 93 to 372 mm, delete a key 69 to 291 mm, interpolation change 20 to 43 mm; entry repairs to 0.8 mm or less in 0.9 to 3.5 s; your action is never touched, 0 values in every case).

Verdict table of the review (as delivered / with the patch): tentacle wall ready with warnings / ready with warnings; biped steps **not ready** / ready with warnings (use the scene made again); plain biped **not ready** / ready with warnings; Rigify **not ready** / ready with warnings (pole still moved, finding 13); variety rigs (ARP, Mixamo, CloudRig, Rig Creator, quadruped, tube) ready with warnings (holds 0.001 to 5.6 mm, no errors) / same, plus loose notes shown. Features: Layer method not ready as delivered, ready with warnings with the patch; "IK when possible" and "In-between keys" hide behind an experimental fold; "Merge contacts into my keys" hide (the builder measured a fall back to 2346 dense keys); re-entry ready; double-click and right-click menu ready with warnings; click badges not ready as delivered, ready with the patch; undo ready with warnings (44 undo / redo landings exact).

### 3.6 The NLA question: does the first contact change an existing animation?

The review answered it (finding 2, `review/out/f2*`):

- **No NLA tracks: no.** Replace to Combine with the empty layer strip, every bone matrix and custom property over frames 1 to 24 in quarter steps: deform bones 0.006 mm / 0.001 deg or less; custom properties 0.0; scale keys 0.0; removing the layer restores everything to 0.0. (Combine normalises quaternion property values; the matrices are equal.)
- **With an NLA track under the animator's action: yes.** An "Animator base" track (root location, a spine bone, scale): the flip alone moves the animation 397.9 mm / 10.8 deg on the plain biped and 203.6 mm on Rigify deform bones, on frames with no contact. Cause: the active action is set to Combine (it then adds on top of the track instead of replacing it) and the Replace layer strip spans the whole scene. It goes back when the last contact is removed.
- A pushed-down or switched action, or tweak mode: the next pose read no contacts and deleted the layer and the hold.
- Patch (`LAY.blocked`, `LAY.foreign`): with other unmuted NLA tracks the **contact is kept but not held** and the status line says why (blend type stays Replace, matrices 0.0 mm apart from the switch keys); with a pushed-down or switched action or tweak mode nothing is written and the status line says why.

### 3.7 Kit v6.1 under the window (review, `review/kit/KIT_RESULTS.md`; builder, `../../kit/v6_1/`)

These results come from a separate test run of the review (headless, deterministic, simulated clock, never more than 4 processes at once).

- Battery T01 to T17 (84 drags per rig): **v6.1 is bit-identical to v6 plus the patch** on plain, Rigify, Mixamo and CloudRig (every task JSON, 2268 raw frame arrays per rig, 173 capture arrays). The re-runs of v5.3 and of the patch reproduce the earlier review to the last digit. In-reach pops (all) v5.3 / v6.1: plain 94 (105) / 96 (105); Rigify 57 (83) / 70 (94); Mixamo 59 (79) / 62 (83); CloudRig 53 (82) / 53 (84). Worst in-reach pop 288 / 288, 61 / 70, 70 / 78, 62 / 74 mm; pin slip 2.63 / 2.63, 3.28 / 3.07, 1.91 / 1.91, 4.71 / 4.83 mm; unfollowed 0 / 0, 6 / 0, 0 / 0, 17 / 15.
- Chest skin pulled straight sideways 150 mm with the hips pinned: twist 50 deg, lean 3.6 to 4.0 deg (plain 7.7), largest sample 31.5 mm, and the grab point stays **61 to 62 mm behind the mouse** (plain 3.3 mm); at 50 / 100 mm pulls 8 / 31 mm behind.
- Hips dragged 100 mm with the chest pinned: 87.7 mm, slip 0.18 mm, largest sample 4.6 mm, all four rigs.
- **Chest hold recommendation: `CHEST_HOLD_W` 0.01.** Chest pulled 100 mm with the hips pinned: head travel was 2.9 to 3.8 times the chest travel at 0. On Rigify: 0.001: 2.9x / 25 % counter bend / largest sample 13.7 mm; 0.003: 2.2x / 50 % / 10.7 mm; **0.01: 1.6x / 77 % / 7.5 mm**; 0.03: 1.2x / 91 % / 5.9 mm; 300: 1.0x / 100 % / 4.8 mm; 0.1 to 1 give a bump in the largest sample. Head 1.4 to 1.65 times the chest travel over the four rigs at 0.01; 0.003 if the bow should stay more visible. Both goals at once (head with the chest and no counter bend) are impossible. The battery has no chest-with-hips-pinned drag, so pops for this dial are not measured. The environment switch works (`PUPPET_TUNING=1`).
- **The back-pull flip:** pulling the chest skin straight back with the hips pinned gives a jump of more than 100 mm in 15 to 19 of 24 drags at every angle from +-2 to +-30 deg off straight back (5 of 24 at exactly 0), some up to +-60 deg; never with a 50 mm pull. Largest jump 944 mm (Mixamo), 1494 mm (plain, nothing pinned). It is a discontinuity of the solution (10 sub-steps of 0.5 mm still jump 292 mm median). A window guard (limit the shown move to 40 mm per sample when a sample moves a joint more than max(60 mm, 12 times the mouse step)) removes every jump over 100 mm (270 of 270) and turns it into a fast spin over about 18 samples; it also fires on 88 of 258 drags without a full flip. Release never jumps. Prototype in [`review/kit/scripts/flip.py`](review/kit/scripts/flip.py); not in the patch.

### 3.8 Builder's measurements and the final headless run

Builder's tables (delivered code, tentacle wall, `tests/p60/tA.py`; per method, one process each):

| | IK holder over 12 bones | in-between keys reduced (1 mm) | in-between keys dense | Layer |
|---|---|---|---|---|
| tip to plant, whole frames max / mean (mm) | 0.0008 / 0.0004 | 0.84 / 0.13 | 0.08 / 0.007 | 0.10 / 0.015 |
| keys written (in the animator's action / in the layer) | 4 / 0 (+1 constraint, 1 Empty) | 867 / 0 | 2346 / 0 | 0 / 2601 |
| shape vs the puppet's per-frame solve, mean / max (mm) | 5.9 / 31.0 | 0.17 / 1.5 | 0 | 2.6 / 31.0 |
| other curve values differ (item 1 acceptance) | 0 | 0 | 0 | 0 |
| playback without the add-on | 0.0 mm | 0.0 | 0.0 | 0.0 |

Plain biped (`tB.py`): hold whole-frame max 0.002 mm (IK holder), 1.69 mm (in-between keys), 0.33 mm (Layer); sub-frame 0.002 / 2.0 / 0.81 mm on the first foot, and the layer's 9.6 mm on the hand before the second pass fixed it (0.25 mm after); build time 4.3 s / 34.7 s / about 40 s (56 s after the second pass). The builder's second pass: sub-frame hold of the Layer 0.25 / 0.25 / 0.82 mm, repeat write-down 0 / 0 values, accuracy visible vs solve 0.016 to 0.018 mm (target 0.01 mm not met), rebuild time tentacle 6.1 s (9 write-downs), biped 56 s (14 write-downs, 3 contacts), "feels automatic" not met. Rigify with a foot contact: IK start hold 0.005 mm with 3 generated keys; FK start not built (falls back to 0.73 / 0.84 mm with 240 keys, or the layer 0.19 / 0.27 mm). Variety rigs (builder, `tJ.py`): hold 0.006 (mixamo), 0.012 (cloudrig), 0.05 (rigcreator), 0.63 (arp), 0.73 (quadruped), 3.76 mm (tube, out of reach). Cost model (`tF.py`): frame evaluation 0.08 / 0.11 ms, puppet solve per frame 13 to 63 ms (tentacle) and 15 to 22 ms (plain biped; Rigify 70 to 170 ms earlier), NLA with / without layer 0.100 / 0.076 ms and 0.189 / 0.113 ms per frame. Live evaluation experiment (hidden): 26.9 and 17.3 ms per frame, history-free (scrub difference 0.0000 mm), not real time in Python.

Builder's recommendation (before the review): IK first as the default, in-between keys for generated or linked rigs, the layer opt-in. In the second pass the builder switched the default to Layer. **The review's recommendation stands:** the Layer method is the default, with the patch; "IK when possible", "In-between keys", "Merge contacts into my keys" and the live experiment are hidden; the rebuild setting stays at "after puppet actions and on entering the tool"; budget 0.5 s; `CHEST_HOLD_W` 0.01.

**Final headless run on the patched code** (`tests/out/rv60_final_plain`, `tests/out/rv60_final_rigify`, `code/tests_headless.py`; neither log shows a traceback or an error): compared with the builder's run on the delivered code (`tests/out/plain60`, `rigify60`), 0 of 183 boolean and string results differ on the plain biped and 1 of 209 on Rigify, the timing flag `pending_at_end` of the "foot_R flick" case. The raw files are over 30 KB and are not published (`NOT_INCLUDED.md`); the review's own comparison (`review/reg/REG_RESULTS.md`, runs on the delivered and the patched code, plain and Rigify) found no boolean or string value that differs either, only timing-dependent sections moving as between two runs of the same code. Regression (review): six variety launch files and the two scenes, prepare 0.01 to 0.08 s, every skin ray hit and dragged, holds 0.001 to 0.64 mm (ARP, Mixamo, CloudRig, Rig Creator), quadruped 0.33 / 5.5 mm (quarter frames), tube 4.8 mm (out of reach, now reported), no error, track and layer action gone and blend type restored after removal, no orphan action after save and reload. Launcher `-DryRun`: all ten commands print the command and write nothing. Undo and redo: 44 landings (18 delivered, 26 patched) exact.

### 3.9 Where the review corrects the builder

The review stands wherever the two differ:

- The builder's item 1 acceptance (0 other curve values differ) holds for a key made with the tool inactive, but the layer promise as a whole did not hold (finding 1); the builder's "13.6 mm after a retime" is finding 1, not an acceptable effect of retiming.
- The builder's item 6 matrix passed; the review found the two failing cases (findings 5 and 8).
- The builder judged the tentacle badge test invalid (a joint projected 5e7 px away); the review redid it on a stand-in camera (finding 11).
- The builder's partial rebuild was switched off with the cause not found; the review gives the cause from the code (finding 3).
- The builder recommended IK first; the review hides the IK and in-between methods (finding 15).
- `TRY_ME.md` and `FIX_REPORT_V6_0.md` are the builder's texts and were kept as written (paths and the build name aside); only the note at the top of `TRY_ME.md` states the state after the review.

### 3.10 Not tested, and what to watch in a hands-on

Not tested (review): a real window (events, drawing, GPU, UI scale on screen, real double-click timing, real modal transforms with the timer); export; library overrides and linked rigs; a second armature with contacts of its own (only "a second armature is untouched": 0 changes); multi-slot animator actions; quaternion sign consistency beyond the layer's w >= 0 rule; Rigify FK-start and IK-start M1 builds; the "also after edits" timer during real playback (finding 12); the slice timer interleaved with real user actions; hands-on scenes on ARP and Rig Creator. Builder: M1 FK to IK switch, Spline IK, the live-evaluation experiment as a feature, the six-step story on Rigify, undo of the item 11 actions, Blender's own Decimate and Clean, skin drag by a real mouse ray.

To watch in a hands-on (only a real window shows these):

1. After every release with Auto key the window is busy (patch: 0.67 to 0.9 s, then a timer works in 0.15 to 1.6 s slices; delivered: 1 to 39 s frozen). No progress is shown.
2. Double-click: the first click is a zero-move drag (keys nothing); the second press arrives as DOUBLE_CLICK. If Blender is busy longer than the double-click time after the first click, the second press becomes a new drag.
3. The right-click menu entries "End contact here" and "Remove contact" call the pin toggle: with Auto key off they switch a timeless pin instead; "Remove contact" appears twice on the first frame of a contact.
4. Ctrl and Alt change only skin drags; on a joint dot they do nothing although the hint says "Ctrl-drag: rotate".
5. Keys the tool shadows while active: LMB double-click, Ctrl+LMB, Alt+LMB, RMB (passes through on empty space), P, O, L, J, U, X, C.
6. Hover casts a mesh ray at every mouse move with "Drag by surface" on (heavy meshes).
7. With the badge grace zone a joint lying under the row of another joint cannot be hovered until the mouse leaves the row.
8. The flip when the chest is pulled straight back (744 to 1494 mm in one sample).
9. Blender's own keyframing in normal mode inside a contact still goes through the layer remap (only the puppet's own keys are fixed).
10. The status line is the only place where "Contacts are not held: NLA tracks ..." or "nothing written: tweak mode" appears.

Paths in the texts were made relative: see [`../README.md`](../README.md#paths-were-made-relative); in the texts `v6_0_window\` is `window/v6_0/`. Edits made when copying are in [`EDITS.md`](EDITS.md).
