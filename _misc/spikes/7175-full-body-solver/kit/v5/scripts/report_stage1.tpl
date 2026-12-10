## 3. Stage 1 in detail: the write-back

Code: `code_stage1\puppet.py` (`Rig.write`, `Rig.capture_base`, `Rig.replace_info`, `Rig.settle`, `Rig._set_basis`, `Rig.key_controls`, `DragSession.release`, `Rig.plan`), `code_stage1\rig_tests.py`, `code_stage1\check_map.py`. The solver files (`solver\solve_gen.py`, `solver\skel_gen.py`) are byte for byte the v3 files (`diff -rq` against the v3 and 4.1 solver folders is silent; `FREEZE.txt` has 23 lines, all OK). Every number in this section ran on the stage 1 code (result files record `puppet.py` sha256 a1fee34829fbd1db). "v3 / 4.1 / v5" means the frozen v3 kit, the frozen 4.1 kit and v5 stage 1, on the same start and the same test script.

### 3.1 (a) A control a constraint overrides is not written

What 4.1 did: `Rig.write` took the constraint effect from the last update at every move (`_constraint_effect`, called at every write). For a control that a Copy Transforms constraint fully replaces, that effect absorbs the basis written on the previous move, so the change since press was counted again at every move and a gain above 1 grew it (CloudRig `FK-Spine`, `FK-Chest`, gain 2, stored IK spine state).

What v5 does:

- `Rig.replace_info(c)` finds which channels of control `c` a constraint replaces and how much, from the constraint's type, mix mode, axes and influence, not from names. Types: Copy Transforms (mix mode Replace), Copy Rotation (Replace, all three axes), Copy Location (no offset, all three axes), Track To, Damped Track, Locked Track, Stretch To, IK. The influences of several constraints combine as 1 - product(1 - influence).
- At press (`capture_base`) the replacement is stored for every control the session writes. A control that is fully replaced (influence 0.999 or more) in a channel the item writes is skipped in `write` (no write, no key); its evaluated matrix is what its children follow. It is listed in `fit()["overridden"]` and in the release result (`session.overridden`).
- A partly replaced control gets its constraint effect once, at press, not after every update. The gain is applied to the change since press (this was already so since v4).

{{T:cloud}}

Files: `results\cloudrig\<test>_<v3|v4_1|v5>_<T|LIKOR>b.json` (tests regress, moves, hidden, anim, switch, k180; `moves_*_Tm.json` is the first run of the move split), summary `results\SUMMARY_CLOUDRIG_STAGE1.json`. The harness is the CloudRig review's own `rv.py`, copied as `scripts\rv_cloud.py` (it takes the code folder as an argument), on a byte copy of `cloudrig__biped_light.blend` (sha256 0455dcb3a8466322...).

Reading the table:

- The same 107 mm hand drag, split into 1, 2, 5, 10, 20, 40 moves, gives the same miss for every split in v3 (7.87 mm) and in v5 (6.68 mm). In 4.1 it was between 21.69 and 208.45 mm. The 1.2 mm between v3 and v5 is the spine the tool no longer writes in the stored IK state (the IK spine decides there).
- For the overridden controls with influence 1 the hidden basis turn after a drag was up to {{n:hidden_full_v3}} / {{n:hidden_full_v41}} / {{n:hidden_full_v5}} deg (v3 / 4.1 / v5; 160 control writes in 192 drags; `results\cloudrig\regress_*_Tb.json`, key `overridden_written`). With influence below 1 (switch in between) v5 still writes the control: up to {{n:hidden_part_v5}} deg (v3 {{n:hidden_part_v3}}).
- Switching the spine to FK after a drag in the IK state: the chest turn is 0.0 deg in v5 on four of five starts and 6.9 deg on the in-between start (`mid05_both`, partial influence), against up to 155.5 deg (v3) and 177.3 deg (4.1).
- Map T cannot write the IK spine at all. The overridden controls are now reported, not written, and the animator's IK spine is not touched. The 45.5 mm worst miss in v5 is the IK hand target that is out of reach after a body turn (documented, not fixed).
- Map LIKOR: v5 equals 4.1 except four rows at the in-between switch value 0.5 (`mid05_rest`), where v5 is up to 1.6 mm worse (section 7).
- Rows of the 192 where v5 is worse than v3 by more than 0.5 mm: map T {{n:T_worse_v3}} (largest {{n:T_worse_v3_max}} mm), map LIKOR {{n:L_worse_v3}} (largest {{n:L_worse_v3_max}} mm). Better than v3 by more than 0.5 mm: map T {{n:T_better_v3}}, map LIKOR {{n:L_better_v3}}. Against 4.1: map T worse 0, better {{n:T_better_41}}; map LIKOR worse {{n:L_worse_41}}, better 0.

The kit's `check` now warns about this (item e): `results\cloudT_v5_check\check_map.json` lists `FK-Chest` and `FK-Spine` as overridden in the stored state; 4.1's check said nothing about it (`results\cloudT_v4_1_check\`).

### 3.2 (b) Quaternion keys

Change (`Rig._set_basis`): the stored length is kept whenever it is above 1e-6 (4.1: only between 0.2 and 5). The body control (`translate` item) and the poles are never written in the rotation channel (`write` passes `rot=False` to `_set_basis`; before, their rotation was renormalised and written on every move). A control written by rotation keeps its location channel untouched (`loc=False`).

Test: `rig_tests.py quatkeys` (new): a written quaternion control keyed 0 and D degrees at frames 1 and 21, every other written control keyed too (so no new curve is made), a real hand drag at frame 11 (also 8 and 14), the tool's key step; then every frame 1..21 is compared with a careful hand key (the tool's rotation with the length the curve had and the sign nearest to the curve, keyed by plain `keyframe_insert`). The keys are built from the four quaternion numbers (cos(D/2), sin(D/2) * axis). The 4.1 tests built them with `mathutils.Quaternion(axis, angle)`, so no key was really past 180 degrees; the V5 `touchkeys` result files record `key_check` (the stored w at the five keys is 1.0, 0.5, -0.5, -1.0, -0.5: the keys 240, 360 and 480 degrees really are past 180 degrees).

{{T:quatkeys}}

Files: `results\{v3,v4_1,v5}_rig_quatkeys\` (Rigify), `results\rc_{v3,v4_1,v5}_q\` and `results\rcbody_{v3,v4_1,v5}_q\` (Rig Creator light biped, map `spine1`, arm control and body control), `results\{v4_1,v5}_rig_quatkeys_body\` (Rigify body control). Rig Creator was run headless on the maintainer's split file; its add-on was never loaded.

What does not work: a curve that turns exactly 360 degrees between two keys has length 0 in the middle. No key can keep that length. The tool writes length 1 there, and the curve changes ({{n:rc360}} mm on the Rig Creator arm control with the keys 0 and 360). The body control passes that case because its rotation is never written. This is the same limit the Rig Creator review named.

### 3.3 (c) A press below the threshold writes and keys nothing; keys only for real changes

Changes: `DragSession.release` calls `Rig.settle` after the fit. `settle` puts back every written channel whose change since press is below `KEY_TOL_MM` (0.005 mm, location) and `KEY_TOL_DEG` (0.002 deg, rotation, measured from the vector part of the difference quaternion: the `acos` of w that I used first loses everything below 0.03 deg in single precision), and puts back everything when the dragged joint's target travel is below `TOUCH_MM` (0.005 mm). The controls it keeps are the ones the key step keys (`pending_key_filter`).

{{T:smalldrag}}

Files: `results\{v3,v4_1,v5}_rig_smalldrag\smalldrag_smalldrag.json` (Rigify), `results\mx_{v4_1,v5}_smalldrag\` (Mixamo), `results\rcA_v5_smalldrag\` (Rig Creator). "Controls changed" is the number of controls whose channels differ from before the drag, measured before the key step; "keys added" is measured after the key step.

- A press that moves 0.001 mm: v3 changed and keyed every control, 4.1 keyed 10 keys on one start (the sub-threshold pole of the Mixamo review is the same kind of failure), v5 writes nothing on all six drags. Mixamo and Rig Creator: 0 controls and 0 keys for 0 and 0.001 mm.
- A real drag of 0.1 mm still changes {{n:sd01_v5}} controls (median; 4.1: {{n:sd01_41}}; maximum {{n:sd01_v5_max}} against {{n:sd01_41_max}}). The tolerance fixes the sub-threshold press and trims the maximum, but a 0.1 mm drag of the hand still moves the spine controls by more than 0.002 degrees. This part of (c) is only partly met.
- A normal drag (about 107 mm): median {{n:sdn_v5}} controls against {{n:sdn_41}} in 4.1.
- Cost: restoring a sub-tolerance change moves the rig by at most the tolerance times the lever. In the 686 pinned-test rows the pinned feet moved at most {{n:pin_inc}} mm more than in 4.1 (`results\SUMMARY_STAGE1.json`, `pinned_rigify`); no row was worse than 0.05 mm in the target miss or the pinned move.

### 3.4 (d) Dragging a control that has no animation yet

What the kit did (v3, 4.1): the key step gave a written control with no curve one key at the drag frame. A curve with one key holds that value on every frame, so the limb stayed in the dragged pose on all frames while other parts were animated (the CloudRig review measured 75 to 98 mm; this is also what Blender's own auto key does).

What v5 does (`Rig.key_controls`, `NEW_CURVES = "bracket"`; `PUPPET_NEW_CURVES=single` gives the old behaviour): when the action already has curves and the control has none, the press value is keyed first at the key frame before and the key frame after the drag frame (nearest existing keys of any curve), then the new key. The new pose lives between those keys; outside them nothing changes. With no animation at all nothing is added (a single key, as Blender does).

{{T:newcurve}}

Files: `results\{v3,v4_1,v5}_rig_newcurve\`. Test `newcurve`: keys on three body controls at frames 1, 11, 21, a hand drag of 0.06 H at frame 11. Cost: the key step adds the bracket keys (2 more keys per curve: 414 keys against 158). The `dragkeys` test shows the same effect: the largest change outside the neighbouring keys fell from {{n:dk_41}} mm (4.1) to {{n:dk_v5}} mm; the rows that remain are quaternion and axis-angle keys past 180 degrees with Bezier interpolation, where Blender's auto handles of the neighbouring keys move when the key at the drag frame changes (linear rows are 0; the CloudRig review found the same).

### 3.5 (e) The kit's own tests

- `pick_control` (`rig_tests.py`): a control of whatever rotation mode the rig has; when the rig has no Euler control (or no quaternion control) the first written control with a free axis is switched in memory (`restore_rotmodes` puts it back). The frozen 4.1 `rig_tests.py touchkeys` crashed with `StopIteration` on all four other rigs (`results\oldtest_{rc,mx,arp,cloud}_touchkeys`, exit 1, `logs\oldtest_*.log`); the V5 test runs on all five:

{{T:touchkeys}}

  The "worst mesh" of v3 is the old spin (keys past 180 degrees are now really tested). 4.1 and v5 are 0.0 on every rig: a touch changes nothing at any frame.
- Quaternion test keys past 180 degrees are built from the four numbers (`quat_turn`) and checked (`key_check` in `touchkeys`, see 3.2).
- `check_map.py`: (1) tests the map in every state of every switch it names (`switch_states`: the stored state, all FK, all IK, each switch at each of its two values; per state the overridden controls and the FK/IK fit as found); (2) warns when a mapped control is overridden in the rig's stored state (`warnings`, `overridden_in_stored_state`); (3) for a single-control row where one control turns several joints it writes a note (`control_also_turns`) and no problem; (4) `setprop` now tags the object so that switch drivers re-run (the CloudRig review's trap).

{{T:check}}

The stage 1 `check` repeated the same FK-fit problem in every switch state (13 problems on map T, a defect of the stage 1 code that I found while writing this report); the final code lists a state only when its fit is clearly worse than the FK fit already reported (6 problems on map T: the 5 of 4.1 plus one new, the spine in its IK state, where the fit is 118.2 mm off at `head_end` because map T cannot write the IK spine; the three spine rows on map T are still reported as problems, as in 4.1, because the single-control test did not find other joints the control turns there; on LIKOR one such row became a note). The stage 1 results above are from the stage 1 code; the final-code checks are `resultsinalT_check`, `finalLIKOR_check`, `finalrigify_check`.

### 3.6 (f) A root bone that is both the rotating joint and the translate control

Change: map field `translate.rotates` (`Rig.plan` writes one item of kind `ik_target`, which sets rotation and location together; a second entry in `fk` for the same control is skipped in the final code; `step` and `fit` skip the anchor residual for it). Test: `scripts\f_root.py` on the plain biped A (auto map, root bone turned 30 degrees and moved 20 mm, then a touch and a 150 mm hand drag):

{{T:f_root}}

Files: `results\f_root\{v3_A,v4_1_A,v4_1_B,v5_C}.json` (A = root in `fk` and as `translate`; B = the plain-chain workaround class; C = `rotates`). What this shows, as it is: the v3 two-entry form throws the root rotation away (hand miss 67.3 mm on the touch). The 4.1 two-entry form already works (the same numbers as the workaround class and as `rotates`) because v4 made the translate item keep the rotation. So on 4.1 the format limit was already gone for this subject; v5 makes it explicit (one item, no reliance on the order of two items, and `check` and the tests count the control as an FK control). The workaround class `PlainRig` is not needed. One more workaround stays in the plain-chain test, a size formula that needs a standing character: the final code adds an optional `size.scale_m` (stage 2 code; the f_root test of the stage 1 code still uses a small subclass for it).

### 3.7 (g) Documented, not fixed

Written into `MAP_GUIDE.md` item 15 and `TEST_INSTRUCTIONS.md`. Numbers from the reviews, not re-measured here, except where a result file is named: reads clamped by the puppet's limits and copied joint limits (Rigify knee keyed 200 degrees: hips drag misses 372.7 mm; the same maximum pinned move, 372.7 mm, is in the pinned-test rows of v3, 4.1 and v5, `results\SUMMARY_STAGE1.json`, `pinned_rigify.worst_pinned_move`); an IK target beyond reach (CloudRig: the worst pinned move in the regress rows is 88.2 mm in v3, 4.1 and v5); an in-between IK/FK switch value (CloudRig `mid05` rows: 6.9 deg hidden turn in v5); flips (Mixamo review: 74.8 mm hand miss, 124.5 mm pinned foot); the body turned within 8 degrees of 180 (Rig Creator review: hand misses up to 186 mm). None changed.

### 3.8 The whole-kit regression on Rigify: did anything else move?

`results\KIT_COMPARE_v4_1_v5.json` compares every result number of the kit tests (touch with 343 starts, pinned with 686 rows, keep, memory, touchkeys, dragkeys, repeat, fit, hold, roundtrip) between 4.1 and v5 stage 1 on the same rig, map and test script, timings ignored:

{{T:kit_41_v5}}

How to read it: `touch` differs in 10 numbers, all the 0.001 mm that 4.1 left on a rest start and v5 puts back (now 0.0). `pinned` differs in {{n:kc_pinned}} numbers; the largest increase of a pinned move is {{n:pin_inc}} mm (the settle step, section 3.3). `keep` differs in 2 numbers (3.7845 and 3.7817 mm at one pinned limb joint). `dragkeys` differs where the new-curve fix changed the result (section 3.4). `memory`, `touchkeys`, `repeat`, `fit`, `hold`, `roundtrip`: 0 numbers differ. The new tests (`quatkeys`, `smalldrag`, `newcurve`) differ on purpose. Against v3 (`results\KIT_COMPARE_v3_v5.json`) most numbers differ, as in the 4.1 report (the v3 write-back defects).
