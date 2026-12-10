# Puppet kit version 5: write-back fixes (stage 1) and a new solver (stage 2)

Work folder: `<work>/kit/v5\`. Earlier kits (v3, v4, 4.1) are untouched. Headless Bforartists only (`-b --factory-startup`, a fresh user-resources folder per run, no autoexec, no window). Units: mm and degrees. All numbers in this report were measured in this run; each has its result file under `results\`.

Code: `code_stage1\` (stage 1, frozen; `puppet.py` sha256 {{n:sh1}}; solver byte for byte the v3 solver) and `code\` (final; `puppet.py` {{n:shf}}, `solver\solve_puppet.py` {{n:shs}}). Both have `FREEZE.txt` (sha256 of every file). Every line of `code\` that differs from 4.1 (or, for `solve_puppet.py`, from the v3 `solve_gen.py`) carries the marker `V5` (`scripts\v5marks.py code` finds 0 unmarked changed lines). Stage 1 lines carry a V5 comment at the first line of each change (block level); the per-line marking was done on the final code. Stage 1 results record the stage 1 hash, stage 2 results the final hash. Running the stage 1 tests with the final code and the default solver gives the same numbers (`results\KIT_COMPARE_v5_final.json`: 0 numbers differ in all 13 tests).

# 1. Overview (one paragraph)

Stage 1 changes only how the kit writes into the rig's controls and fixes what the five reviews of 4.1 found. A control that a constraint overrides is no longer written (CloudRig map T, stored IK spine: the same hand drag missed by {{n:moves41}} mm in 4.1 and by {{n:movesv5}} mm in v5, for every number of mouse moves); quaternion keys keep their length (Rig Creator body control keyed 0 to 330 and 0 to 400 degrees: {{n:rcb330}} and {{n:rcb400}} mm off a careful hand key in 4.1, {{n:rcb5}} mm in v5); a press that does not move writes and keys nothing; a control with no animation no longer holds the new pose on every frame ({{n:nc41}} mm at frames beyond the neighbouring keys in 4.1, {{n:nc5}} mm in v5); the kit's own tests no longer crash and test quaternion keys really past 180 degrees. Not everything is solved: a 0.1 mm drag still changes {{n:sd01_v5}} controls (4.1: {{n:sd01_41}}), a quaternion curve that turns exactly 360 degrees still fails, and a few small cases are worse (section 7). Stage 2 adds a second, selectable solver, preset `puppet` (limbs first, trunk only for what the limb cannot reach, free parts held softly by their mass), four switches per joint (PIN location, PIN rotation, LOCK stop, LOCK rotation, also at a point along a bone) and authored pins and locks in the map and in the drag session; the old solver stays the default. Measured through the real rig write-back on the Rigify light biped and on the plain biped, `puppet` moves the free body parts much less in most pulls (Rigify S1: {{n:s1pup}} mm against {{n:s1old}} mm) at the same target miss, holds the pins as well as the old solver, and costs time: {{n:tpm}} ms per step (median) against {{n:tom}} ms, worst {{n:tpw}} ms against {{n:tow}} ms (Rigify). Its known side effects show up as predicted: free arms float when the body drops (N10), and with nothing pinned the body leans instead of swinging the legs.

# 2. What an animator sees (artist level)

## 2.1 Stage 1: before and after

- **Rig with an IK spine that a constraint drives (CloudRig, the file's own state).** Before (4.1): pulling a hand threw it 22 to 208 mm off, a different amount for every mouse speed, and 1 mm pulls threw it 233 mm; switching the spine to FK afterwards snapped the chest by up to 177 degrees. After: the hand misses by the same {{n:movesv5}} mm at every speed, 1 mm pulls miss by {{n:mv1}} mm, the chest does not move when the spine is switched to FK (0.0 degrees; 6.9 degrees only when the switch sits half way). The spine controls the IK spine hides are left alone and listed.
- **Keys that turn a bone more than a half turn (Rig Creator body control, arm controls).** Before: a drag between two keys 330 or 400 degrees apart spun the body or arm and moved the mesh {{n:rcb330}} mm at other frames. After: the animation stays as the animator keyed it ({{n:rcb5}} mm). Exactly 360 degrees between two keys is still broken.
- **A click without moving.** Before (v3): 227 keys on every control; 4.1: nothing, but a 0.001 mm press could still key one control. After: nothing, in every case measured. A 0.1 mm drag still keys {{n:sd01_v5}} controls (median), because the spine reacts to even 0.1 mm of hand movement.
- **Dragging a limb that has no keys while the rest is animated.** Before: the limb stayed in the dragged pose on all frames (up to {{n:nc41}} mm at frames outside the neighbouring keys). After: it goes back to its old pose at the neighbouring keys ({{n:nc5}} mm). The cost is two more keys per control.
- **Test tool.** The kit's key test crashed on four rigs; it now runs on all five and really tests keys past 180 degrees. `check` warns when a control is overridden and tests every switch state.

## 2.2 Stage 2: per scenario (old solver against `puppet`, through the rig)

Pictures: `pictures\<rig>_<scenario>.png`, rig = `rigify` (Rigify light biped, through its control rig) or `plain` (plain biped, auto map). One sheet per scenario, old solver left, `puppet` right (two targets when the scenario has several); pale ghost = before, solid = after; markers and legend on each sheet; numbers under each column. "Free parts" = the largest move of any joint that is not the dragged limb and not pinned (mm, measured on the rig after the drag).

{{S2TEXT}}

## 2.3 Locks and pins: what each switch does (pictures `<rig>_E1..E5`, `E2b`, `E4b`)

- **Hold the wrist's angle while the elbow is dragged (E1).** PIN rotation on the wrist keeps the hand pointing the same way in the room (it changes the pose by {{n:e1pin}} mm on Rigify). A lock on the wrist changes nothing here, in both solvers (the dragged limb is rigid by design). PIN rotation works without a position pin on the same joint.
- **Lock the neck and sweep the body (E2, E2b).** In the old solver the head already rides rigidly, so a lock changes nothing (0 mm). In `puppet` the head lags unless you lock it: LOCK rotation + stop on the neck changes the pose by {{n:e2}} mm (E2) and {{n:e2b}} mm (E2b) against no lock.
- **Lock the shoulder so only the arm works (E3).** Old solver: LOCK stop changes the pose by {{n:e3old}} mm (the body no longer helps). `puppet`: {{n:e3pup}} mm; in-reach targets already move only the arm without any lock.
- **Pin a foot by location so it can roll (E4, E4b).** A pin on the ankle point lets the foot pivot about the ankle. A pin on the ball of the foot (the toe joint, or the point at t=1 on the ankle bone: both give the same result, {{n:along_same}}) gives the roll an animator means. On Rigify the foot's hinge limits stop the roll: miss {{n:e4bmiss}} mm.
- **Pull the locked part itself (E5).** Pulling the top of the head with the neck locked keeps the neck straight and moves the body instead.

# 3. Stage 1 in detail
