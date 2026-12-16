# Puppet posing, rounds 4 to 6.1: index and summary (tracker task #7175)

This file is the index of the later puppet work: the puppet kit versions 4 to 6.1, the window tool versions 5 to 6.6, the plain-chain study, the pins and locks study and the rig variety round. The earlier rounds (kit versions 1 to 3 and the first engine runs) are in [`puppet-round/`](puppet-round/README.md). Every number below names the file it comes from; nothing here was measured again.

Three levels: [1. Overview](#1-overview), [2. For artists](#2-for-artists), [3. Technical details](#3-technical-details).

## 1. Overview

Puppet posing is a research prototype of a full-body pose tool for Pose Mode: the animator drags a joint (or the skin), a solver poses a plain skeleton of the main joints in memory, a JSON map says which of the rig's own controls receive the result, and ordinary keys are written. Pins hold other parts in the world while one part is pulled, locks keep joints rigid. In these rounds the kit went from version 4 to 6.1 and the window tool from 5 to 6.0; each step was checked by an independent review and, from version 4.1 on, on rigs from other engines (Auto-Rig Pro, CloudRig, Mixamo control rig, Rig Creator, Rigify), on a plain dog and on plain tubes. The result: on the Rigify and plain bipeds the tool is fit for a hands-on try with written warnings; the write-back into the rig's controls is solid (touch, cancel, repeat and keys hold); the remaining faults are in the solver's feel (pops, out-of-reach route dependence, a chest that does not bend the waist on some maps) and in the map: the tool needs a short list of rig facts that it cannot yet find alone. An animator tried versions 5.3, 5.6, 5.7 and 5.9 by hand in a window; the automated tests of 5.7 and later used stand-ins for drawing.

## 2. For artists

### What the tool does today

| | What you can do | Where |
|---|---|---|
| 🖱️ | Drag a hand, foot, hips, chest or head, or grab the skin; the body follows like a puppet | [`window/v5_9/TRY_ME.md`](window/v5_9/TRY_ME.md) |
| 📌 | Pin parts (P location, O rotation) so they stay put while you pull another part | same |
| 🔒 | Lock a joint (L, J, U) so it stays rigid | same |
| 🌀 | Ctrl turns a section, Alt twists it, Esc or right mouse cancels exactly, Ctrl+Z undoes | same |
| ⏱️ | With Auto key on, P holds a joint from one frame to another (a contact) inside the same animation | [`window/v5_9/FIX_REPORT_V5_9.md`](window/v5_9/FIX_REPORT_V5_9.md) |
| 🦴 | Works on a plain skeleton with no control rig (automatic map), on Rigify, and, with a map, on the other rigs below | [`variety/`](variety/README.md) |

### Where it works

| Rig | State after the reviews | Notes |
|---|---|---|
| ✅ Plain biped | ready with warnings | no control rig needed, automatic map |
| ✅ Rigify light biped | ready with warnings | the straight knee will not bend (old, unchanged) |
| ⚠️ Mixamo control rig | yes with warnings | open the stored IK file; chest drag with hips pinned does nothing |
| ⚠️ CloudRig | after three small fixes | stored IK file, `read` line on hips, wider chest twist range |
| ⚠️ Auto-Rig Pro | yes with warnings | the waist does not bend when the chest is dragged |
| ⚠️ Rig Creator | yes with two warnings | do not run with the add-on installed; one hips-and-head-pinned twist breaks the drag |
| ✅ Plain dog | hand over with warnings | the reviewer's automatic map beats the hand map |
| ❌ Rigify dog | no | a coupling the map format cannot express |
| ✅ Tentacle (12 bones) | ready with warnings | with the reviewer's launch file; not ready on the snake |

Sources: [`variety/*/review/REVIEW.md`](variety/README.md), "Verdict" of each.

### What was learned

- ✅ The write-back is sound: a press without movement writes nothing, cancel is exact, the same drag repeated gives the same pose, keys you made stay as you keyed them (kit v5 review, "Verdict": these "do hold").
- ✅ The same mouse point gives the same pose in most cases (v5.2: 177 of 180 plain revisits, 166 of 180 Rigify, [`kit/v5_2/FIX_REPORT_V5_2.md`](kit/v5_2/FIX_REPORT_V5_2.md), section 1).
- ✅ Pins and locks can be switched in the middle of a drag without the body jumping (v5.2 and v5.3).
- ✅ A pose you made by hand with the rig's own controls is read exactly (v6: read-back 0.0 mm on Rigify, Mixamo and quadruped, [`kit/v6/FIX_REPORT_V6.md`](kit/v6/FIX_REPORT_V6.md)).
- ⚠️ The tool needs facts about a rig that are not in its bones: which control writes which joint, which bone shows the true twist, the end stops of knees and elbows, the IK/FK switch. Part of this can be found automatically; the list is in section 3.
- ⚠️ The map's guessed limits are not harmless: they decide whether a hand-made pose can be read at all and how far a squat can go (ARP: a 450 mm squat stopped 188 mm short with ankle limits of 50 degrees, 3 mm short with 80, [`variety/arp/launch.json`](variety/arp/launch.json)).

### What is still rough

- ⚠️ Dragging the chest with the hips pinned: fixed in kit v6.1 (hips move 83 to 88 mm of 100), but the head now travels 258 to 340 mm for a 100 mm chest pull, an open question ([`kit/v6_1/FIX_REPORT_V6_1.md`](kit/v6_1/FIX_REPORT_V6_1.md), items 3 and 4).
- ⚠️ A hand to the floor stays 111 mm short on Rigify (same file, item 8).
- ⚠️ Pulling straight back through the spine axis can flip the body by 744 to 944 mm in one sample (same file, open question 4).
- ⚠️ Far out of reach the pose still depends on the route of the mouse ([`kit/v5_3/review/REVIEW.md`](kit/v5_3/review/REVIEW.md), "Verdict").
- ⚠️ Contacts: the in-betweens bend the animation next to the contact (up to 14 mm before and 23 mm after on the tentacle) and one frame takes 70 to 170 ms to solve on a Rigify or Mixamo biped ([`window/v5_9/TRY_ME.md`](window/v5_9/TRY_ME.md), "Known rough edges").
- ❌ A limb of a Rigify rig in FK is not switched to IK by the tool for a contact, and a contact that follows a moving object is not built (same file).
- ❓ From window 5.7 on, the automated tests used stand-ins for drawing, sidebar layout, mouse events and timers; these parts were only seen in the animator's hands-on tries (5.7, 5.9, 6.0, a first one with 6.1 and a round trip with 6.2 that reported no fault; 6.5 with the priority solver on 11 December 2026, much better and kept; 6.6 on 16 December 2026, accepted, wheel made stronger and able to reach 0; the 6.0 and 6.1 tries are summarised in [`window/v6_1/README.md`](window/v6_1/README.md), the 6.2 try in [`window/v6_2/README.md`](window/v6_2/README.md#the-hands-on-try)).

## 3. Technical details

### 3.1 Kit versions (folder [`kit/`](kit/README.md))

| Version | What changed | Verdict of its independent review (file) |
|---|---|---|
| [4](kit/v4/PUPPET_REPORT_V4.md) | write-back only: FK control location kept, body control rotation kept, Euler and quaternion keys past 180 degrees, gain model; solver is the v3 solver | fixes hold for touch, hold with limits for drags; axis-angle continuity does not hold ([`kit/v4/review/REVIEW.md`](kit/v4/review/REVIEW.md), section 3) |
| [4.1](kit/v4_1/PUPPET_REPORT_V4_1.md) | a touch writes nothing; axis-angle and quaternion keys keep their turns and length | no kit-level review; four engine reviews: write defects fixed for real drags on Mixamo (796 own drag pairs) and Rig Creator (1717), with one exception for short quaternion curves; ARP and CloudRig hold with limits ([`kit/v4_1_engines/`](kit/v4_1_engines)) |
| [5](kit/v5/PUPPET_REPORT_V5.md) | stage 1: constraint-overridden controls not written, quaternion length kept, press below threshold writes nothing; stage 2: new solver preset `puppet` (limbs first, trunk for what the limb cannot reach, free parts held by mass), four switches per joint (PIN location, PIN rotation, LOCK stop, LOCK rotation) | "Not ready for a live window on either rig": no return after out-and-back (150 to 475 mm), pops up to 21 mm (143 mm out of reach), Rigify rig up to 153 mm from the solver ([`kit/v5/review/REVIEW.md`](kit/v5/review/REVIEW.md), section 1) |
| 5.1 (fix report not archived) | every move starts from the press pose; the rig follows the solver each move; keys bracketed per channel | plain: closer, not yet; Rigify: no; still pops on erratic paths (198 vs 406 pops over 72 runs), same point gives other poses (34 of 180), a quick flick hangs 0.17 to 0.58 s ([`kit/v5_1/review/REVIEW.md`](kit/v5_1/review/REVIEW.md), section 1) |
| [5.2](kit/v5_2/FIX_REPORT_V5_2.md) | one-problem solve with smooth trunk stiffness, anytime `step()`, `settle()`, `release()`, no rebase on pin toggles | Rigify: v5.2 (hands-on yes); plain: a mix; new fault: the stall of up to 1.4 s and 250 mm behind the mouse ([`kit/v5_2/review/REVIEW.md`](kit/v5_2/review/REVIEW.md), section 1) |
| [5.3](kit/v5_3/FIX_REPORT_V5_3.md) | removes the stall (follows within about 100 ms), rotation pins mid-drag, three carry modes | Rigify: hand over after a one-line window fix; plain: hands-on try after the fix with two rough edges; keep Rigid carry ([`kit/v5_3/review/REVIEW.md`](kit/v5_3/review/REVIEW.md), section 1) |
| [6](kit/v6/FIX_REPORT_V6.md) | soft joint limits, waist, chest drag with hips pinned, grab point API, knee fold, chains, time-based fade, IK foot, automatic map, `check_map` on any map | "Replace v5.3 after the patch": as delivered 1.5 to 2.3 times the in-reach pops of v5.3; with the one-file patch (limits become hard end stops widened to the press pose) pops return to the v5.3 level ([`kit/v6/review/REVIEW.md`](kit/v6/review/REVIEW.md), Verdict) |
| [6.1](kit/v6_1/FIX_REPORT_V6_1.md) | the review patch plus nine items: items 1 to 7 PASS, 8 NOT DONE, 9 PARTIAL; 84-drag battery bit-identical to v6 plus patch | no independent review on disk |

### 3.2 Window versions (folder [`window/`](window/README.md))

| Version | Runs on | What changed | Verdict |
|---|---|---|---|
| 5 | kit v5 | first window: drag, pins, locks, sidebar tab (fix report not archived) | no window review on disk |
| 5.1, 5.2, 5.3 | kit 5.1, 5.2, 5.3 | window editions of those kits (fix reports not archived) | no window review on disk; the kit reviews apply to the solver |
| 5.4 | kit 5.3 | undo and redo with the pins, leaving the tool, pins from the rig, generic launcher (fix report not archived) | plain can go to the animator now; Rigify not yet: `read_pose(clamp=False)` makes it worse when a joint is out of limits (19 % of the random drags) ([`window/v5_4/review/REVIEW.md`](window/v5_4/review/REVIEW.md)) |
| [5.5](window/v5_5/FIX_REPORT_V5_5.md) | kit 5.3 | clamped read, pin versus joint rule, persistent handlers, hidden meta-rig, launcher | not ready as delivered (overlay text gone during drags; moving the character makes pins hold 300 mm away); ready with warnings with the patch ([`window/v5_5/review/REVIEW.md`](window/v5_5/review/REVIEW.md)) |
| [5.6](window/v5_6/FIX_REPORT_V5_6.md) | kit 5.3 | pins and locks hold only while the tool is used; colours, error text, notes box, dry run | ready with warnings; one must-fix (a 41 to 65 mm snap after Esc following a pin key), 9-line patch ([`window/v5_6/review/REVIEW.md`](window/v5_6/review/REVIEW.md)) |
| [5.7](window/v5_7/FIX_REPORT_V5_7.md) | kit 5.3 | mesh sections, drag by the skin, frame ranges for pins, how to hold animated pins (rig IK, holders, bake) | not ready as delivered (five faults, e.g. Ctrl or R mid-drag throws the body 770 mm); ready with warnings with the patch ([`window/v5_7/review/REVIEW.md`](window/v5_7/review/REVIEW.md)) |
| [5.8](window/v5_8/FIX_REPORT_V5_8.md) | kit 6 plus the review patch | grab point, automap, holds with blend, plant follows edits, heavy meshes, modifier scheme | no window review on disk; builder: items PASS except the range-end pop in the hard scene |
| [5.9](window/v5_9/FIX_REPORT_V5_9.md) | kit 6 plus the review patch | contacts: one track, derived plant, automatic in-betweens, method chosen by the tool | no window review on disk; builder: tip holds to 0.165 mm on the tentacle wall, not met: cache bends the neighbouring animation, 70 to 170 ms per frame on bipeds |
| [6.0](window/v6_0/README.md) | kit 6.1 | contacts over time as keys on the bone, held on a hidden NLA layer; one-way rule, re-entry, mouse first | not ready as delivered (the layer left the animation 328 to 332 mm from the animator's keys on frames with no contact; a first contact on a rig with NLA tracks moved it by up to 398 mm); ready with warnings with the review patch ([`window/v6_0/review/REVIEW.md`](window/v6_0/review/REVIEW.md)); a hands-on with 6.0 is summarised in the [6.1 README](window/v6_1/README.md#what-the-hands-on-with-v60-had-shown-and-why-v61-changes-the-design) |
| [6.1](window/v6_1/README.md) | kit 6.1 | skin drag restored, right-click pie menu instead of hover badges, contacts held live (no layer, no generated keys), bake only on request, flip guard | not ready as delivered (a key made in normal mode on a held limb inside a contact springs back 68 to 226 mm; 0.16 to 0.33 s per held frame on an existing animation; the same frame 0.08 to 1.24 mm different from visit to visit; phantom pins after Ctrl+Z); ready with warnings with the review patch, except the rule for keys made in normal mode inside a contact ([`window/v6_1/review/REVIEW.md`](window/v6_1/review/REVIEW.md)); a first hands-on is summarised in its README |
| [6.2](window/v6_2/README.md) | kit 6.1 | the animator's own key wins on its frame, bake muted while working and on only inside a save, modifier and "nothing was needed" state texts | not ready as delivered (every normal-mode key on a held limb moved other joints 11 to 429 mm 0.2 s later; the key was ignored again after undo of a puppet pose, a tiny Graph Editor nudge or an autosave); ready with warnings with the review patch, which makes the key win and move nothing else ([`window/v6_2/review/REVIEW.md`](window/v6_2/review/REVIEW.md)); a hands-on round trip with the patched version reported no fault, the requests that followed go to the next round ([6.2 README](window/v6_2/README.md#the-hands-on-try)) |
| [6.3](window/v6_3/README.md) | kit 6.1 | Ctrl and Alt drags follow the mouse on the screen (rotate about the view direction, twist by the near side), contact pie with key, end and remove entries, label with numbers only, calmer hover, separate colours for recorded marks; limits that give way gradually tried behind a setting that stays off | ready with warnings with the review patch ([`window/v6_3/review/REVIEW.md`](window/v6_3/review/REVIEW.md)): items 1, 3 and 4 pass the headless measurements; item 2 not met (the builder's design and the review's designs were each worse on some pulls; with the setting off the results equal v6.2); the review found a pinned hips sliding 66 to 82 mm under a Ctrl or Alt turn, a dead zone growing with zoom and a hover bug hiding all dots, all patched; the old p61 and p62 batteries fail 32 of 1057 checks (not rewritten); hands-on: none recorded at staging time, nothing was seen in a real window ([6.3 README](window/v6_3/README.md)) |
| [6.4](window/v6_4/README.md) | kit 6.1 | right-click on a joint or the skin opens an ordinary context menu on click (title = joint name, the entries of the 6.3 pie), a right-drag is left to the view orbit, right-click on empty space gives the normal Pose menu; the 6.3 pie stays behind a sidebar setting (default Context Menu); the launcher can start the window with the C++ solver module | ready to try in a window with the review patch ([`window/v6_4/review/REVIEW.md`](window/v6_4/review/REVIEW.md)): the right-click design was settled by reading the event code and replaying 54 right-button cases over the real key configuration loaded headless (54 of 54, both scenes), not in a real window; four small faults patched (joint name twice, tooltip and undo name said pie, old status hint after switching, title said v6.2); the final headless run differs from v6.3's in no boolean or string result on the plain rig (0 of 183) and in 3 of 209 on Rigify, all wall-clock pending flags; hands-on: none recorded at staging time, nothing was seen in a real window ([6.4 README](window/v6_4/README.md)) |
| [6.5](window/v6_5/README.md) | kit 6.1 | gizmo consistency pass: pin dot and lock square the same size, two colour families (pins orange, locks blue; recorded marks darker), theme colours for hover and drag, smooth edges, a calmer hover fade, the display settings in Overlays > Puppet; plus a priority solver experiment for limits that give way gradually, behind a switch | do not try it in a window without the review patch ([`window/v6_5/review/REVIEW.md`](window/v6_5/review/REVIEW.md)): the new edge shader wrote its colours straight into the sRGB overlay buffer (pin yellow, lock sky blue), patched; the final headless run differs from 6.4's in no result except one wall-clock flag; no verdict on the look yet; the priority solver experiment was tried by hand on 2026-12-11 ([`window/v6_5/priority_limits/README.md`](window/v6_5/priority_limits/README.md)) |
| [6.6](window/v6_6/README.md) | kit 6.1 | turning a contact off frees that same frame, contact keys are Hold keys, an open contact holds to the end of the animation, and the Soft limits dial (0 to 1, default 0.5, mouse wheel during a drag; a pulled thigh on Rigify with the other foot pinned: 500 mm behind the mouse before, 14 mm now); the soft-limits solve takes about 60 % of the earlier time | not ready as delivered (the wheel did nothing with a still mouse; ending a contact on the dog jumped the off frame 206 mm); ready for a hands-on with the review patch ([`window/v6_6/review/REVIEW.md`](window/v6_6/review/REVIEW.md)); open: dial sweeps can hop, about 45 ms per drag step on Rigify, Ctrl/Alt drags and the dog's hind legs do not use soft limits; holds that are still live (not baked) were missing in a background render of the biped (baked files matched plain Blender); tried by hand on 16 December 2026 and accepted, not yet on a production character |

### 3.3 Rig variety round (folder [`variety/`](variety/README.md))

Kit under test: v5.3, frozen, window call pattern. Instructions: [`BRIEF.md`](variety/BRIEF.md), [`REVIEWER.md`](variety/REVIEWER.md).

| Subject | Verdict of the review | Main finding |
|---|---|---|
| [tube](variety/tube/review/REVIEW.md) | ready with warnings on the tentacle with the reviewer's launch file; not ready on the snake, the Y without a map fix, or the tester's share map | stiff base and stick-straight last bones (bell bend) come from the mass springs; the window opens with the world rolled 87 degrees |
| [quadruped](variety/quadruped/review/REVIEW.md) | plain dog: hand over with warnings, the reviewer's automatic map instead of the hand map; Rigify dog: no | auto map: 17 pops (12 in reach) against 41 (29) for the hand map and 100 (38) for the old auto map on 13 tasks; the Rigify dog drift comes from one 0.5 Copy Transforms on `MCH-pivot` |
| [mixamo](variety/mixamo/review/REVIEW.md) | not on the tester's launch file; yes with warnings after two changes | tester's numbers reproduce (76 pops, 62 in reach, worst in-reach 54 mm); three of the tester's causes are wrong |
| [arp](variety/arp/review/REVIEW.md) | yes with warnings, longer warning list than the tester's | the waist never bends on a chest drag: a kit bug in the spine share rule, the same on Rigify |
| [cloudrig](variety/cloudrig/review/REVIEW.md) | hand over after three small fixes | a hand-made torso twist past about 26 degrees snaps the body at the first move (hand 180 to 200 mm off) with the delivered map |
| [rigcreator](variety/rigcreator/review/REVIEW.md) | yes with two warnings written into the launch notes | the stored add-on switch values would mean IK through the drivers; one hips-and-head-pinned trunk twist leaves every later drag starting with a jump of up to 147 mm |

### 3.4 Other studies

| Folder | Subject | Verdict |
|---|---|---|
| [`plain-chains/`](plain-chains/README.md) | can a rig with plain bones be drag-posed with nothing to set up (kit v3) | review: the headline "yes, with three failures" does not hold as stated; fit numbers need a change to the kit's write path; the body follows every hand drag; repeated drags do not return ([`review/REVIEW.md`](plain-chains/review/REVIEW.md), section 1) |
| [`pins/`](pins/README.md) | pins and locks anywhere on the body (kit v4.1, plain biped) | review: tester's numbers reproduce; best answer is hierarchy order plus soft mass springs; locks matter only in a solver where free parts trail ([`review/REVIEW.md`](pins/review/REVIEW.md), section 1). Basis of the v5 solver `puppet` |

### 3.5 Facts the rig description must carry

Collected from the "what the rig description must carry" sections of the six variety reviews ([`variety/*/review/REVIEW.md`](variety/README.md)) and the kit reviews. "Auto" = the later automatic map or the tool can find it; "told" = must be authored.

| Fact | Source | Auto or told |
|---|---|---|
| Root end, forward and up axes (assumed -Y and +Z) | quadruped, tube | told if the rig faces elsewhere |
| Joint list with deform bones, and the read bone where the deform bone carries only part of the twist (ARP `arm.l`, `thigh.l`; Rig Creator `rot_*`; CloudRig hips) | arp, rigcreator, cloudrig | partly auto (read bone: a DEF bone with Stretch-To or partial Copy Rotation plus a same-named bone at the same head) |
| Twist halves folded into their joint (`mesh_follow`) | cloudrig, quadruped | auto (geometric rule on the dog) |
| Which control writes which joint: FK controls, IK targets, poles, body control (moved, not turned), hips control | all | told |
| IK/FK switch property and its FK value, including a switch in an add-on property group; which state to write ("keep" for the stored state) | cloudrig, mixamo, rigcreator, arp | told; the tool finds which controls a constraint overrides at press |
| Hinge axes (auto from the rest bend of 3 degrees or more) and hinge end stops | quadruped | axes auto; end stops told (0 lets legs go straight) |
| Limits as authored defaults, never used to clamp a pose read from the rig (ankle 80 not 50; spine twist range, CloudRig spine2 about 1.0 rad) | arp, cloudrig | told |
| Spine facts: share group and what each spine joint twists (Rig Creator spine1 swing-only, spine2 half way) | rigcreator, arp | the kit cannot say them yet |
| Trunk stage groups for a chain; "the trunk is the root alone" for forks; twist allowance; which channels the animation keys | tube | partly auto |
| Pelvis orientation hold, trunk group stiffness, a minimum elbow or knee bend, which control is the IK target when a foot has a roll sub-control, whether FK controls can leave the hinge plane | mixamo | told, today kit constants |
| One deform root only; marker bones follow the trunk; default pins and part pins; size normalisation | quadruped, cloudrig | partly auto |
| The map's `solver.stiffness` table is not used by the `puppet` preset | mixamo | kit fact |

### 3.6 Decisions on behaviour

| Decision | Where it shows |
|---|---|
| Pins and locks hold only inside the tool; when the rig is changed from outside the plant is taken again | window v5.6, [`FIX_REPORT_V5_6.md`](window/v5_6/FIX_REPORT_V5_6.md) item 1 ("pins and locks only hold while the tool is used") |
| Soft limits: hard end stops whose bounds are widened to the press pose, so a hand-made pose outside the limits is left as it was and nothing snaps at press | kit v6 review verdict and patch (`LIMIT_MODE = "stops"`, map option `solver.limit_mode`, [`kit/v6/review/REVIEW.md`](kit/v6/review/REVIEW.md), "The fix"); kit v6.1 is the patch plus its own items ([`kit/v6_1/FIX_REPORT_V6_1.md`](kit/v6_1/FIX_REPORT_V6_1.md)) |
| Anchors over time live on one animation track: the rig's own action holds the contact keys and the in-betweens; no second action or pose store | window v5.9, [`FIX_REPORT_V5_9.md`](window/v5_9/FIX_REPORT_V5_9.md), "The model in 8 lines" |
| Bake one way: the tool's output is ordinary keys; v5.9 removes the Bake, Hold, Go back and Refresh buttons and chooses the method itself; "bake when leaving the tool" was removed in v5.8 | [`FIX_REPORT_V5_8.md`](window/v5_8/FIX_REPORT_V5_8.md) item 5, [`FIX_REPORT_V5_9.md`](window/v5_9/FIX_REPORT_V5_9.md) overview |
| IK first: a contact is held by the rig's own IK when the limb is in IK, then an IK holder for a 2 to 3 bone chain, then generated in-between keys | [`FIX_REPORT_V5_7.md`](window/v5_7/FIX_REPORT_V5_7.md) B3; [`FIX_REPORT_V5_8.md`](window/v5_8/FIX_REPORT_V5_8.md) item 3; `choose_method` in v5.9 |
| Carry default: Rigid (the FK behaviour Blender users expect); Hang is the first alternative | [`kit/v5_3/review/REVIEW.md`](kit/v5_3/review/REVIEW.md), Verdict |

### 3.7 Known open faults

| Fault | Source |
|---|---|
| Hand to the floor stays 111 mm short on Rigify; the cheap candidate costs pops on three rigs | [`kit/v6_1/FIX_REPORT_V6_1.md`](kit/v6_1/FIX_REPORT_V6_1.md), item 8 |
| Snake: bend miss 22.8 to 6.8 mm, 39 pops on the wide pull unchanged | same, item 9 |
| Chest pull with hips pinned: head travels 258 to 340 mm per 100 mm chest pull; pull straight back through the spine axis flips 744 to 944 mm | same, open questions 1 and 4 |
| Straight Rigify knee will not bend; out-of-reach route dependence; pin-capture offset on Rigify | [`kit/v5_3/review/REVIEW.md`](kit/v5_3/review/REVIEW.md), Verdict |
| Toggling a Rigify hips pin moves the body 19 to 24 mm once | [`kit/v5_2/FIX_REPORT_V5_2.md`](kit/v5_2/FIX_REPORT_V5_2.md), section 1 |
| Contacts: cache bends neighbouring animation (14 to 23 mm on the tentacle), 70 to 170 ms per frame on bipeds, drift 1 to 3 mm between whole frames, rig IK from an FK start and object-following contacts not built | [`window/v5_9/FIX_REPORT_V5_9.md`](window/v5_9/FIX_REPORT_V5_9.md) overview |
| Range-end pop in the hard scene (v5.8 hold) | [`window/v5_8/FIX_REPORT_V5_8.md`](window/v5_8/FIX_REPORT_V5_8.md) overview, "Not met" |
| Rig Creator: one hips-and-head-pinned twist breaks the following drags; Rigify dog drift through a Copy Transforms the map cannot express | [`variety/rigcreator/review/REVIEW.md`](variety/rigcreator/review/REVIEW.md), [`variety/quadruped/review/REVIEW.md`](variety/quadruped/review/REVIEW.md) |
| Window 5.7 to 6.6: drawing, sidebar layout, mouse events and timers tested with stand-ins only; seen in a real window only in the animator's hands-on tries (5.7, 5.9, 6.0, a first one with 6.1, a round trip with 6.2; 6.5 with the priority solver on 11 December 2026, much better and kept; 6.6 on 16 December 2026, accepted, wheel made stronger and able to reach 0) | the fix reports' "not tested" sections; for 6.0 also [`window/v6_0/review/REVIEW.md`](window/v6_0/review/REVIEW.md), "Not tested"; for 6.1 [`window/v6_1/README.md`](window/v6_1/README.md), section 3.10 |

### 3.8 Not archived

These reports were never written to disk. They are listed as not archived and are not reconstructed.

- Kit v5.1 fix report (its review is [`kit/v5_1/review/REVIEW.md`](kit/v5_1/review/REVIEW.md)).
- Window v5, v5.1, v5.2, v5.3, v5.4 fix reports.
- Tester reports of the variety subjects quadruped, mixamo, arp and cloudrig (the reviews quote the claims they checked).
- Independent reviews of window v5.8 and v5.9: none on disk. Kit v6.1 has no review of its own; the window v6.0 review measured it ([`window/v6_0/review/kit/KIT_RESULTS.md`](window/v6_0/review/kit/KIT_RESULTS.md)).

### 3.9 Where everything is

| Folder | Content |
|---|---|
| [`kit/`](kit/README.md) | kit versions 4, 4.1 (with four engine runs), 5, 5.1, 5.2, 5.3, 6, 6.1: code, reports, reviews, result tables |
| [`window/`](window/README.md) | window tool versions 5 to 6.6: window code, `TRY_ME.md`, fix reports, reviews, tests, launchers |
| [`face_bendy_probe/`](face_bendy_probe/README.md) | probe on a facial rig and on bendy bones with the window v6.6 tool: reviewed conclusions, corrected maps, launch files, scripts |
| [`variety/`](variety/README.md) | rig variety round: `BRIEF.md`, `REVIEWER.md`, six subjects |
| [`plain-chains/`](plain-chains/README.md) | plain-chain study |
| [`pins/`](pins/README.md) | pins and locks study |
| [`puppet-round/`](puppet-round/README.md) | earlier rounds (kit 1 to 3, first engine runs) |

All paths in the texts were made relative (placeholders such as `<work>`); see the README of each folder and [`EDITS_PUPPET_ROUNDS.md`](EDITS_PUPPET_ROUNDS.md). No Blender files, add-on code, logs or raw dumps are published; each folder's `NOT_INCLUDED.md` lists what was left out.
