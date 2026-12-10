# Review of v5.7 (Puppet Pose window edition): independent check

v5.7 adds two features to v5.6:
- **A:** mesh sections are picked under the mouse and can be dragged by the skin.
- **B:** pins over time: ranges, bake, added holders, rig IK and Auto.

I re-measured everything important with my own scripts, including cases the builder did not run.

## How I tested

- **Headless only.** Every run used `bforartists.exe -b --factory-startup -t 1` on a fresh copy of the rig in `review\tmp\<run>`, with its own settings folder (`scripts\rr.sh`, `scripts\go.sh`). The copies were removed afterwards.
- **Hard rules kept:**
  - no window was opened;
  - no process I did not start was touched;
  - no add-on was enabled and there were no git operations;
  - nothing was written outside `v5_7_window\review\`;
  - the variety folder was only read.
- **Code under test.** Every script points at `v5_7_window\code`, unless `CODE` is set to `review\code_patch\code` (the patch). Every json records its code folder.
- **Drags** use the window clock of `v5_3\review\scripts\rvw.py`:
  - a mouse event every 16.7 ms, 4 ms coalescing, an 8 ms timer, and settle / polish after 30 ms of quiet;
  - hand-like mouse paths: min-jerk speed, wobble, overshoot and a correction;
  - an emulated 3D view (`scripts\a_common.py`): pinhole camera, 50 mm lens, 1400 × 900 region, character at 75 % of the height;
  - the surface-drag target is computed as `PUPPET_OT_drag._process` does it: the mouse ray met with the plane through the touched point.
- **The work was split in three parts:** Feature A (`a_*` files), Feature B (`b_*`) and the regression sweep (`r_*`). Up to 3-4 runs ran in parallel, and other jobs were using the machine. **Millisecond numbers are indicative only.**
- **Kit check:** `code\puppet.py` (sha1 `ac71e0e2…`) and `code\solver\solve_puppet.py` (sha1 `bbef760b…`) are byte-identical to `v5_3\code` and to the patch folder.

**Where things are:**
- Scripts: `review\scripts`. `p_all.sh` runs the whole proof of the patch.
- Raw output: `review\out`. Patched runs are `pa_*`, `p_*`, `*_patch.json`, `out\b_patch`, `out\merged_patch` and `out\p_q5`.
- Logs: `review\logs`.
- Pictures: `review\pictures`.

**The patch:**
- `review\code_patch\code\` is the whole code folder.
- Diffs: `code_patch\puppet_v57.diff` (184 lines) and `code_patch\puppet_window.diff` (21 lines).
- It touches only `puppet_v57.py` and `puppet_window.py`.
- Every changed line is marked `# RV57 (finding …): why`.

## Verdict

| rig | as delivered | with `review\code_patch` |
|---|---|---|
| plain biped | **not ready** (A1, A2, B1, B2, B3) | **ready with warnings** |
| Rigify biped (`-Rig rigify`, ORG map) | **not ready** (A2, A4, B1, B2, B3, B5) | **ready with warnings** |
| variety rigs | **not ready on Mixamo** (A4); the other five **ready with warnings** | **ready with warnings** |

| feature | as delivered | with the patch |
|---|---|---|
| A1 picking and section highlight | ready with warnings (hidden meshes, cost) | ready with warnings (cost on heavy meshes) |
| A2 drag by the skin | **not ready** (A1, A4) | ready with warnings (pin slip, locked sections) |
| A3 Ctrl twist, trackball, mode switch | **not ready** (A2) | ready |
| A4 overlay drawing | ready (stand-ins only) | ready (stand-ins only) |
| B5 pin ranges | ready with warnings, **not ready after reopening a saved file** (B3) | ready with warnings (B8 hand-edit yank) |
| B6 bake and remove | **not ready** (B1, B2) | ready with warnings (B7, B11) |
| B7 added holders | ready with warnings on plain / tentacle; **not ready** with "Allow on generated rigs" (B6) | ready with warnings (they pop at the range end) |
| B8 rig IK on Rigify | **not ready** (B5) | ready with warnings |
| B9 Auto | ready with warnings | ready with warnings (recommendation R2) |

**Short answer:** v5.7 can go to animators on all three groups of rigs **only with the review patch applied**, and with the warnings below. As delivered, five things go wrong:
1. The headline action, pressing the front of the chest and pulling sideways, does not twist the plain biped.
2. Pressing Ctrl or R in the middle of a skin drag throws the body by up to 770 mm.
3. Grabbing the belly on Rigify or Mixamo throws the arms by up to 654 mm in one frame.
4. "Remove baked keys" leaves the pose up to 334 mm wrong.
5. Reopening a saved session loses its pin ranges.

Pictures:
- `pictures\a_chest_twist_by_skin_grab.png`: a chest skin grab, front and top views, before and after (plain as delivered, plain patched, Rigify).
- `pictures\b_holder_range_end_jump.png`: the foot over the frames with a holder at ramp 0 / 4 / 8, the bake, and the prototype.
- `pictures\b_bake_foot_path.png`: the foot path before and after a bake.

## Findings (most severe first)

Line numbers refer to `v5_7_window\code`.

### A2. MUST FIX (patched): changing the mode in the middle of a skin drag makes the body jump

Where: `puppet_v57.py:197-201` `SurfaceGrab.rebase`, `:210`, and `puppet_window.py:144`.

**Cause.** `rebase()` moves the held point to where the last target put it. It does not move the start of the mouse. In "auto" the held point lies on a sphere around the joint, while the mouse lies on the drag plane. So the first solve after the switch turns the section again, with no mouse travel at all.

**Measured** (`a_drag.py` case 3s): chest skin drag with the feet pinned, Ctrl / R pressed with the mouse still. Values are the one-frame jump of the largest joint.

| switch | plain | Rigify | with the patch |
|---|---|---|---|
| auto → twist | 0 (the press was a neck drag, A1) | 21.9 mm | 0.09 mm |
| auto → trackball | 0 (A1) | 190 mm | 0.09 mm |
| twist → auto | 169 mm | 74 mm | 0.0 mm |
| trackball → auto | 348 mm | **752-771 mm** | 0.0 mm |
| twist → trackball | 286 mm | 172 mm | 0.0 mm |

- Ctrl is read again at every mouse move (`puppet_window.py:565`), so an animator who lets go of Ctrl during a twist drag gets this jump.
- TRY_ME says the mode changes "without a jump". That is not true as delivered.

**Patch** (`RV57 finding A2`, 4 lines): `rebase()` also stores the offset between the mouse and the held point at the switch. `surface_drag_target()` measures the mouse from there. All 20 switch cases (plain and Rigify, mouse still and moving) now jump 0.0-0.09 mm, with 0 pops.

### A4. MUST FIX (stop-gap patch): grabbing the belly or lower back throws the arms on Rigify and Mixamo

**What happens.** A surface drag in auto or trackball mode on a lower spine section (a joint with a single child and the chest above it) makes the kit over-turn the chest. Example (`a_popdbg.py`): spine1 turns 7.5° while the chest turns 48° in one frame, and the arms ride the chest. Hand-like paths, hips pinned, 3 seeds × 80 / 150 mm × spine1 and spine2 (`a_spinepop.py`):

| rig | drags with a pop | worst one-frame hand move |
|---|---|---|
| Rigify | **10 of 12** | **654 mm** |
| Mixamo | **9 of 12** | **655 mm** |
| CloudRig | 2 of 6 | 85 mm |
| ARP | 1 of 6 | 53 mm |
| plain | 0 of 12 | none |

- Trackball mode on Rigify spine1: 3 of 6 drags pop by 638-658 mm.
- Ctrl (twist only): 1 pop of 133 mm in 24 drags.
- The regression sweep found the same thing on Mixamo spine2: 247-250 mm, 9 pops, repeated 3 times.
- The cause is in the kit (staged solver, frozen) and is triggered by the targets the window gives it.

**Stop-gap patch** (`RV57 finding A4`, `plan_surface` plus `_branch_below`): in auto / trackball mode such a section is dragged like the old dot of the joint above it. Ctrl twist is unchanged.
- Result: 0 pops in 60 drags on 5 rigs, and the hips pin moves ≤ 1.1 mm.
- The price: on Rigify and Mixamo, with the hips pinned, the belly then follows only 1-2.6 mm. That is the same as dragging those spine dots in v5.6 (`a_dotdrag.py`: 0.4-1.5 mm for an 80 mm drag).
- On plain the belly becomes a lean: the spine dots follow 24-65 mm.
- A real fix belongs in kit v6, where the grab point carries the upper body rigidly.

### A1. MUST FIX (patched): on the plain biped a press on the chest skin drags the neck

Where: `puppet_v57.py:183`.

The "child" shortcut (t > 0.8 along the bone, off-axis < 0.4 bone length) is meant for "near the far end of a limb bone". The plain chest bone (Spine2 → Neck) is 160 mm long, and most of its skin lies above the neck joint (t = 1.09, off-axis 58 mm).

**Pixel scan** (`a_pick.py`, every 8 px over the character, 4 views):

| rig | chest-section pixels that start a child drag instead of a turn |
|---|---|
| plain (Spine2) | **57 % / 80 % / 67 % / 29 %** (yaw 0 / 28 / 90 / 180) |
| Mixamo (spine3) | 50 % / 80 % / 55 % / 0 % |
| ARP (spine2) | 48 % at the side view |
| Rigify | 0 % |

- In the TRY_ME steps on the plain biped (a chest grab pulled 150 mm sideways, hips or feet pinned, two seeds), every press became a neck drag. The chest leaned 13-19°, the twist was 0.1°, and the head moved 21-30 mm relative to the chest.
- `pictures\a_chest_twist_by_skin_grab.png` shows it.

**Patch** (`RV57 finding A1`, 2 lines): no child shortcut at a branching joint (chest, hips).
- Chest share of child presses after the patch: 0 % on plain, Mixamo and Rigify (`a_pick_*_patch.json`).
- The same plain drag now turns the chest 34.8° (twist 10.9°), with the hands 0.0 mm relative to the chest and the hips / feet pins 0.0 mm.
- All non-chest cases are unchanged (identical numbers in `a_drag_*_pa_drag_*.json`).
- On plain the twist still sits in the chest alone: spine and spine1 stay at 0°, as the builder said.

### B1. MUST FIX (patched by the Feature B builder): "Remove baked keys" leaves the pose wrong, so a re-bake is not reproducible

Where: `puppet_v57.py:473-492` (`remove_baked`) and `:535-587` (`_bake`).

**Cause.** Controls that had no keys before the bake keep the baked value of the current frame once their curves are removed.

**Measured:**
- Remove pressed at frame 12 leaves every frame 156 mm away from the original pose. At frame 25 it is 334 mm away, the knee 217 mm.
- Bake 1 against bake 2 differs by 56 mm (plain) and 53 mm (Rigify).
- At frame 1, where the foot is already planted, the toe moves 48 mm.

**Patch:** `_bake` records the values from before the bake, and Remove puts them back.
- Remove now gives 0.0 mm at every frame.
- Re-bakes differ by 0.15 mm (`out\b_patch`, `out\merged_patch\b_idem_plain.json`).

### B2. MUST FIX (patched): Remove deletes the animator's own keys without a word

Where: `puppet_v57.py:483-488`.

- A key the animator inserts on a baked frame, or a baked key the animator edits, is deleted by Remove. Its type stays GENERATED.
- **Patch:** the baked value is stored, and a key whose value changed is kept. Result: 5 of 5 kept, and Remove is otherwise exact (0 curves differ).

### B3. MUST FIX (patched): reopening a saved session loses the pin ranges

Where: `puppet_window.py:253-261` (`Core.setup`).

- Setup saves an empty pin set over the file's ranges. The next pin switch with Auto key then deletes their Dope Sheet curves. This was shown in a new process on plain and Rigify.
- File > Revert in the same session works.
- **Patch:** the ranges are read at setup. Undo / redo in the ranges test gives 0 mismatches in 10 checks.

### B5. MUST FIX (patched): Rig IK checks only three frames of a range

Where: `puppet_v57.py:622`.

- A switch to FK on frames 9-11 inside the range 5-21 was missed. The foot slid 34-55 mm while the sidebar said "held".
- **Patch:** every frame is checked. The message now says "in FK at frame 9".

### B6. MUST FIX (patched): "Allow on generated rigs" breaks the Rigify leg

Where: `puppet_v57.py:690-696`.

- The IK constraint goes on the two DEF shin segments. The shin bends 40-52° in its middle, while the controls and ORG bones stay 301 mm away.
- **Patch:** generated rigs are always blocked. Remove the checkbox from the sidebar too (not done in the patch).

### B4. MUST FIX (patched as a message): a holder is reported as added when it cannot reach

- On the tentacle with the tip and t06 pinned, the tip ends 647 mm off.
- The chain is capped at 2 by the map's pin part (`chain_count :672-687`). The builder's report says "chain 12"; it is 2.
- **Patch:** `holder_miss()` plays the range once and writes "holder misses by 647 mm at frame 20 … bake it instead".

### A3. SHOULD FIX (patched): hidden or missing meshes

Where: `puppet_v57.py:49, :59, :63-78`.

| case | as delivered | with the patch |
|---|---|---|
| mesh hidden with the eye (H) | still picked on 100 % of the rays, and its sections are tinted over nothing; a press near a joint becomes a drag of an invisible section | no hits; falls back to the 90 px joint pick |
| mesh hidden with the monitor icon | `ValueError` from `BVHTree.FromObject` at **every** pick and draw; the window catches it, but the red "section highlight error" line stays for good | no hits, 0 errors |
| map names a missing mesh | `KeyError` everywhere, so the whole feature is off | the missing mesh is skipped |

**Patch** (`RV57 finding A3`): invisible or missing meshes are skipped. Rigify and plain pick numbers are otherwise identical.

### A5. WARN (kit limit, exposed by the skin drag): pinned joints slip during trunk, hip, locked and foot-twist skin drags

These are not window bugs, but animators will see them:

| case | pin slip at release |
|---|---|
| chest skin drag in auto, only the hips pinned (ARP / CloudRig / Mixamo / RigCreator) | hips **17-19 / 17 / 17 / 10 mm** |
| the same with Ctrl (twist) | 0-0.7 mm |
| the same with the feet pinned (plain / Rigify) | 0.0 mm |
| hips (root) skin drag sideways, feet pinned, auto | right foot **13.4 mm** (plain; 49 mm during the drag, 2 pops of 61-63 mm), 8.8 mm (Rigify) |
| the same with Ctrl | 1.5 mm |
| Rigify foot section, Ctrl twist, hips and the other foot pinned | **hips 57 mm** (plain 0.0) |
| upper arm skin drag with LOCK rotation on the shoulder joint, hips pinned | **hips 45 mm (plain), 49 mm (Rigify)**: the lock holds and the whole trunk turns 37° instead |
| plain chest turn (patched) with the right hand pinned | hand 27 mm at release, 59 mm during the drag (the arm cannot reach) |

**Random sessions** (regression tester):
- surface drags slip p95 0.5 mm (plain) and 20 mm (Rigify), worst 14.1 mm and 22.5 mm;
- joint drags slip 1.2 mm and 0.95 mm.
- The next press pulls a slipped timeless pin back in one frame (v5.6 finding 6, now larger).

**LOCK joint** on the dragged section: nothing moves (0.0°) and nothing is said.

**LOCK rotation** on the Rigify chest: the chest's local rotation changes 7-10° (the lock is not held). On plain it holds, and the parent turns instead.

**Recommendation (nice-to-fix):**
- When the section's joint carries LOCK rotation or LOCK joint, say "section locked" and do not start a turn (or drag the child dot).
- Do not put the moving lever pin on a child whose subtree holds an animator's pin.

### B8. MUST DECIDE (design, not patched): a hand edit of a joint that has a pin range is pulled back at the next press

Where: `puppet_window.py:399` (`if j is None or jn in self.tracks: continue`).

- Ranged pins are never re-planted. That is right for frame changes, which keep the plant: 0.0 mm.
- But a deliberate hand edit is yanked back in the first frame of the next drag.

| case | first-frame yank |
|---|---|
| thigh turned by hand inside the range | 160 mm (plain), 172 mm (Rigify) |
| random sessions | 48 mm (plain), 148-195 mm (Rigify) |
| random sessions, patched code | 167 mm (plain heavy run): same cause |

- A drag at a frame where the animation has slid the foot pulls it 130 mm. That part is intended.
- Joining two ranges by deleting the keys between them moves frames 1-10 to the other plant, 290 mm away, without a message.
- A frame-based "was it a hand edit" test is unsafe: an undo of a hand edit would move the plant for the whole range.
- **Suggestion:** show the gap. Draw a line from the joint to its held place when it exceeds 5 mm and say "foot_L held 160 mm away: P re-plants it from here". Until then, give the warning below.

### B7. MUST DECIDE (design): a range that ends in the middle of the motion pops

- Overlapping ranges: the left foot jumps 260.6 mm in one baked frame when its range ends at frame 16. The animation alone moves it 19 mm there.
- In a full-body action keyed at 1 / 20 / 40 with a pin on 15-25, the bake changes frames outside the range: up to 37 mm before and 190 mm after.
- Stepped (CONSTANT) keys: frames 26-39 hold the baked pose 238 mm off, and the baked keys are Bezier.
- Rig IK changes the pose up to 146 mm after its range.
- The builder's 11.5 mm is the best case: the pin ran until the motion stopped.
- **Needed:** a blend in / out of N frames (default about 4) and anchor keys at a−1 and b+1 that keep the animation outside the range, for bake, rig IK and holders.

### Holders: the range-end jump, explained (B7, measured clean)

- At the range end the IK influence drops, and the foot goes back to where its FK animation has it. The jump is 312.6 mm (plain) and 233 mm (tentacle) in one frame.
- The holder only adds an IK on the last two bones. The FK keys underneath never knew about the plant, so the jump equals how far the animation had slid by the last frame of the range.
- A 4-frame ramp spreads it to 62.5 / 46.6 mm per frame; an 8-frame ramp to 35 / 26 mm per frame. That is still a visible slide.
- In the range the rest of the chain follows the animation: the knee up to 150 mm (all joints 197 mm) from the puppet's own solve, growing from 0 at the range start; the tentacle 241 mm. No knee flips.
- **Prototype** (Feature B builder): key the FK controls at the range start and end from the puppet's solve, then add the holder.
  - end jump 11.7 / 9.5 mm (the animation's own step);
  - in-range difference 13 / 82 mm;
  - frames after the range equal the bake to within 0.3 mm;
  - keys written: 242, against 22 for bare holders and 1994 for a bake.

### A6. NICE TO FIX: cost on heavy meshes

`a_cost.py`: the plain mesh subdivided and applied (weights kept).

| vertices | first build | rebuild after a pose change (BVH alone) | section redraw per drag move | Blender's own evaluation |
|---|---|---|---|---|
| 666 | 1.7 ms | 0.26 ms (0.09) | 0.46 ms | 0.08 ms |
| 10.6k | 28 ms | 4.5 ms (2.8) | 5.7 ms | 0.55 ms |
| 42.5k | 110 ms | 18.6 ms (12.1) | **23 ms** (+8 ms solver step = 32 ms per move) | 1.9 ms |
| 170k | 472 ms | **101 ms** (75.6) | **123 ms** (137 ms per move) | 6.9 ms |

- The first hover after a pose change costs about the same as a rebuild (18 ms at 42k, 100 ms at 170k).
- The batch data is re-uploaded every redraw after a pose change: 2.3 MB per redraw at 42k, 9 MB at 170k.
- **Usable up to about 40k vertices.** At 40-100k drags become sluggish. Above 100k they are unusable with "Highlight sections" on.
- **Fix (nice-to-fix):**
  - do not build the BVH in the draw path (`SectionDraw.draw` → `refresh()` at `:102` rebuilds it every pose change; only a pick needs it);
  - cache the triangle indices per joint;
  - during a drag, draw only the dragged section;
  - skip drawing when Tint strength is 0 (it still builds and draws, with alpha 0).

### A7. OK: picking

`a_pick.py`: a pixel grid, an independent ray / triangle test, and barycentric weights from the evaluated mesh.

**Agreement with the truth, 4 views:**

| rig | agreement |
|---|---|
| plain | 96.9-97.9 % |
| Rigify | 95.2-96.5 % |
| quadruped | 95.2-98.2 % |
| tentacle | 99.5-99.9 % |
| Mixamo | 97.5 % |
| ARP | 96.8-97.8 % |
| CloudRig | 96.6-97.2 % |
| RigCreator | 96.2-97.3 % |

- Disagreements sit on borders (median weight margin 0.04-0.07).
- 2-15 rays per view pick a joint whose true weight is below 0.3.
- Pick time 0.01 ms (worst 1.8 ms).

**Scene variants on copies** (`a_pick_plain_*`, `a_pick_rigify_*`), all with no exception:
- Rigify twist bones: weights folded correctly, 0 % unmapped weight on every rig.
- Subdivision level 1 / 2: 97.9-99.4 %.
- Mirror modifier on a half mesh: 96.9 %.
- Mask modifier hiding the head: the rays pass through.
- Two meshes: the nearest hit wins.
- A prop parented to a bone (no weights): joint None, falls back to the joint pick.
- No mesh: no picks.
- A "jacket" mesh that is not in the map: rays go through it to the body (the jacket was the first surface on 1241 rays over two views), so the tint is drawn on the hidden body underneath. Warning.

### A8. OK: the joint pick radius of 18 px

`a_dots.py`, default full-body view:
- The nearest dot is typically 31-35 px away on the bipeds, 45 px on the quadruped and 101 px on the tentacle.
- 6-8 dot pairs on the bipeds are closer than 18 px: toes and toe ends (8.5-17.5 px), clavicles (12.9-13.4 px), Mixamo hand and hand tip (24 px).
- An 18 px radius is a 36 px target, the same size as a normal button. Nearest wins inside it, so hands, feet and tentacle joints stay easy to hit. At 150 % zoom only 0-6 pairs are closer than 36 px.
- The real change is behaviour: a press 18-90 px from a dot on the skin is now a section turn, not a joint drag. The hover tint shows which one will happen.
- Verdict: keep 18 px.

### A9. OK: small drags, press without move, Esc, undo, twist accuracy

**5 mm skin drags** (8 sections × 3 directions × 2 rigs):
- The section turns 0.2-2.3° (hand 6°).
- Far joints move in proportion to their distance from the pivot: a hips grab moves the head top 23-31 mm, ×5.
- The first frame is in the same proportion, so there is no jump. The worst first-frame overshoot is 6.3 mm on a hand tip, which settles at 2 mm (a drag along the view direction).

**Press without move and 1 px tremor**, with Auto key on: 0 channels changed, 0 keys.

**Esc** in all three modes: channels 0.0, joints 0.0 mm, pins equal.

**Undo and redo** of auto / twist skin drags: 0.0 exact.

**Ctrl twist reached exactly:**
- chest ±40° and 80° (Rigify 79.6°);
- forearm ±60°;
- head 40°;
- thigh 30°;
- hips 29.6-29.7°.

**Rigify chest pulled 150 mm with the hips pinned:** twist 39.9° (spine 19.9°), hands 0.0 mm relative to the chest, hips 2.2 mm. The builder had 19.8 mm.

**The builder's two alternatives for the chest** (`a_drag` case 2a):
- the v5.7 rotation target on the joint: twist all in one joint, hands rigid to the chest (0.0 mm);
- a drag of the lever child: barely shares the twist (0.1-1.2° per joint), and the dragged-side arm lags 44-184 mm (plain) and 6-10 mm (Rigify).
- I confirm the builder's choice. **Keep the rotation target** until kit v6 can spread the twist.

### A10. OK: drawing (stand-ins for gpu / blf / batch_for_shader)

`a_overlay.py` ran 26 cases per rig: idle, pins and locks, hover on a dot or a section, highlight off, tint 0, a joint drag, surface drags in the three modes, three forced errors, recovery, and a raising pick in the hover operator. The same was run on the patch and with no mesh.

- Nothing escaped.
- Texts were drawn every time: title, hint and the "skin drag: section of …, mode, turned N deg" line.
- Entries had the right colours: red / blue at alpha 0.18, hover 0.33-0.45, drag 0.51.
- The section handler always ends with depth mask True, blend NONE, depth LESS_EQUAL.
- One traceback for three errors, the red line, cleared on the next good draw.

**Read from the code** (stand-ins cannot catch these):
- **Batches:** all tinted sections are rebuilt on every pose change (5 per redraw during a drag, 0 without one). That is fine for small meshes; see A6.
- **Depth:** depth test LESS_EQUAL with depth writes off is right for a tint.
  - Restoring the depth mask to True leaves it on for other add-ons' POST_VIEW callbacks; Blender resets the state after its callbacks.
  - Nice-to-fix: restore `depth_mask False`, `depth_test NONE`.
- **The 2 mm normal offset is scaled by character size:** `max(1.5 mm, 0.0011 × height)`, so 1.9 mm at 1.75 m and 22 mm at 20 m.
  - Below 1.36 m the 1.5 mm floor takes over. On a 20 cm character that is like 13 mm on a human, a visible shell.
  - Nice-to-fix: drop the absolute floor.
- **Not testable headless:**
  - with GPU subdivision on (Blender's default) and a viewport Subdivision modifier (five of the eight test files carry one, switched off), Python sees the coarse cage. The tint would sit on the coarse mesh and partly sink into, or float off, the smooth surface;
  - `refresh()` calls `evaluated_depsgraph_get()` and builds a BVH inside a draw callback.

### B9. NICE TO FIX: "Bake when leaving the tool" (never run by the builder; run here)

Where: `puppet_window.py:1220-1226`.

- It ignores the hold method: it bakes even when the method is "Add holders", and bakes on top of holders.
- It bakes again on every leave, even when nothing changed: 2.0 s for 24 frames.
- It blocks 19-24 s for a 200-frame open-ended pin, with no progress shown.
- Each leave is its own undo step.
- Fix it, or hide the checkbox for the try-out.

### B10-B12. NICE TO FIX

- **B10:** sidebar lines are cut at 60 characters (`puppet_window.py:849`). The per-joint line loses the bone and the target, and the "holders added … Remove" hint loses 115 characters. Wrap them like the notes.
- **B11:** the bake never shows a failed solve. An extreme Euler thigh (143°) gave 173-180° Euler steps between baked keys: 575-818 mm of swing between frames, 0.04 mm on whole frames. On Rigify the bake failed outright (foot 970 mm off) and the message still said "baked". `pin_slip_mm` is computed but not shown: show it and warn.
- **B12:** `write_keys` raises on joint names with `"` or `\`, or longer than 52 characters. A toggle with Auto key on then throws. No shipped map is affected (longest 30 characters).
- **Smaller items:**
  - on a library override the holder message says "linked from a library";
  - a lock-only Hold leaves an empty "Puppet Holders" collection until Remove;
  - the hover on a joint dot tints that joint's section, although a dot drag turns the parent bone.

### What works in Feature B (measured by the Feature B builder)

- **Auto key:** on at 10, off at 21 gives the range 10-20 with keys (9,0) (10,1) (20,1) (21,0). On and off on the same frame leaves nothing.
- **Dope Sheet edits are read back:** moved keys give 6-24, a deleted closing key gives an open range, a second bar gives two ranges, and deleting the whole curve ends the range.
- **Bake:**
  - slide 0.012-0.021 mm, and all 2640 / 2160 keys are GENERATED;
  - Remove exact, after the patch;
  - undo / redo exact;
  - playback with the tool unregistered and its properties removed differs by 0.0 mm;
  - loc + rot pin 0.0°;
  - realistic Euler and quaternion legs ≤ 6° per key (0.1-1.6 mm).
- **Holders:**
  - slide 0.03-0.05 mm;
  - Copy Rotation 0.0° (31.5° without it), also with the armature turned 90° and moved;
  - Remove leaves no constraint, curve, driver, object, collection or orphan action;
  - a saved file plays in a new process without the tool at 0.0 mm;
  - an override armature blocks holders, and Auto bakes there (0.014 mm).
- **Rig IK on Rigify:**
  - leg 0.07 mm, arm 0.0 mm;
  - with a keyed pole the knee follows the pole (91 mm);
  - Remove exact;
  - the FK message is correct;
  - IK stretch is the rig's own: the leg gets 24.6 % longer when the body rises 250 mm. There is no warning.
- **Auto never adds holders silently.** They are added only by the Hold button, and the operator report lists them (but see B10).

### Regression against v5.6 (regression tester, re-run on the patch by me)

**tests_headless.py:** exit 0 on both rigs, delivered and patched. The leaf comparer (`scripts\r_cmp_hl.py`, tolerance 1e-4) gives:

| comparison | plain | Rigify |
|---|---|---|
| v5.7 vs v5.6 | 76 of 951 differ | 60 of 985 differ |
| v5.6 vs v5.6 (noise baseline) | 56 | 30 |
| patch vs v5.7 (`out\p_cmp_hl_*.json`) | 90 | 58 |

All differences sit in the timing tests (flick, release-early, erratic, carry) or are ≤ 0.02 mm. **No structural regression.**

**Launch files**, all six (`r_q5l.py`, patched in `out\p_q5`):
- prepare OK;
- joint drag 67-80 mm, the same as v5.6;
- Ctrl+Z exact;
- the object-move re-plant works;
- one surface drag each, with 0 exceptions and a press with no travel moving 0.0 mm.

As delivered there were 9 pops on Mixamo (trunk), and the pinned root slipped 9.7 mm on RigCreator (trunk) and 31 mm on the quadruped (a shin.L drag with the 8 default pins). Patched: 0 pops on all six; the RigCreator trunk slip stays 9.7 mm (kit, W1); the quadruped shin case was not re-run.

**Random undo / redo with surface drags, range toggles and edits, bake, remove and hold:**

| run | checks | mismatches |
|---|---|---|
| delivered, 20 × 30 ops (plain / Rigify) | 113 / 108 | 2 / 3 |
| delivered, bake-heavy 10 × 30 | 79 / 79 | 0 / 0 |
| patched, 20 × 30 | 113 / 108 | 2 / 3 |
| patched, bake-heavy | 78 / 77 | 1 / 1 |

- Every mismatch is an undo that lands on an unkeyed edit of an animated channel after a frame change. Plain Blender without the tool does the same (`r_undo_frame.py`).
- Pins, ranges, curves, holders and properties matched in every check.

**Six blind joint drags (set V), v5.6 against v5.7:**

| | step ms med / max | slip worst | first frame | miss median | unfollowed |
|---|---|---|---|---|---|
| plain v5.6 | 9.0 / 42.5 | 1.56 mm | 0.28 mm | 3.63 mm | 0 |
| plain v5.7 | 8.8 / 31.7 | 1.54 mm | 0.28 mm | 3.64 mm | 0 |
| Rigify v5.6 | 10.7 / 70.4 | 0.94 mm | 0.29 mm | 12.3 mm | 0 |
| Rigify v5.7 | 10.8 / 74.0 | 0.94 mm | 0.29 mm | 13.2 mm | 0 |

Only Rigify V4 differs, by 4-12 mm, and repeat runs show the same spread in both versions (timing).

**Launcher:** `-DryRun` returns at `launch_user_window.ps1:58`, before any write. It printed v5_7 paths for plain, Rigify, the tentacle and ARP. Nothing outside `review` changed, and the PIDs were the same.

## Must-fix vs nice-to-fix

**Apply before hand-over:** `review\code_patch` (the diffs `puppet_v57.diff` and `puppet_window.diff`). It fixes:
- A2: mode switch jump;
- A1: plain chest press;
- A4: lower spine throws (stop-gap);
- A3: hidden / missing meshes;
- B1: Remove leaves the pose wrong;
- B2: Remove deletes the animator's keys;
- B3: ranges lost on reopen;
- B4: holder miss message;
- B5: rig IK every frame;
- B6: generated rigs blocked.

It is proven by `scripts\p_all.sh` and the Feature B proof runs (`out\b_patch`, `out\merged_patch`).

**Also before hand-over (one line each, not in the patch):**
- hide "Allow on generated rigs" (it does nothing after B6);
- hide "Bake when leaving the tool" (B9).

**Must decide (design):**
- B8: the hand-edit yank of ranged pins;
- B7: the blend in / out and anchor keys at range ends;
- R2: the Auto order (below).

**Nice-to-fix:**
- A5: "section locked" message, and no lever pin on a pinned subtree;
- A6: cost;
- A10: depth mask restore and the absolute offset floor;
- B9, B10, B11, B12, and the smaller items.

## Recommendations on the open design choices

- **R1. Chest: keep the rotation target on the joint** (A9). The child-drag alternative leaves an arm 44-860 mm behind and shares almost no twist. Spreading the twist over the spine is kit v6's job (the grab point).
- **R2. Auto on plain rigs should not offer bare holders by default.** The numbers:
  - bare holders pop 312 mm (plain) and 233 mm (tentacle) at the range end, or a 62 mm per frame slide with a 4-frame ramp;
  - their knee is up to 150 mm away from the puppet's solve;
  - the reviewer prototype (FK keyed at the range ends from the solve, plus the holder) ends at the animation's own step (11.7 / 9.5 mm), stays within 13 / 82 mm in the range, and writes 242 keys against 1994 for a bake.
  - So the order should be: rig IK, then the prototype ("holder with end keys"), then bake. That keeps baking the last resort, as the user asked.
  - Until the prototype is in, Auto should show the computed end jump (the patch's `holder_miss` loop can measure it) and propose the bake when it exceeds about 20 mm.
- **R3. Range ends:** add a blend in / out (default 4 frames) and anchor keys at a−1 and b+1 for bake, rig IK and holders (B7).
- **R4. Pick radius:** keep 18 px (A8).
- **R5. Heavy meshes:** above about 40k vertices, switch "Highlight sections" off by default, or apply the A6 fixes.

## Warnings for the animators (with the patch applied)

- **W1:** with only the hips pinned, a chest skin drag can move the hips 10-19 mm on ARP, CloudRig, Mixamo and RigCreator. Pin the feet too, or hold Ctrl for a clean twist (≤ 0.7 mm).
- **W2:** pulling the hips (pelvis skin) sideways with the feet pinned can slide a foot 9-13 mm and throw a hand once. Hold Ctrl to turn the pelvis.
- **W3:** a skin drag on a section whose joint has LOCK rotation turns the body above it instead, and can move pinned hips 45-49 mm. LOCK joint makes the section not move at all.
- **W4:** on Rigify and Mixamo the belly and lower back hardly follow a skin drag. Hold Ctrl to twist them, or grab the chest.
- **W5:** on Rigify, a Ctrl twist of the foot can move pinned hips about 57 mm. Use O (pin rotation) on the foot instead.
- **W6:** after you move a joint that has a pin range by hand, the next drag pulls it back to its plant (up to 195 mm). To move the plant, switch the pin off and on again at that frame with Auto key on. That starts a new range there.
- **W7:** a pin range that ends while the body still moves gives a jump at the end:
  - holders: up to 312 mm in one frame; set Release ramp to 4-8 to spread it;
  - bake: 19-260 mm.
  End ranges where the motion pauses, or bake and check the end frames.
- **W8:** holders hold the foot, but the knee and hips follow the original animation (up to 150-200 mm from the puppet's pose). Bake if the rest of the leg matters.
- **W9:** Rig IK keeps the rig's own IK stretch: the leg can grow about 25 % when the body rises.
- **W10:** heavy characters (over about 40k vertices) drag slowly with "Highlight sections" on. Switch it off.
- **W11:** clothing meshes that are not in the map are not picked: the tint is drawn on the body under them.
- **W12:** the v5.6 warnings still apply: pin Rigify IK feet with P and O, and do not twist the Rigify chest past about 30° by hand.

## Not tested

- **Anything in a real window:**
  - the GPU drawing of the tint and the depth offset;
  - GPU subdivision with a viewport Subdivision modifier;
  - the sidebar layout and its clicks;
  - mouse, keyboard (Ctrl / R events) and timer rates;
  - the real launcher start (dry run only).
- **Surface drags:**
  - in twist and trackball mode on the quadruped and the tentacle, beyond `a_var.py`;
  - surface drags in the random sessions on the variety rigs and on Rigify IK legs.
- **Feature B (the Feature B builder's list):**
  - a pole control under the holder method;
  - the holder prototype on an action with its own leg keys;
  - the arm IK switch;
  - holders on the variety bipeds;
  - a linked (not overridden) armature;
  - NLA or action switching.
  The bake operator's undo was checked through `bake_pins` plus `ed.undo_push`, because `ed.undo` fails its poll after an operator call headless.
- A rotated or scaled armature object for the section pick. Holders were checked with it.
