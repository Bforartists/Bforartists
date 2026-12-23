# #7179: IK/FK switching, closing record of this round

## 🧭 In one paragraph

The question: can the Rig buttons switch IK and FK without the pose jumping, inside an animation, also on rigs that Bforartists did not build? **Yes, within limits.** A guesser reads a rig made elsewhere and, after you confirm, the switch works on it. On 31 rigs from five engines it offered 64 of 92 limb rows. 48 snap to within 0.05 mm, 16 (all Rigify) are 7 to 29 mm off, 28 are refused with a sentence. A keyed switch leaves every frame before the switch as it was (at most 0.0001 mm) and the saved file plays the same in plain Blender with auto-run off (0.0 mm). This is a research prototype, not part of Bforartists, only ever run without a window, on Bforartists 5.3.0 (Blender 5.4.0 Alpha core). **Nothing was seen in a window.**

## 🧑‍🎨 For the artist

### Why

Switching IK/FK or the hand's parent in the middle of a shot used to move frames you had already animated, by up to 64 cm on the test arm. On rigs made elsewhere the buttons did nothing at all.

### What works on rigs made elsewhere 🦵

"Set Up IK/FK" in the Rig sidebar tab: **Guess**, check the rows, **Confirm**. Guess changes nothing in your file, with Auto Key on or off.

| Engine | ✅ works | ⚠️ offered, a bit off | 🚫 refused | What you get, and why |
|---|---|---|---|---|
| Auto-Rig Pro | 16 | 0 | 4 | Arms and two-bone legs work. Dog legs are refused: a third leg bone swings in IK and has no FK control |
| CloudRig | 20 | 0 | 0 | Arms and legs work, dog legs too |
| Mixamo | 12 | 0 | 0 | Arms and legs work |
| Rigify | 0 | 16 | 4 | IK to FK is exact. FK to IK jumps 7 to 29 mm (up to 41 mm on other creatures), because Rigify's IK bones stretch a little and no slider on the rig removes it. Dog back legs and the digitigrade leg are refused |
| Rig Creator | 0 | 0 | 20 | Its switches need its own add-on running, or the limb has IK only |
| **All, 31 rigs** | **48** | **16** | **28** | No wrong control on these 31 rigs. Hand-built traps did fool it (see limits) |

"Works" is measured at poses the limb can hold in both IK and FK.

### What the keyed switch does at frame F

```
frame:        ...   F-2    F-1  |  F      F+1 ...        N (next switch key)
switch        ---- old ----old--|  new ---- new ----     whatever you keyed there
old controls  ---- your keys, never touched ----------------------------------
new controls  -(not seen)---hold|  SNAP ---- your keys, or a hold --- as before
what you see  == as before == = |  same pose as before, now driven by the new controls
```

- 🔒 F-1 and everything before looks exactly as before. 🎯 F shows the same pose with the other controls.
- 🔑 The switch gets a constant key on F-1 and on F. Only the controls you switch **to** get keys.
- 🧍 After the switch the limb holds still until you key it, or eases towards keys the new controls already have.
- 🧱 From the next switch key on, nothing changes.
- 🌍 Parent switch: your later hand keys are rewritten so the hand stays in place **on those keys**. In-betweens follow the new parent. "Convert later keys" turns this off.
- ↩️ One undo step. With Auto Key off nothing is keyed; on an animated rig you are warned the change is lost on the next frame.

### The two snap buttons

"Snap FK to IK" does nothing while the limb is already in FK. "Snap IK to FK" does nothing while it is already in IK. Both say so. They key only the current frame: use **Switch** inside an animation.

### When a limb cannot be switched

While setting up:

- "The left arm has IK, but no switch between IK and FK was found, so there is nothing to switch."
- "The switch of the left arm lives in settings of an add-on that is not running, so this rig has nothing to switch here."
- "The controls of the right leg were found, but a test snap misses by 59% of its length. It is not offered."
- "This rig has no IK at all, only direct (FK) controls, so there is nothing to switch."
- "Bones were renamed or removed since the guess. Please guess again"

While switching (all start with "Nothing changed:" and leave the file alone):

- the limb is half IK, half FK, so no pose matches it (the panel then offers "Switch to FK anyway" / "Switch to IK anyway");
- another object plays the same animation; a driver controls a channel; a curve is locked, muted, has a modifier or extrapolates linearly;
- NLA tweak mode, a strip on the same channels, an unsupported NLA blend mode, action influence below 1, a linked action;
- the current frame or a key sits between two frames; Time Stretching is on.

### Limits you will meet

- 🔄 **Forearm twist:** IK cannot hold it. The joints land, the skin turns (test arm: 22° of twist and 26° of sideways bend not carried; extreme twist on other rigs: 21 to 240 mm on the skin). The switch warns and goes on.
- 📐 **Elbow or knee bent backwards, or dead straight:** the limb can flip. The elbow of the test arm cannot straighten past its rest bend of 6° in IK.
- 🌗 **Half IK, half FK:** cannot be kept exactly. Refused unless you ask for the jump.
- 🔑 **Switch keyed with every pose:** the next switch key ends the new mode (hand jump of 530 mm in one test). That follows the rule, but surprises.
- 🚶 **Cycles modifier on a curve:** refused. Many walk cycles have one.
- 🦎 **Rigify stretch:** the FK to IK jump above.
- 🐍 **Tails and spines:** can be offered as a leg or an arm (65 mm off on a hand-built tail). Untick them.
- 🐕 **Animal legs** with three bones: often refused; a single one may be called "arm"; front and back are told apart assuming the character faces -Y.
- 👥 **One switch for two limbs:** not ticked, with a warning. Switching one still moves the other.
- ⏱️ **Speed:** Guess takes 10 seconds on a light rig and over a minute on a dense or large one (76 s measured), and the program waits; a snap up to 1.3 s on a dense body.

## 🔧 Technical record

Who measured: **K1** keyed-switch round, **KR** its review, **G1** guess round, **GR** its review, **J** the joined code, **F** the final check of the joined code. The "before" numbers were measured on the earlier versions of the operators; those runs are not in `results/`. mm = largest move of the head or tail of a deform bone.

### How the guesser decides (names are not used to find bones)

| Item | Evidence |
|---|---|
| Limb | IK constraint, chain of 2 or more; solvers on the same joints merged |
| Skin bones | deform bones with a vertex group, nearest each joint of the chain, plus one past the end if it has an FK control |
| Switch | custom property driving a constraint near the limb, where 0 or 1 lets a control carry the end (0.7 to 1.3 of the move) and the other does not (under 0.1) |
| IK control | that control; tie break: turns the end, closest, parent of its heel or spin controls |
| FK controls | turn the joint's skin bone 14 to 26° for 20°, leave the joint above still, do nothing in IK |
| Pole or swivel | the solver's pole if it bends the middle joint, else a control that swings the joint without moving the end |
| Pose source | the bone the switch blends, else the skin bone |
| Toe in IK | turns it in IK and not in FK |
| Left / right, arm / leg | name ending, else side; a leg points down and ends near the floor |
| Self-check | test snaps in both directions; over 10 % of limb length: not offered |

The renaming test (all bones of four light bipeds renamed to random numbers) gives the same guess, 0 differences in 16 limbs (G1, confirmed GR and J).

The 10 % limit separates right from wrong guesses on the test rigs (right ones 0 to 4 %), but is no proof: two test poses can understate a miss five times (GR: 1.0 % said, 5.6 % real), and 15 of 117 deliberately broken guesses are still offered (GR, J), mostly a missing toe or an equivalent pole.

### Guessed rigs: accuracy (J, identical to GR's patched run in all 31 rigs)

| Engine | FK to IK, worst | IK to FK, worst | Switch there and back |
|---|---|---|---|
| Auto-Rig Pro | 0.02 mm | 0.03 mm | 0.01 mm |
| CloudRig | 0.05 mm | 0.01 mm | 0.01 mm |
| Mixamo | 0.01 mm | 0.01 mm | 0.01 mm |
| Rigify arms | 15.3 mm (3.0 %) | 0.00 mm | 0.01 mm |
| Rigify legs | 29.4 mm (4.0 %) | 0.01 mm | 0.01 mm |

With the IK stretch of the solver bones set to 0 in a test copy, Rigify FK to IK is 0.00 mm (G1, J).

Harder poses (GR, 803 snaps): at 65 % reach, nearly straight, pole swung 110°, body posed first, 391 of 406 reachable Auto-Rig Pro, CloudRig and Mixamo snaps stay within 0.05 mm at joint positions, 11 are 0.06 to 0.36 mm, and four are a bird's left wing at 2.7 mm (cause not found). IK pulled out of reach: feet with a toe without FK control miss 13 to 76 mm, bird wings 96 mm.

Auto-Rig Pro dog legs (GR), two causes: a wrong knee bone (fixed) and a third bone that swings in IK with no FK control. As built 59 % / 99 % (back / front), both removed 0.0 %. Still refused.

### Keyed switch on the kit arm (K1, rechecked KR and J)

| call | where | before the rewrite | now |
|---|---|---|---|
| to IK | before F-1 / F-1 / F | 494.8 / 94.9 / 0.018 mm | 0.0 / 0.0 / 0.001 mm |
| to FK | before F-1 / F-1 / F | 639.1 / 337.6 / 0.0005 mm | 0.0 / 0.0 / 0.0005 mm |
| parent to Chest | before F-1 / later hand keys | 118.6 / 302.8 mm | 0.0 / 0.001 mm |
| parent to Hips | F-1 / later hand key | 137.4 / 133.8 mm | 0.0001 / 0.001 mm |

In-betweens after a parent switch move on purpose: up to 62.9 mm (K1), 72.3 mm in KR's test, 295.8 mm with conversion off. Half blend with "anyway": 48.4 mm to IK, 37.3 mm to FK. Plain Blender, auto-run off: 0.0 mm on 177 quarter-frame samples. The F residual fell from 0.018 to 0.001 mm in J because of the guess round's correction step.

### What KR found in the first keyed switch, and fixed

| Defect | Before → after |
|---|---|
| cut Sine/Bounce segment pulls the arm back one frame after F | 227 mm → 18 to 29 mm step |
| linked duplicate rig switched too | 651 mm → refused |
| key a hair off a frame: crash, half written | → refused first |
| merging parent switches skips a hand key | 256.3 → 0.0 mm |
| one-frame flash after a hand-made F-1 key | 524.5 → 47.1 mm per frame |
| NLA Add / Subtract / Multiply strips (the code comment said it did not matter) | 322 / 298 / 190 mm → refused |
| long Bezier handles: "at most 0.000005" held only for short ones | up to 0.93 → 0.0003 on whole frames (one aligned curve 0.004); between frames still up to 0.66 |
| eased segment baked to one key per frame, not counted in the message | 27,002 keys → 56, counted |
| Time Stretching | 1008 mm → refused |
| turns over 180° lost on conversion | 640° became 312° → 650° |
| "pose kept" said when it was not; changed bone length unseen | → "NOT kept", reported |
| unkeyed changes of other objects dropped | kept for IK/FK; still dropped by parent switch and on the rig's other bones |

### What GR found in the first guess round, and fixed

| Defect | Detail |
|---|---|
| "nothing is written before Confirm" was false | Auto Key on: 72 to 104 curves left. Now 0 |
| snap said 0.002 mm while a knee was 27 mm off | now reported, as a warning |
| keyed snap on Rigify did not play back | 27.4 mm → 0.000 mm |
| posed character refused good limbs, with a false reason | guesses at rest pose now |
| Confirm could write another rig's ticks | fixed; renamed bones refused |
| untrue refusal sentences, eulers over one turn, skin left off after an error | fixed |

GR also showed the first record's "within 0.05 mm" holds only for joint positions at its own poses, "0 wrong" only on the 31 rigs, Rigify's range is wider than 29 mm (41 mm), Guess takes up to 53 s, and our own kit's behaviour and speed had changed (kit snaps 1 to 12 ms).

### Decisions taken while joining (`# 7179-merge` in the code)

| Question | Decision | Why |
|---|---|---|
| Snap pressed in its own mode | does nothing, no keys, says so | the pose on screen is that set's own; reading the hidden set makes the limb jump |
| Snap at a half blend | as before the guess round: "FK to IK" reads the screen, "IK to FK" reads the FK pose (31 and 62 mm on the kit, same as the original operators) | keeps the accuracy work without changing behaviour |
| IK value | new field `bfa_rig_switch_ik`; old form (`reset` as IK value) still read, so earlier kit rigs work | `reset` means reset state |
| Guess and keys | the self-check snaps with keying off | never write before Confirm |
| Extra location/scale on "rot" controls of foreign rigs | keyed by snap and switch, except driven ones | Auto-Rig Pro drives FK scale: refusing blocked every switch back |
| Extra channels the animator never keyed | old value given back on the control's next pose key | Rigify's snapped stretch otherwise stayed for ever (12 to 26 mm) |
| Follow-up correction on a sheared or unevenly scaled armature object | skipped | it ran away there on our kit (IK hand 4 mm → 40 mm). On rigs made elsewhere the skip costs accuracy in most cases (F, see below) |
| How a miss is measured | the larger of joint error and deform-bone error | the joint measure alone said 0.0 mm with a toe 50 mm off |
| Warning limit | 1.0 mm or 0.5°, snaps and switch alike | one rule |
| Switch property type | integer and true/false switches keep their type | other rigs use them |
| Dense actions | binary search instead of a rescan per key | the review's patch took 22 to 26 s on 5000 keys per curve (its record quoted the unpatched 0.65 s); now under 1 s. F found the same kind of loop in the parent switch, see below |

One behaviour differs from before **both** rounds: "Snap IK to FK" pressed while in IK used to move the arm to the hidden FK pose (123 mm on the test arm). It now does nothing, as decided for the mirror case.

### Joined code on guessed rigs, inside an animation (J, new test)

Right arm, left leg, right leg on the light and heavy biped of each engine: 24 limbs. FK animation, switch to IK at 20, IK keys, switch back at 32.

| Engine | before F-1 and F-1 | to IK at F | back to FK at F | from the next FK key | plain Blender and reopen |
|---|---|---|---|---|---|
| Auto-Rig Pro | ≤0.0001 mm | ≤0.004 mm | ≤0.002 mm | ≤0.001 mm | 0.0 mm |
| CloudRig | 0.0000 | ≤0.046 | ≤0.006 | ≤0.008 | 0.0 |
| Mixamo | 0.0000 | ≤0.009 | ≤0.002 | ≤0.004 | 0.0 |
| Rigify | 0.0000 | 14.8 arm, 24.1 legs (≤2.7°) | ≤0.001 | ≤0.001 | 0.0 |

One undo restores curves, switch value and pose (0.0 mm) on all 24. A half blend is refused with nothing changed on all 24 (closest pose 26 to 180 mm off). After F the limb differs from the old animation by design (new controls hold). Guess on an animated rig at frames 1, 17 and 30, Auto Key on and off: nothing changed, same guess (four engines). CloudRig and Rigify files have scripts that stay blocked with auto-run off; the switch needs none of them.

### What F found in the joined code, and fixed (`# 7179-final` in the code)

F used its own animation on limbs J had not used: right arms, a horse's and a dog's legs, a bird's leg, a dragon's right limb.

| Defect | Before → after |
|---|---|
| controls of one limb keyed on different frames, with an eased segment cut by the switch back to FK: a helper key of the old motion stayed and the limb snapped to the old pose for a moment. Three of four engines (not Auto-Rig Pro) | 326 to 1259 mm in half a frame → the animator's own easing (at most 256 mm on the same Elastic test curve) |
| second trip into IK and back on Rigify: the snapped stretch stayed for ever from the next pose key on | 3.7 to 15.3 mm (18.3 mm after twelve switches) → at most 0.0013 mm |
| consent given with "Switch to FK anyway" was remembered: the ordinary button then jumped out of a half blend unasked | 6.8 mm jump → refused |
| parent switch on 5000 keys per curve | 18 s → under 1 s |

With these fixes the kit, keyed-switch, combination and decision tests give the same results as before (all 70 result files; differences under 0.001, timings and the line numbers in four test messages aside).

| F, two round trips in one animation | before F-1 and F-1 | at F | from the next FK key |
|---|---|---|---|
| Auto-Rig Pro right arm, bird right leg | ≤0.0001 mm | ≤0.0064 mm | ≤0.001 mm |
| CloudRig horse, left front and back leg | 0.0 | ≤0.033 | ≤0.006 |
| Mixamo right arm, left leg | 0.0 | ≤0.0082 | ≤0.004 |
| Rigify right arms, legs, dog front leg | ≤0.0001 | to IK 5.3 to 27.0 mm, to FK ≤0.001 | ≤0.0013 |

Undo gives back curves and pose (0.0 mm). Saved copies play the same in plain Blender with auto-run off (0.0 mm).

Armature object scaled unevenly (1.25 to 1.3 on one axis), a switch moves the leg, and says so: Rigify 11 to 157 mm, Auto-Rig Pro 6 to 74 mm, Mixamo 6 to 19 mm, CloudRig 0.02 mm. Turned or evenly scaled objects are fine.

### The rounds' tests run against the joined code

| Test | Against the reviewed round | Why it differs |
|---|---|---|
| keys: parent, cases, plain Blender, probes | no difference; 119 keys in the IK/FK file (K1 had 193, KR 119) | KR's curve refit |
| keys: IK/FK, KR's scene tests | only the F residual 0.018 → 0.001 mm, also in messages; timings vary with load | correction step |
| keys: panel label | "IK (1) / FK (0)" → "IK/FK (1 is IK)" | the label now says which value is IK |
| KR curve tests | four "TEST EXCEPTION" lines, as in KR's own run (only line numbers differ) | that test calls an inner function with a near key; the operators refuse first |
| KR forearm twist message, sheared object | 0.0130 → 0.0136 mm; other values within 0.003 mm | correction step |
| guess: 31 rigs, nostretch, renaming, panel, kit | no difference from GR | |
| guess: G1's own numbers | self-check now reads 2.8 % where G1 had 3.3 % on Rigify | GR changed the test poses |
| GR pose tests | same bone and skin errors; the number the snap *reports* now equals them (before: 0.0 mm said, 50 mm measured) | joined miss measure |
| GR pose tests, two files | a hanging single leg is called "arm" | GR had already reverted that label rule after its own run |
| GR kit test | calls the snap functions, so it goes around the buttons' "already" guard. Repeated with what the buttons pass: 31.0 / 6.6 / 61.8 mm at half blend, as the original | test design |

### Description format: proposed changes

| Field | Where | Meaning |
|---|---|---|
| `bfa_rig_switch_ik` | part | switch value that means IK (new) |
| `bfa_rig_result` | bone | the blended bone the pose is read from; needed where twist bones follow partly; also marks a foreign control whose location and scale are keyed |
| role `swivel` | bone | needed for Rigify |
| role `extra` | bone | toe in IK; a `joint` with index 3 may do instead (untested) |

`bfa_rig_body` is required by the format and never written by the guesser. Our kit builder still writes the old IK form and should write the new field.

### Open decisions for the maintainer

1. A switch keyed with every pose ends the new mode at the next key. Keep the rule, or offer to rewrite later switch keys?
2. Forearm twist warns and proceeds (up to 172°), a half blend with less error is refused. Make them agree?
3. Rigify: offer with its jump (now), or refuse, or change its IK stretch on Confirm?
4. The 10 % limit, and whether "sure" should use the measured error.
5. Keyed switch with Cycles-modifier curves: keep refusing?
6. Merging deletes an operator-made hold key the animator has edited.
7. Plain snap buttons key only the current frame and can drift earlier frames: key like Switch, or remove?
8. Status texts show internal names and four decimals.
9. Panel cannot change a wrong control; "joint 1, 2" wording; labels for animal legs.

### Other known defects

- Rigify FK to IK jump; tails, spines and shared switches as above.
- Between converted parent keys the hand drifts (up to 72 mm); a large chest turn with a large hand turn can take the longer way (267° became 503°). Axis-angle controls can detour to the next key.
- Between frames a refitted Bounce, Elastic or near-vertical curve is not exact, also before the switch (up to 0.75 on random curves; 20 mm at half frames on an Elastic hand curve). Whole frames are.
- Keying re-reads the frame: unkeyed pose changes on other bones are dropped. Auto Key "only available / needed" and keying sets are ignored.
- The extra-channel hand-back only happens if the control has a later pose key; else the snapped value holds.
- A plain snap on a foreign rig with Auto Key creates location and scale curves.
- On an unevenly scaled or sheared armature object a switch can move the limb, by up to 157 mm (reported). Better than skipping the correction: keep each step only when it helps.
- "Keys: Pose only" and "Convert later keys" off, once chosen, are remembered for the next press. The message then says "Auto Key off" even when it is on.
- After Confirm the setup panel is gone. Only undo brings it back, so a limb left unticked cannot be added later.
- The Switch button pressed in its own mode does nothing, but its message is an internal name.
- `bfa_rig_ik_target` is no longer read.
- A description can be edited by hand into a wrong state; Symmetrize copies ids (refused). The kit's pole stays parented to the root.
- A switch driven by a script button has no detector; only property values 0 and 1 are recognised.
- Left and right come from names first: a left bone named "right" is labelled right.

### What a native (C++) version would need

- Probing through the dependency graph without touching the user's file (today: move, evaluate, restore).
- The snap solver: set a bone's visible pose, numeric location solve, pole and swivel search.
- Curve splitting that keeps the shape (Bezier refit for easings and long handles), in one place for all keying.
- Reading and writing the description, the refusal checks, operators and the confirm panel.
- Background or staged guessing: it is too slow for a blocking button on large rigs.

## ❓ Not checked

- **Nothing was seen in a window:** panel, sidebar, status bar, redo panel, Dope Sheet key types, Ctrl+Z by hand, motion blur.
- Linked or library-override rigs, linked actions, actions with several layers, frame change handlers, two rigs in Pose Mode.
- Rig Creator with its add-on running; a switch already animated before Guess.
- IK roll, heel and parent-space controls moved before a snap; plain snap buttons on a turned object with guessed rigs (the keyed switch was).
- The keyed switch inside an animation was run on bipeds and single creature limbs, not on every limb of every rig. Finger chains are listed, not judged.
- The run on all 31 rigs was not repeated after the last fixes (they touch key writing, not the guess or the snaps).
- Other versions of Blender or Bforartists, other systems than Windows.
- No parent switch on guessed rigs: the guesser does not write parent spaces.
- Plain Blender: saved results only; the guesser and operators were run in Bforartists.
