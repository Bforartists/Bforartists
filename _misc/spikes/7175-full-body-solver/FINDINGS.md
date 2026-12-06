# Spike 7175: full body posing with pins, findings

Throwaway research spike. This is the record to read first. Details: `RESULTS.md` (part 1, Rigify), `RIGS_RESULTS.md` (part 2, six other rigs, with its own "Corrections after review" section), `REPRODUCTION.md`, `CHANGELOG.md`. All numbers are headless (no drawing, no GPU, no viewport). Estimates and untested ideas are marked as such.

## The question

Can "full body posing with pins" work? A solver runs on a reduced body skeleton (about 22 joints) and solves a drag with both feet pinned. The result is written as plain transforms to the rig's own controls (nothing is added to the rig). The rig evaluates, and the deform bone positions are compared with what the solver wanted. Part 1 used a generated Rigify human. Part 2 used six rigs the project did not build, with a generic guesser for the rig description plus hand-written per-rig overrides.

## The answer in five lines

1. On a plain skeleton it works exactly: 22 of 22 joints guessed, error 0.00 mm, one rig update per step, about 260 steps/s headless.
2. On a generated Rigify rig it works: dragged hand 0.19 mm mean, feet within 0.07 mm, whole step 6 to 9 ms.
3. On simple control rigs it works once the description also holds a whole-body translation control, each control's pivot and the couplings between bones (cartoon rig 1.2 / 3.0 / 2.5 mm after correction).
4. On heavy production rigs it only partly works. With rigger-level knowledge Rain's trunk becomes exact and the game character's limbs land within 5 mm, but an artist cannot supply that in one correction table. It needs per-family adapters or measuring the rig, and 12 to 17 ms per rig update.
5. The guesser is fitted to these six rigs. Expect about 22 correct on a plain skeleton, 3 to 17 on control rigs, 0 to 5 on production rigs (reviewer's estimate for a new rig).

## Results per rig

Update ms: one rig update after changing one control, meshes hidden with `hide_viewport`, quiet machine (`review2\out\cost2\cost_*.log`). Guess score: joints right in both deform bone and control, of 22, final code / without the rules added after looking at the rigs (logs saved for Rain and the game character rig only; the other four come from the reviewer's report). Write-back error: worst joint max mm for drags D1 hand arc / D3 crouch / D5 four pins, spike (`p2\results\run_*.json`) then corrected (`review2\out\*_fix*.json`).

| rig | bones | update ms armature only / with meshes | guess score final / without added rules | error spike D1 / D3 / D5 | error corrected D1 / D3 / D5 | what it took |
|---|---|---|---|---|---|---|
| plain game skeleton (FBX) | 67 | 0.11 / 0.28 | 22 / 22 | 0.0 / 0.0 / 0.0 | none needed | nothing; the deform bone is the control |
| sky (animation school rig) | 151 | 2.4 / 3.1 | 21 / 17 | 1.1 / 3.1 / 1.5 | not redone | one hierarchy fix: `torso` as hips control |
| cartoon character rig | 384 | 1.2 / 5.6 (meshes 78%) | 14 / 4 | 4.7 / 117 / 61 | 1.2 / 3.0 / 2.5, feet within 0.7 | move `torso` (unlocked) by the hips residual; `hips` and `ribs` pivot at the torso point, 167 mm from the deform hips; no extra update |
| Rain v2 (CloudRig style) | 2216 | 12.4 / 16.7 | 13 / 0 | 45 / 46 / 23 | 5.9 / 12.2 / 14.1; trunk 0.0; feet 0.17 / 4.4 / 2.5 | residual on `MSTR-Pelvis`, tweaks `STR-Spine2/3`, `STR-Spine5`, `STR-Head`, `MSTR-Clavicle.L/R`; one extra update in D3 and D5 |
| a game character rig | 683 | 12.2 / 12.6 | 5 / 3 | 57 / 208 / 52 | 43 / 70 / 31; legs and arms within 5 mm | residual on `torso`, plus unlocked `shoulder.L/R`; spine2 to head still 18 to 70 mm |
| MrBHead | 133 | 0.44 / 6.5 (meshes 93%) | 18 / 3 | 94 / 175 / 115 | 16 / 65 / 62; spine1 and spine2 0.0 | translate `bodyRoot`, not the locked `hips`; a real coupling remains |

Part 1 for comparison (Rigify, 706 bones): update about 2.5 ms (3.4 ms with a 100k stand-in mesh, 6.3 ms with 500k); solver 2.5 to 6.1 ms; full step 6.0 / 5.8 / 8.2 ms without mesh and 7.6 / 7.2 / 9.3 ms with 100k (D1 / D3 / D5). A rerun reproduced these within about 10% (`REPRODUCTION.md`).

Timing notes: the updates do re-evaluate (0.001 ms with no change; one control costs the same as all). Disabled auto-execution does not matter, all scripted drivers are simple expressions. The spike's "armature only" figures were not armature only (`hide_set()` meshes are still deformed). Two updates per step are not needed during a drag: one update with the previous step's parent matrices gives the same error (cartoon 2.9 vs 2.6 mm, Rain 23.1 vs 24.7 mm mean, MrBHead equal), and Rain falls to about 25 ms per step. Timings depend on machine load (game character rig 12.6 ms on the review day, 18.6 in the spike).

## Added on 6 December: three more rig files

Full text in `RIGS_ROUND2.md`. Reviewed figures:

| rig | bones | update ms armature only / with meshes | guess score | write-back worst joint D1 / D3 / D5 | what it took |
|---|---|---|---|---|---|
| Mixamo X Bot (FBX) | 67 | 0.1 / 0.3 | 18 | 0.00 / 0.00 / 0.00 | four name fixes (thigh is `UpLeg`, shin is `Leg`) |
| Body Mechanics metarig | 65 | 0.3 / no mesh | 22 | 0.00 / 0.01 / 0.00 | nothing |
| Body Mechanics Jack and Jill (Rigify, Blender 2.81) | 346 | 1.4 to 1.8 / 1.6 to 2.0 | 5 | 0.01 / 0.01 / 0.01 | FK controls named by hand; trunk through `torso`, `neck`, small offsets on `chest` and one spine tweak; three updates per step, about 12 ms |
| wooden doll | 92 | 0.2 / 1.0 to 1.9 | 4 | joints 0.02 / 0.18 / 0.05, mesh at the feet 6.1 / 11.2 / 2.9 | 18 joints described by hand; feet are held by the rig's IK |

These change three things said above:

- **Measure on the mesh, not on joint positions.** On the wooden doll the joints read 0.02 mm while the feet were up to 19 degrees off.
- **Part of the solver error in the tables is the test's own settings.** The solver's ankle limit (46 degrees from rest) explains the large crouch error on Mixamo (49 mm down to 7.7 mm with a wider limit) and most of it on `sky` (30 mm down to 12 mm, offline). A soft drag weight and pins at full reach in a T-pose explain other misses.
- **The guesser does not travel.** 18, 5 and 4 of 22 on rigs it was not written against. A plain skeleton with another naming convention (Mixamo) already breaks it, and the rules added in part 2 make the wooden doll worse (4 against 11).

## What the rig description has to hold

Derived from what failed and what fixed it. A table with only item 1 is enough for a plain skeleton. The rest was needed on at least one rig.

1. Joint to deform bone, for about 22 joints, including virtual joints (cartoon and MrBHead have two spine bones for three joints). The bone that really places a deform head can be a stretch-to target, not the bone the deform bone copies (Rain neck: `STR-Spine5`, not `FK-Neck`).
2. For each joint, the control to write and whether it takes rotation or location. Several controls may exist (FK, tweak, IK). Which one the animator uses cannot be read from the armature.
3. Each control's pivot relative to its deform joint. Cartoon `hips` and `ribs` pivot 167 mm from the deform hips. A rotation about the wrong pivot has to be paid for with a location, so the writer needs the pivot offset.
4. The whole-body translation control, which may not be the hips control (cartoon `torso`, MrBHead `bodyRoot`, Rain `MSTR-Pelvis`, game character `torso`). On MrBHead the spine is a sibling of `hips` under `bodyRoot`, so translating `hips` never moved the spine.
5. Locks per channel. The spike writer ignored them (location on MrBHead `hips`, locked rotation axes on hinge joints). The "nothing added" check cannot see writes into locked channels.
6. IK/FK switch: where it lives (custom property on a bone, or a bone transform as on MrBHead), its polarity (FK value 0 on sky, Rain, cartoon; 1 on the game character rig), its kind and its default (limbs in IK by default on Rain, cartoon and the game character rig; sky legs only).
7. Couplings between bones. MrBHead `upperSpine` and `upperNeck` copy the local rotation of `lowerSpine` and `lowerNeck` at 100%, `head` copies 50% (hidden and locked). One control then bends two bones, and a solver with three free spine joints asks for poses the rig cannot make.
8. Follow settings and parent chains that decide parent frames, so one rig update per step can predict them (part 1 used rest matrices plus the two copy-rotation constraints and needed one update).
9. Which controls have unlocked location at all. On the game character rig tweaks and `neck` have locked location, so the spine cannot be corrected by translation.

## What holds

- The plain skeleton result: 22 of 22 guessed, exact, one update, about 260 steps/s headless.
- Sky at 1 to 3 mm.
- Part 1: with Levenberg-Marquardt damping the least squares solver keeps pins within 2.0 mm with no jumps. `torso` location plus the four `spine_fk` rotations lands within 0.001 mm.
- IK/FK polarity and kind differ per rig, so a switch table per rig is real work.
- No Python-expression drivers in any of the six rigs.
- Nothing was added to any rig (bone, constraint and driver counts identical).
- The rig update cost range (0.1 ms to 17 ms).

## What was wrong in the first reports

Part 1 (Rigify), fixed in `RESULTS.md`:
- The first reported wall (upper body 25 to 57 mm off) was a write-back mistake (hips and chest controls). `torso` location plus the four `spine_fk` rotations fixes it.
- Two rig updates per step were not needed. The parent frames can be predicted.
- The over-reach failure was damping set too low. LM damping fixed it, at a cost: a non-rest hysteresis test ends 44 mm from its earlier pose, crouch target error 5.8 mm (was 3.0), one 4.5 degree jump in the four-pin drag.
- The position-based method's angle metrics were dead (always 0). Corrected, it jumps 105 degrees per step on over-reach. Damped least squares is the method to carry forward.

Part 2 (six rigs), corrected in `RIGS_RESULTS.md`:
- The large errors on cartoon, MrBHead, Rain and the game character rig were mostly writer mistakes, not walls. The spike did not use the rig's own unlocked controls properly: no whole-body translation control, a write into a locked channel, no tweak controls. The causes given first ("pivot offsets", "cannot compensate, locations often locked") were wrong. MrBHead pivot offsets are 0 mm.
- The bone-roll "wall" is a solver frame convention the spike had already solved. Its 96 mm figure was never saved.
- The file-open failures are not a property of the rigs. They are a bug in the build used (branch build `stencil-per-editor-wip`, Blender 5.4 alpha, 4 December 2026). Five of nine test files fail with "Corrupt .blend file, unexpected data size", and all five contain Bforartists Toolbar editor blocks; the four that open contain none. `rain_v2.1.blend1` opens. The cause in the code is not verified. Loading through `bpy.data.libraries.load` changed nothing measurable for Rain (error equal to 0.01 mm, update 16.7 against 16.5 ms). For MrBHead it could not be checked.
- "The rig itself is the cost, meshes add at most 1.3 ms" is wrong for the light rigs. On cartoon, MrBHead and Rain most of the mesh cost is other modifiers, not skinning. The "no mesh evaluation" rows never hid anything.
- Inventory errors: Rain and MrBHead are .blend files (saved by 2.90 and 5.1), and "linked library (found)" was the file itself. "Four of six rigs have all limbs in IK" is three. "Tracing worked for the game character rig limbs" is wrong, it stopped at the tweak bones.
- The guesser is largely fitted to the six rigs, and its rules conflict: removing the custom-shape-stop rule lifts the game character rig from 5 to 19 but drops MrBHead to 0 and sky to 12.

## What it means for the plan

The plan assumes tools work on existing rigs through a guessed rig description that the artist corrects once.
- Plain skeletons: holds fully.
- Simple control rigs: holds with a better description (items 3, 4 and 7 above). Corrections are few and per rig.
- Heavy production rigs: holds only partly. It needs per-family adapters (Rigify, CloudRig) or measuring the rig, not a table the artist fills in once.

## Not measured

- A real drag in a viewport (drawing, undo, events).
- Rigs with existing animation.
- Orientation pins and collisions.
- A native (C++) solver. The estimate in `RESULTS.md` comes from operation counts only.
- The IK-mode failures on cartoon and MrBHead (125 to 300 mm). They look like the same root and target mistakes. Not investigated.
- Rain arms (up to 14 mm) and shins (about 4 mm) after correction: cause not isolated.
- Whether telling the solver about the MrBHead coupling fixes it (untested idea).
- A joint fit of torso, hips and chest rotations for the game character rig spine (not tried).

## Proposed next steps

1. A pivot-aware writer that respects locks: for each control, solve for the location that fixes the residual of its joint, skip locked channels, and report what it could not write.
2. Measure a rig instead of guessing: nudge each control and record which deform joints move. This gives pivots, couplings, the right control among FK and tweak, and the IK/FK default. Untested idea.
3. Per-family adapters for Rigify and CloudRig, so the common production rigs need no table.
4. Tell the solver about couplings (one control driving two bones), so it stops asking for poses the rig cannot make. Untested.
5. A real viewport drag test, including undo and events.
6. Report the file-open bug of the build separately (five of nine files fail, all with Toolbar editor blocks).

## Where the numbers come from

- Part 1: `results.json`, `RESULTS.md`, rerun check in `REPRODUCTION.md`, logs `log_*.txt`.
- Part 2 spike: `p2\results\run_*.json`, `inv_*.json`, `guess_*.json`; report `RIGS_RESULTS.md`.
- Reviews: `review\` (part 1 checks), `review2\` (part 2 checks; results in `review2\out\`, cost logs in `review2\out\cost2\`).
- Part 3: `RIGS_ROUND2.md`, `p2esults\*bodymech*`, `*mixamo*`, `*woodendoll*`; reviews in `p2eview3\`.
- The reviewers' conclusions are the authority where they differ from `RESULTS.md` or `RIGS_RESULTS.md`.
