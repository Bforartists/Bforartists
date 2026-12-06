# Part 2: the full body solver on rigs we did not build

## Corrections after review

An independent review of part 2 (scripts and results in `review2/`) reproduced the spike numbers exactly and overturned several findings. Where this section and the text below disagree, this section is the authority. The wrong statements below are marked in place with "[Corrected after review]"; the original numbers are kept. `p2/rig_notes.py` and `p2/report_rigs.py` generate this file, so regenerating it would remove these corrections.

**Write-back errors were mostly writer mistakes.** Worst joint max mm for D1 / D3 / D5, spike then corrected with the rig's own unlocked controls (each control's location gets the residual of its joint after evaluation):

| rig | spike | corrected | what it took |
|---|---|---|---|
| cartoon | 4.7 / 117 / 61 | 1.2 / 3.0 / 2.5 (feet within 0.7) | Move `torso` (unlocked) by the hips residual. The `hips` and `ribs` controls pivot at the torso point, 167 mm from DEF-hips. No extra rig update. |
| MrBHead | 94 / 175 / 115 | 16 / 65 / 62 (spine1 and spine2 now 0.0) | The spike wrote the translation into `hips`, whose location is locked. `lowerSpine` is a sibling of `hips` under `bodyRoot`, so the spine never moved with the body. Translating `bodyRoot` fixes it. |
| Rain (opened through its .blend1) | 45 / 46 / 23 | 5.9 / 12.2 / 14.1; hips, spine1-3, neck, head, clavicles 0.0; feet 0.17 / 4.4 / 2.5 | Residual on `MSTR-Pelvis`, plus tweak controls `STR-Spine2/3`, `STR-Spine5` (it places the neck joint; `FK-Neck` does not), `STR-Head`, and `MSTR-Clavicle.L/R`. All unlocked. One extra update in D3 and D5. |
| game character rig | 57 / 208 / 52 | 43 / 70 / 31; legs and arms within 5 mm | Residual on `torso`, plus the unlocked `shoulder.L/R` controls. |

Left over after correction:
- MrBHead has a real coupling: `upperSpine` and `upperNeck` copy the local rotation of `lowerSpine` and `lowerNeck` at 100%, `head` copies 50% (hidden and locked). One control bends two bones, so a solver with three free spine joints asks for poses the rig cannot make. Telling the solver about the coupling should fix it (not tested).
- Game character rig, spine2 to head (18 to 70 mm): real for rotation-only use. Only `hips` and `chest` rotate with a fixed falloff; tweaks and `neck` have locked location. A joint fit of torso, hips and chest rotations was not tried.
- Rain arms (up to 14 mm) and shins (about 4 mm): cause not isolated.
- The writer ignores locks (location on MrBHead `hips`, locked rotation axes of hinge joints). The "nothing added" check cannot catch writes into locked channels.
- IK-mode failures on cartoon and MrBHead (125 to 300 mm) look like the same root and target mistakes. Not investigated.

**Statements below that were wrong:**
- Inventory: Rain and MrBHead are .blend files (saved by 2.90 and 5.1), not FBX. "linked library (found)" was the file itself, not a library.
- Causes: for MrBHead the cause given (control pivot offsets) is wrong, the offsets are 0 mm there. For cartoon and Rain "cannot compensate, locations often locked" is wrong, unlocked controls existed and were not used.
- "Four of the six rigs have all limbs in IK by default" is three (Rain, cartoon, game character rig). Sky has only the legs in IK.
- "Tracing worked for Game character rig limbs": it stopped at the tweak bones.
- The bone-roll "wall" is a solver frame convention the spike had already solved. The 96 mm figure was never saved as JSON.
- The "no mesh evaluation" rows never hid anything (`hide_set()` meshes are still deformed; repeat runs). They do not measure what they say.
- "The rig itself is the cost, meshes add at most 1.3 ms" is wrong for the light rigs. Reviewer's figures with `hide_viewport`, quiet machine, armature only / with meshes in ms: plain skeleton 0.11 / 0.28; sky 2.4 / 3.1; cartoon 1.2 / 5.6 (meshes 78%); MrBHead 0.44 / 6.5 (93%); Rain 12.4 / 16.7; game character rig 12.2 / 12.6. On cartoon, MrBHead and Rain most mesh cost is other modifiers, not skinning. The updates do re-evaluate (0.001 ms with no change; one control costs the same as all). Timings depend on load (game character rig 12.6 ms on the review day against 18.6 in the spike).
- Two updates per step are not needed during a drag: one update with the previous step's parent matrices gives the same error (cartoon 2.9 vs 2.6 mm, Rain 23.1 vs 24.7 mm mean, MrBHead equal). Rain falls to about 25 ms per step.
- Disabled auto-execution does not matter: all scripted drivers are simple expressions.

**File-open failures are not a property of the rigs.** They are a bug in the build used (branch build `stencil-per-editor-wip`, Blender 5.4 alpha, 4 December 2026). Five of nine test files fail with "Corrupt .blend file, unexpected data size". All five contain blocks of the Bforartists Toolbar editor; the four that open contain none. `rain_v2.1.blend1` opens fine. The cause in the code is not verified. Loading through `bpy.data.libraries.load` changed nothing measurable for Rain (errors equal to 0.01 mm, update 16.7 against 16.5 ms); for MrBHead the effect could not be checked (collection visibility is lost, which may inflate its mesh cost).

**The guesser is largely fitted to these six rigs.** Strict score (deform bone and control both right, of 22), final code / without the rules added after looking at the rigs: plain skeleton 22 / 22; sky 21 / 17; cartoon 14 / 4; Rain 13 / 0; game character rig 5 / 3; MrBHead 18 / 3. Rules conflict: removing the custom-shape-stop rule lifts the game character rig to 19 but drops MrBHead to 0 and sky to 12. Reviewer's estimate for first contact with a new rig: plain skeleton about 22; control rigs about 3 to 17; production rigs 0 to 5. What the armature alone cannot tell: which of several controls the animator is meant to use (FK or tweak), whether a lock is intended, the bone that really places a deform head (stretch-to targets), intended couplings, the IK/FK default. Pivots and couplings could be measured by nudging each control and watching which deform joints move (not tested).

**What holds:** the plain skeleton result (22 of 22 guessed, exact, one update, about 260 steps/s headless); sky at 1 to 3 mm; IK/FK polarity and kind differ per rig; no Python-expression drivers in any rig; nothing added to any rig; the rig update cost range.

**What it means for the assumption** ("tools work on existing rigs through a guessed rig description the artist corrects once"): plain skeletons, holds fully. Simple control rigs, holds with a better description (a whole-body translation control, pivot-aware writes, couplings). Heavy production rigs, holds only partly: with rigger-level knowledge Rain's trunk becomes exact and the game character's limbs land within 5 mm, but that calls for per-family adapters (Rigify, CloudRig) or measuring the rig, and 12 to 17 ms per update.

**Not measured anywhere:** a real drag in a viewport (drawing, undo, events), rigs with existing animation, orientation pins, collisions, a native solver.

Throwaway research spike (issue 7175). Every number comes from `p2/results/*.json`, produced by the scripts in `p2/` with the existing Release build in background mode (`--disable-autoexec`, no window, nothing saved, library files read only). Headless means no drawing, no GPU, no viewport: timings are rig evaluation plus numpy, not frame times. The solver is the one of part 1, unchanged (`../skel.py`, `../solvers.py`, damped least squares with Levenberg-Marquardt damping). Estimates are marked as estimates.

## Comparison table

Write-back error = distance between the deform bone heads read from the evaluated rig and the solver's joint positions, in mm (rig scaled so the character is about 1.75 m where needed). Drags: D1 hand arc, D3 hips down and sideways (crouch), D5 both feet and both hands pinned, hips dragged. 'Feet' = pinned feet and toes max over the drag. 'Full step' = solve + write + rig update(s) + evaluation of the character meshes, median over 300 steps, D1.

| rig | bones | mesh vertices (visible character meshes, as evaluated) | rig update ms (armature only / with meshes, median) [Corrected after review: 'armature only' still deformed hidden meshes; see the reviewer's figures above] | joints guessed without help / total | corrections needed | write-back error mm D1 (feet max, hand mean/max, worst joint max) | write-back error mm D3 / D5 (worst joint max) | full step ms D1 (updates per step), steps/s | blockers |
|---|---|---|---|---|---|---|---|---|---|
| plainskel | 67 (67 deform, 0 with custom shape) | 35972 | 0.27 / 0.30 | 22 / 22 | 0 | feet 0.01, hand 0.31 / 0.65, worst 0.00 | 0.0 / 0.0 | 3.8 (1), 260 | none (the plain skeleton works) |
| sky | 151 (52 deform, 57 with custom shape) | 10860 | 3.39 / 4.54 | 21 / 22 | 2 | feet 0.07, hand 0.97 / 1.31, worst 1.07 | 3.1 / 1.5 | 14.9 (2), 67 | spine hangs off the torso control (one correction); 2 rig updates per step; legs in IK by default (switched to FK for the FK tests) |
| rain | 2216 (395 deform, 1490 with custom shape) | 38501 | 17.02 / 16.50 | 13 / 22 | 9 | feet 3.21, hand 24.77 / 45.10, worst 44.81 | 46.0 / 23.0 | 43.3 (2), 23 | file does not open as a whole in this build (data blocks read instead) [Corrected after review: a bug of the build, not of the file]; spine control pivots are not at the deform joints (45 mm) [Corrected after review: wrong cause, the trunk needs location residuals on unlocked controls, then 5.9 / 12.2 / 14.1 mm]; update 17 ms x 2 per step; every limb in IK by default |
| cartoon | 384 (126 deform, 77 with custom shape) | 10567 | 5.43 / 5.80 | 14 / 22 | 10 | feet 4.66, hand 2.72 / 5.02, worst 4.70 | 117.3 / 61.4 | 16.9 (2), 59 | spine has fewer bones than joints (virtual joint); control pivots not at the deform joints (hips 94 mm in the crouch) [Corrected after review: move the unlocked `torso`, then 1.2 / 3.0 / 2.5 mm]; 2 updates per step; limbs in IK by default |
| gamechar | 683 (199 deform, 224 with custom shape) | 25855 | 18.63 / 19.91 | 5 / 22 | 19 | feet 9.10, hand 30.88 / 57.94, worst 57.29 | 208.1 / 52.2 | 48.2 (2), 21 | file has missing linked library and 446 missing images (not needed); spine is torso/hips/chest only; deform bones follow tweak bones; 2 updates per step at 19 ms each; large corrections count |
| mrb | 133 (107 deform, 20 with custom shape) | 9884 | 6.60 / 7.59 | 18 / 22 | 8 | feet 0.05, hand 34.23 / 83.17, worst 94.07 | 175.1 / 115.5 | 20.4 (2), 49 | file does not open as a whole in this build (data blocks read) [Corrected after review: a bug of the build, not of the file]; spine of two bones; IK/FK switch is a bone transform; many errors remain [Corrected after review: the translation was written to the locked `hips`; `bodyRoot` fixes it, 16 / 65 / 62 mm left, mostly a real coupling] |

Part 1 for comparison (Rigify meta-rig generated here, 706 bones, 100k stand-in mesh, one update per step): rig update about 2.5 ms, full step about 6 to 9 ms, feet 0.07 mm, hand 0.19/0.37 mm, worst joint 0.001 mm.

How to read the error columns: 'worst joint' compares every one of the 20 body joints with the solver, so it includes joints whose control pivot is not where the deform bone is (see Walls). The drag columns of D3 and D5 in the per-rig tables also include the solver's own tracking error (the hips target is a crouch scaled with the leg length and can be out of reach); the write-back column is the one that measures the rig.

## Plain game skeleton (FBX, local measurement only)

Licence as stated next to the files: not recorded; measured locally, the file and its raw results are not included.

### a. Inventory

| item | value |
|---|---|
| Blender version the file was saved with | n/a (FBX, no .blend) |
| opened by | import_scene.fbx |
| armature objects in the file | root (67 bones) |
| character armature used | root: 67 bones, 67 deform, 0 non-deform, 0 with a custom shape (likely controls), 0 prefixed helper bones (MCH/ORG/DEF/...) |
| constraints / drivers | 0 constraints, 0 drivers |
| drivers that need scripts or fail without them | 0 python-expression drivers, 0 invalid drivers |
| text datablocks | none |
| character meshes (armature modifier or parented) | 4 objects, 35972 vertices as evaluated by the depsgraph (viewport settings); subdivision: none |
| linked libraries / missing files | no linked libraries; missing image files: 0 of 0 |
| object transform | scale [0.01, 0.01, 0.01], rotation [0.0, -0.0, 0.0] deg |

### b. Rig cost

One pose update after changing one control (`view_layer.update()`), 300 repetitions, limbs in FK: armature only median 0.27 ms, p95 0.31 ms; with the character's real meshes evaluated (35972 vertices, first vertex of each mesh read to force the evaluation) median 0.30 ms, p95 0.38 ms. Check that the meshes really deform: largest vertex shift after a big hand rotation 9.744 (scene units). Headless: no drawing.

### c. Guessing the rig description

The generic guesser (`guess.py`, same code for every rig) resolved 22 of 22 body joints to a deform bone; 22 joints were right in both deform bone and control with no help; 0 needed a correction (table). Strict count: anything I only got right after looking at the rig counts as a correction. Guess time 1 ms.

Guessed root/torso control: rotation `pelvis`, translation `pelvis`, world root `None`. Guessed switch properties: none found.

No corrections.

Kinds of knowledge: none.

### d. Write-back accuracy

All write-back tests start from the true rest pose (all pose bone transforms zero; the skeleton is built from the rest pose); the file's own pose is restored at the end.

| drag | mesh | updates per step | feet+toes mean / max | dragged mean / max | worst joint mean / max | pinned hands max | step ms median / p95 | steps/s |
|---|---|---|---|---|---|---|---|---|
| D1 | real meshes | 1.0 | 0.01 / 0.01 | 0.31 / 0.65 | 0.00 / 0.00 | - | 3.8 / 7.5 | 260 |
| D3 | real meshes | 1.0 | 0.05 / 0.15 | 7.50 / 13.74 | 0.00 / 0.00 | - | 4.1 / 6.4 | 243 |
| D5 | real meshes | 1.0 | 0.02 / 0.03 | 4.96 / 11.37 | 0.00 / 0.00 | 0.01 | 5.4 / 8.1 | 184 |
| D1 | no mesh evaluation [Corrected after review: hid nothing, same as with meshes] | 1.0 | 0.01 / 0.01 | 0.31 / 0.65 | 0.00 / 0.00 | - | 3.8 / 8.7 | 261 |
| D5 | no mesh evaluation [Corrected after review: hid nothing, same as with meshes] | 1.0 | 0.02 / 0.03 | 4.96 / 11.37 | 0.00 / 0.00 | 0.01 | 6.1 / 8.6 | 163 |

Worst joints in D3 (max mm): foot_R 0.002, toe_R 0.002, shin_R 0.001, hips 0.0, spine1 0.0. Rest baseline (deform bone heads vs the skeleton at rest): max 0.00 mm at hand_R.

### e. Full step cost

Hand drag D1 with the real meshes: median 3.8 ms per step (260 steps/s), solve 2.87 ms, write 0.51 ms, rig update(s) with mesh evaluation 0.42 ms, 1 rig update(s) per step. Without mesh evaluation [Corrected after review: this did not hide the meshes, so it is a repeat run]: 3.8 ms. Headless; excludes drawing.

### f. Nothing added

Bones 67 -> 67, constraints 0 -> 0, drivers 0 -> 0, bone collections 0 -> 0; identical (names of bones and constraints, custom property keys on bones, object and armature): yes; custom property values restored: True.

### Notes

FBX imported with the Python importer (the armature object carries scale 0.01, the bones are in centimetres; the skeleton is built in world space so this needed no special code). 67 bones, none of them controls: the deform bone is its own control, so the guess is trivial and the 'rig' is just a hierarchy. Four LOD meshes of the same body are all visible (35,972 vertices in total); only 0.04 ms of the 0.30 ms update is mesh deformation, 67 bones skin fast even on 36k vertices (the vertices do move: largest shift 9.7 units = 9.7 cm after a big hand rotation). The first run with the part 1 settings failed the crouch badly (hips error mean 96 mm, max 199 mm, observed during development, no JSON kept) because the joint limit boxes of part 1 assume Rigify bone roll (X lateral); after the rest frames of the rotation vectors were rebuilt from the bone direction and the character's lateral axis (`writer.build_skeleton`) the crouch matched the solver's own limit (7.5 mm mean, 13.7 mm max, the solver's tracking error). Write-back of the hand drag: 0.31 mm mean / 0.65 mm max, feet 0.01 mm. Worst joint 0.001 mm: when the control is the deform bone and its parents are plain bones the write-back is exact and needs one update per step.

## animation_fundamental_rigs_release_01 / sky.blend

Licence as stated next to the files: LICENSE.txt in the folder (and a text block in the file): Creative Commons Attribution-ShareAlike 4.0, attribution to Blender Cloud (cloud.blender.org).

### a. Inventory

| item | value |
|---|---|
| Blender version the file was saved with | 2.81.3 |
| opened by | wm.open_mainfile |
| armature objects in the file | RIG-Sky (151 bones) |
| character armature used | RIG-Sky: 151 bones, 52 deform, 99 non-deform, 57 with a custom shape (likely controls), 18 prefixed helper bones (MCH/ORG/DEF/...) |
| constraints / drivers | 89 constraints, 41 drivers |
| drivers that need scripts or fail without them | 0 python-expression drivers, 4 invalid drivers (e.g. pose.bones["scarf_neck"].constraints["Copy Location"].influence) |
| text datablocks | LICENSE (6 lines), RetopoFlow_log (1 lines) |
| character meshes (armature modifier or parented) | 31 objects, 11368 vertices as evaluated by the depsgraph (viewport settings); subdivision: Subdivision viewport 1 / render 2 |
| linked libraries / missing files | no linked libraries; missing image files: 1 of 1 |
| object transform | scale [1.0, 1.0, 1.0], rotation [0.0, -0.0, 0.0] deg |

### b. Rig cost

One pose update after changing one control (`view_layer.update()`), 300 repetitions, limbs in FK: armature only median 3.39 ms, p95 4.63 ms; with the character's real meshes evaluated (10860 vertices, first vertex of each mesh read to force the evaluation) median 4.54 ms, p95 5.61 ms. Check that the meshes really deform: largest vertex shift after a big hand rotation 0.133 (scene units). Headless: no drawing.

### c. Guessing the rig description

The generic guesser (`guess.py`, same code for every rig) resolved 22 of 22 body joints to a deform bone; 21 joints were right in both deform bone and control with no help; 2 needed a correction (table). Strict count: anything I only got right after looking at the rig counts as a correction. Guess time 3 ms.

Guessed root/torso control: rotation `hips`, translation `hips`, world root `master`. Guessed switch properties: arm_L: IK_hand.L [IK], leg_L: IK_foot.L [IK], arm_R: IK_hand.R [IK], leg_R: IK_foot.R [IK].

| joint | what | guessed | final (hand-written) | kind of knowledge | why |
|---|---|---|---|---|---|
| hips | control | hips | torso | hierarchy | the spine chain (spine1_master) hangs off torso_assistant, not off the hips bone; only torso carries rotation and translation of both pelvis and spine |
| hips | translation control | hips | torso | hierarchy |  |

Kinds of knowledge: hierarchy: 2.

### d. Write-back accuracy

IK/FK switch properties found by the guesser: arm_L: `IK_hand.L[IK]` default 0.0, FK value 0.0; leg_L: `IK_foot.L[IK]` default 1.0, FK value 0.0 (the limb is in IK by default); arm_R: `IK_hand.R[IK]` default 0.0, FK value 0.0; leg_R: `IK_foot.R[IK]` default 1.0, FK value 0.0 (the limb is in IK by default). For the FK tests these property values were set to the FK value and restored afterwards (property values only; nothing added or removed).

All write-back tests start from the true rest pose (all pose bone transforms zero; the skeleton is built from the rest pose); the file's own pose is restored at the end.

| drag | mesh | updates per step | feet+toes mean / max | dragged mean / max | worst joint mean / max | pinned hands max | step ms median / p95 | steps/s |
|---|---|---|---|---|---|---|---|---|
| D1 | real meshes | 2.0 | 0.02 / 0.07 | 0.97 / 1.31 | 0.70 / 1.07 | - | 14.9 / 17.2 | 67 |
| D3 | real meshes | 2.0 | 0.70 / 1.53 | 30.40 / 47.32 | 0.22 / 3.06 | - | 14.7 / 18.7 | 68 |
| D5 | real meshes | 2.0 | 0.04 / 0.06 | 13.75 / 26.42 | 0.80 / 1.47 | 1.73 | 15.4 / 17.9 | 65 |
| D1 | no mesh evaluation [Corrected after review: hid nothing, same as with meshes] | 2.0 | 0.02 / 0.07 | 0.97 / 1.31 | 0.70 / 1.07 | - | 11.1 / 12.2 | 90 |
| D5 | no mesh evaluation [Corrected after review: hid nothing, same as with meshes] | 2.0 | 0.04 / 0.06 | 13.75 / 26.42 | 0.80 / 1.47 | 1.73 | 13.3 / 15.9 | 75 |

Worst joints in D3 (max mm): hand_R 3.06, hand_L 3.053, farm_R 1.604, farm_L 1.6, toe_L 0.037. Rest baseline (deform bone heads vs the skeleton at rest): max 0.00 mm at toe_L.

**Limbs in IK** (switch properties set to IK, hands and feet written to the IK controls, elbows and knees to the pole controls, rest as FK):

| drag | updates per step | feet+toes mean / max | dragged mean / max | worst joint mean / max | step ms median | IK targets |
|---|---|---|---|---|---|---|
| D1 | 2.0 | 0.00 / 0.00 | 0.32 / 1.10 | 0.47 / 0.85 | 13.3 | foot_L: IK_instep.L / pole knee_pole.L; foot_R: IK_instep.R / pole knee_pole.R; hand_L: IK_hand.L / pole elbow_pole.L; hand_R: IK_hand.R / pole elbow_pole.R |
| D3 | 2.0 | 0.00 / 0.00 | 30.40 / 47.32 | 4.59 / 5.73 | 13.4 | foot_L: IK_instep.L / pole knee_pole.L; foot_R: IK_instep.R / pole knee_pole.R; hand_L: IK_hand.L / pole elbow_pole.L; hand_R: IK_hand.R / pole elbow_pole.R |
| D5 | 2.0 | 0.00 / 0.00 | 13.75 / 26.42 | 1.92 / 3.18 | 15.8 | foot_L: IK_instep.L / pole knee_pole.L; foot_R: IK_instep.R / pole knee_pole.R; hand_L: IK_hand.L / pole elbow_pole.L; hand_R: IK_hand.R / pole elbow_pole.R |

### e. Full step cost

Hand drag D1 with the real meshes: median 14.9 ms per step (67 steps/s), solve 3.25 ms, write 0.78 ms, rig update(s) with mesh evaluation 10.73 ms, 2 rig update(s) per step. Without mesh evaluation [Corrected after review: this did not hide the meshes, so it is a repeat run]: 11.1 ms. Headless; excludes drawing.

### f. Nothing added

Bones 151 -> 151, constraints 89 -> 89, drivers 41 -> 41, bone collections 16 -> 16; identical (names of bones and constraints, custom property keys on bones, object and armature): yes; custom property values restored: True.

### Notes

Small cartoon character (about 1.1 m high; the drags are scaled by the leg length). Rig made of `DEF_` bones that copy `FK_` or `IK_` chains (constraints with drivers on a custom property `IK` stored on the IK hand/foot control); the animator-facing controls have custom shapes. The legs are in IK by default (IK = 1), the arms in FK (IK = 0); for the FK tests the leg properties were set to 0 and restored. The deform bone `DEF_foot` has no deform flag (the toes do), the guesser falls back to non-deform bones for a role with no deform candidate. The only correction: the pelvis. The deform `hips` bone is the child of a master bone that copies a point under `torso_assistant`, and the spine chain hangs off `torso_assistant`, not off `hips`: writing the hips control rotated only the legs and the spine joints came out 2 to 33 mm off (first run without override). With `torso` as the hips control the worst joint is 0.2 mm mean / 3.1 mm max in the crouch. Four drivers are invalid (scarf bones), no python drivers. Two rig updates per step because the FK controls have parents with constraints (`FK_upperarm_master` copies a point bone); the update itself costs 3.4 ms, so the full step is about 14 to 15 ms. **Limbs left in IK** (all four limbs set to IK; hands and feet written to `IK_hand`/`IK_instep` controls, elbows and knees to the pole controls found from the IK constraints): hand drag 0.32 mm mean / 1.1 mm max, feet 0.00 mm (the IK controls hold the pins exactly), worst joint 0.5 mm in D1 and 4.6 mm mean / 5.7 mm max in the crouch: the knee and elbow poles are placed along the solver's bend direction and the constraints' own pole angles (-90 and -180 degrees on this rig) are not modelled, which is probably where the few mm come from (not isolated). This is the only rig where IK mode works within a few mm.

## Rain v2 / rain_v2.1.blend

Licence as stated next to the files: no licence file in the folder; a text block named License inside the file says 'Rain Rig - CC-BY - cloud.blender.org'.

### a. Inventory

| item | value |
|---|---|
| Blender version the file was saved with | 2.90 [Corrected after review: first report said 'n/a (FBX, no .blend)'; it is a .blend] |
| opened by | libraries.load (data blocks only) |
| armature objects in the file | RIG-rain (2216 bones) |
| character armature used | RIG-rain: 2216 bones, 395 deform, 1821 non-deform, 1490 with a custom shape (likely controls), 392 prefixed helper bones (MCH/ORG/DEF/...) |
| constraints / drivers | 2787 constraints, 519 drivers |
| drivers that need scripts or fail without them | 0 python-expression drivers, 1 invalid drivers (e.g. pose.bones["DEF-Spine3"].bbone_easeout) |
| text datablocks | cloudrig.py (1122 lines), License (3 lines), rain.py (103 lines) |
| character meshes (armature modifier or parented) | 20 objects, 50849 vertices as evaluated by the depsgraph (viewport settings); subdivision: Subdivision viewport 0 / render 1; Subdivision viewport 0 / render 2; Subdivision viewport 1 / render 1 (off in viewport); Subdivision viewport 2 / render 1 (off in viewport) |
| linked libraries / missing files | rain_v2.1.blend (found) [Corrected after review: this is the file itself, not a linked library]; missing image files: 0 of 19 |
| object transform | scale [1.0, 1.0, 1.0], rotation [0.0, -0.0, 0.0] deg |

### b. Rig cost

One pose update after changing one control (`view_layer.update()`), 300 repetitions, limbs in FK: armature only median 17.02 ms, p95 20.60 ms; with the character's real meshes evaluated (38501 vertices, first vertex of each mesh read to force the evaluation) median 16.50 ms, p95 19.39 ms. Check that the meshes really deform: largest vertex shift after a big hand rotation 0.138 (scene units). Headless: no drawing.

### c. Guessing the rig description

The generic guesser (`guess.py`, same code for every rig) resolved 22 of 22 body joints to a deform bone; 13 joints were right in both deform bone and control with no help; 9 needed a correction (table). Strict count: anything I only got right after looking at the rig counts as a correction. Guess time 29 ms.

Guessed root/torso control: rotation `STR-Spine1`, translation `ROOT_Child`, world root `ROOT`. Guessed switch properties: arm_L: Properties_IKFK [ik_arm_left], leg_L: Properties_IKFK [ik_leg_left], arm_R: Properties_IKFK [ik_arm_right], leg_R: Properties_IKFK [ik_leg_right].

| joint | what | guessed | final (hand-written) | kind of knowledge | why |
|---|---|---|---|---|---|
| hips | control | STR-Spine1 | MSTR-Pelvis | hierarchy | spine chain hangs off MSTR-Pelvis, thighs off MSTR-Hips |
| spine1 | control | STR-Spine1 | FK-Spine | fewer controls than joints | 3 FK controls (Spine, RibCage, Chest) for 4 deform joints; the DEF chain follows STR bones through Stretch To |
| spine2 | control | STR-Spine1 | FK-RibCage | fewer controls than joints |  |
| spine3 | control | STR-Spine1 | FK-Chest | fewer controls than joints |  |
| neck | control | STR-Spine1 | FK-Neck | stretch or bendy |  |
| clav_L | control | FK-Chest_Child | MSTR-Clavicle.L | stretch or bendy |  |
| clav_R | control | FK-Chest_Child | MSTR-Clavicle.R | stretch or bendy |  |
| farm_L | control | FK-Upperarm.L | FK-Forearm.L | stretch or bendy | the DEF forearm is driven through STR bones; walking up the parents reaches the upper arm control first |
| farm_R | control | FK-Upperarm.R | FK-Forearm.R | stretch or bendy |  |

Kinds of knowledge: fewer controls than joints: 3, hierarchy: 1, stretch or bendy: 5.

### d. Write-back accuracy

IK/FK switch properties found by the guesser: arm_L: `Properties_IKFK[ik_arm_left]` default 1.0, FK value 0.0 (the limb is in IK by default); leg_L: `Properties_IKFK[ik_leg_left]` default 1.0, FK value 0.0 (the limb is in IK by default); arm_R: `Properties_IKFK[ik_arm_right]` default 1.0, FK value 0.0 (the limb is in IK by default); leg_R: `Properties_IKFK[ik_leg_right]` default 1.0, FK value 0.0 (the limb is in IK by default). For the FK tests these property values were set to the FK value and restored afterwards (property values only; nothing added or removed).

All write-back tests start from the true rest pose (all pose bone transforms zero; the skeleton is built from the rest pose); the file's own pose is restored at the end.

| drag | mesh | updates per step | feet+toes mean / max | dragged mean / max | worst joint mean / max | pinned hands max | step ms median / p95 | steps/s |
|---|---|---|---|---|---|---|---|---|
| D1 | real meshes | 2.0 | 2.17 / 3.21 | 24.77 / 45.10 | 24.70 / 44.81 | - | 43.3 / 49.7 | 23 |
| D3 | real meshes | 2.0 | 29.86 / 38.18 | 28.05 / 39.10 | 31.55 / 45.99 | - | 45.9 / 55.0 | 22 |
| D5 | real meshes | 2.0 | 9.67 / 16.91 | 12.34 / 19.65 | 16.26 / 22.99 | 23.01 | 49.1 / 57.7 | 20 |
| D1 | no mesh evaluation [Corrected after review: hid nothing, same as with meshes] | 2.0 | 2.17 / 3.21 | 24.77 / 45.10 | 24.70 / 44.81 | - | 51.9 / 65.0 | 19 |
| D5 | no mesh evaluation [Corrected after review: hid nothing, same as with meshes] | 2.0 | 9.67 / 16.91 | 12.34 / 19.65 | 16.26 / 22.99 | 23.01 | 51.2 / 62.1 | 20 |

Worst joints in D3 (max mm): hand_L 45.994, farm_L 41.837, uarm_L 38.213, shin_R 38.008, foot_R 37.957. Rest baseline (deform bone heads vs the skeleton at rest): max 0.12 mm at farm_R.

**Limbs in IK** (switch properties set to IK, hands and feet written to the IK controls, elbows and knees to the pole controls, rest as FK):

| drag | updates per step | feet+toes mean / max | dragged mean / max | worst joint mean / max | step ms median | IK targets |
|---|---|---|---|---|---|---|
| D1 | 2.0 | 0.77 / 0.77 | 0.18 / 0.40 | 41.05 / 63.38 | 63.1 | foot_L: MSTR-Foot.L / pole IK-Pole-Shin.L; foot_R: MSTR-Foot.R / pole IK-Pole-Shin.R; hand_L: IK-Hand.L / pole IK-Pole-Forearm.L; hand_R: IK-Hand.R / pole IK-Pole-Forearm.R |
| D3 | 2.0 | 0.91 / 1.13 | 28.05 / 39.10 | 30.71 / 38.21 | 78.1 | foot_L: MSTR-Foot.L / pole IK-Pole-Shin.L; foot_R: MSTR-Foot.R / pole IK-Pole-Shin.R; hand_L: IK-Hand.L / pole IK-Pole-Forearm.L; hand_R: IK-Hand.R / pole IK-Pole-Forearm.R |
| D5 | 2.0 | 0.74 / 0.77 | 12.34 / 19.65 | 33.61 / 50.06 | 88.8 | foot_L: MSTR-Foot.L / pole IK-Pole-Shin.L; foot_R: MSTR-Foot.R / pole IK-Pole-Shin.R; hand_L: IK-Hand.L / pole IK-Pole-Forearm.L; hand_R: IK-Hand.R / pole IK-Pole-Forearm.R |

### e. Full step cost

Hand drag D1 with the real meshes: median 43.3 ms per step (23 steps/s), solve 4.98 ms, write 1.50 ms, rig update(s) with mesh evaluation 36.76 ms, 2 rig update(s) per step. Without mesh evaluation [Corrected after review: this did not hide the meshes, so it is a repeat run]: 51.9 ms. Headless; excludes drawing.

### f. Nothing added

Bones 2216 -> 2216, constraints 2787 -> 2787, drivers 519 -> 519, bone collections 59 -> 59; identical (names of bones and constraints, custom property keys on bones, object and armature): yes; custom property values restored: True.

### Notes

CloudRig-style rig (the rig description texts `cloudrig.py` and `rain.py` were not run). 2216 bones, 2787 constraints, 519 drivers (no python expressions, one invalid driver); a single rig update costs 17 ms, which alone limits the loop to about 60 per second, and the write needs two (about 43 to 49 ms per step with the real meshes, 20 to 23 steps/s). `File > Open` fails in this build with 'Corrupt .blend file, unexpected data size' (file saved by Blender 2.90, gzip compressed; a decompressed copy fails the same way) [Corrected after review: a bug of the build with Toolbar editor blocks; `rain_v2.1.blend1` opens]; the objects and texts were read with `bpy.data.libraries.load` instead, which brings in no scene, no collections visibility and no UI. Deform bones are driven through stretch (`Stretch To`) and parent chains, not through Copy constraints: the generic trace found the FK controls for the limbs through the parent chain and custom shapes, but not for the forearm (it stopped at the upper arm), the clavicle, the neck and the spine. The spine has three FK controls (Spine, RibCage, Chest) for four deform joints and their pivots are between the deform joints (FK-Spine at z 0.91, DEF-Spine1 at 0.82): rotating a control about its own pivot cannot reproduce a rotation about the joint, which shows as 25 mm (mean) to 45 mm (max) errors for spine3 and everything above it in the hand drag. [Corrected after review: the pivot is not the cause. Location residuals on unlocked controls (`MSTR-Pelvis`, `STR-Spine2/3`, `STR-Spine5`, `STR-Head`, `MSTR-Clavicle.L/R`) bring the trunk to 0.0 mm and the worst joint to 5.9 / 12.2 / 14.1 mm.] The IK/FK properties are found (`Properties_IKFK`: `ik_arm_left`, ...), all four limbs are in IK by default and the FK value is 0. IK mode: hand drag 0.18 mm mean / 0.40 mm max for the hand itself, but the spine error remains (worst joint 41 mm mean / 63 mm max).

## Fantasy Cartoon Character / cartoon_character.blend

Licence as stated next to the files: BLENDSWAP_LICENSE.txt in the folder: Creative Commons Attribution 3.0 (Blend Swap licence text, 'Fantasy Cartoon Character' by Shados).

### a. Inventory

| item | value |
|---|---|
| Blender version the file was saved with | 2.63.0 |
| opened by | wm.open_mainfile |
| armature objects in the file | rig (384 bones) |
| character armature used | rig: 384 bones, 126 deform, 258 non-deform, 77 with a custom shape (likely controls), 259 prefixed helper bones (MCH/ORG/DEF/...) |
| constraints / drivers | 221 constraints, 69 drivers |
| drivers that need scripts or fail without them | 0 python-expression drivers, 0 invalid drivers |
| text datablocks | rig_ui.py (688 lines) |
| character meshes (armature modifier or parented) | 1 objects, 10567 vertices as evaluated by the depsgraph (viewport settings); subdivision: none |
| linked libraries / missing files | no linked libraries; missing image files: 5 of 6 |
| object transform | scale [1.0, 1.0, 1.0], rotation [0.0, -0.0, 0.0] deg |

### b. Rig cost

One pose update after changing one control (`view_layer.update()`), 300 repetitions, limbs in FK: armature only median 5.43 ms, p95 8.10 ms; with the character's real meshes evaluated (10567 vertices, first vertex of each mesh read to force the evaluation) median 5.80 ms, p95 7.61 ms. Check that the meshes really deform: largest vertex shift after a big hand rotation 0.194 (scene units). Headless: no drawing.

### c. Guessing the rig description

The generic guesser (`guess.py`, same code for every rig) resolved 21 of 22 body joints to a deform bone; 14 joints were right in both deform bone and control with no help; 10 needed a correction (table). Strict count: anything I only got right after looking at the rig counts as a correction. Guess time 6 ms.

Guessed root/torso control: rotation `MCH-hips.flex`, translation `torso`, world root `root`. Guessed switch properties: arm_L: hand_ik.L [ikfk_switch], leg_L: foot_ik.L [ikfk_switch], arm_R: hand_ik.R [ikfk_switch], leg_R: foot_ik.R [ikfk_switch].

| joint | what | guessed | final (hand-written) | kind of knowledge | why |
|---|---|---|---|---|---|
| spine2 | deform bone | None | ['DEF-ribs', 'head'] | name | 'ribs' was excluded as a spine word; the rig has only DEF-spine and DEF-ribs between hips and neck, so spine3 is a virtual joint in the middle of DEF-ribs (no degrees of freedom) |
| spine3 | deform bone | ['LOOK-spine', 'head'] | ['DEF-ribs', 'mid'] | fewer bones than joints |  |
| hips | control | MCH-hips.flex | hips | constraint-driven helper |  |
| spine1 | control | MCH-spine.flex | spine | constraint-driven helper |  |
| spine2 | control | DEF-ribs | ribs | constraint-driven helper | 'ribs' was excluded as a spine word; the rig has only DEF-spine and DEF-ribs between hips and neck, so spine3 is a virtual joint in the middle of DEF-ribs (no degrees of freedom) |
| spine3 | control | MCH-spine.flex | None | fewer bones than joints |  |
| neck | control | MCH-neck | neck | constraint-driven helper |  |
| head | control | MCH-head.001 | head | constraint-driven helper |  |
| foot_L | control | MCH-foot.L | foot.L | constraint-driven helper |  |
| foot_R | control | MCH-foot.R | foot.R | constraint-driven helper |  |

Kinds of knowledge: constraint-driven helper: 7, fewer bones than joints: 2, name: 1.

### d. Write-back accuracy

IK/FK switch properties found by the guesser: arm_L: `hand_ik.L[ikfk_switch]` default 1.0, FK value 0.0 (the limb is in IK by default); leg_L: `foot_ik.L[ikfk_switch]` default 1.0, FK value 0.0 (the limb is in IK by default); arm_R: `hand_ik.R[ikfk_switch]` default 1.0, FK value 0.0 (the limb is in IK by default); leg_R: `foot_ik.R[ikfk_switch]` default 1.0, FK value 0.0 (the limb is in IK by default). For the FK tests these property values were set to the FK value and restored afterwards (property values only; nothing added or removed).

All write-back tests start from the true rest pose (all pose bone transforms zero; the skeleton is built from the rest pose); the file's own pose is restored at the end.

| drag | mesh | updates per step | feet+toes mean / max | dragged mean / max | worst joint mean / max | pinned hands max | step ms median / p95 | steps/s |
|---|---|---|---|---|---|---|---|---|
| D1 | real meshes | 2.0 | 2.25 / 4.66 | 2.72 / 5.02 | 2.60 / 4.70 | - | 16.9 / 20.5 | 59 |
| D3 | real meshes | 2.0 | 94.42 / 116.92 | 88.54 / 111.95 | 94.53 / 117.31 | - | 17.6 / 22.5 | 57 |
| D5 | real meshes | 2.0 | 33.14 / 60.30 | 31.45 / 58.40 | 33.92 / 61.45 | 61.45 | 26.7 / 46.8 | 37 |
| D1 | no mesh evaluation [Corrected after review: hid nothing, same as with meshes] | 2.0 | 2.25 / 4.66 | 2.72 / 5.02 | 2.60 / 4.70 | - | 26.2 / 61.1 | 38 |
| D5 | no mesh evaluation [Corrected after review: hid nothing, same as with meshes] | 2.0 | 33.14 / 60.30 | 31.45 / 58.40 | 33.92 / 61.45 | 61.45 | 28.5 / 55.0 | 35 |

Worst joints in D3 (max mm): hand_L 117.311, farm_L 117.03, hips 116.804, spine1 116.804, spine2 116.804. Rest baseline (deform bone heads vs the skeleton at rest): max 0.00 mm at toe_L.

**Limbs in IK** (switch properties set to IK, hands and feet written to the IK controls, elbows and knees to the pole controls, rest as FK):

| drag | updates per step | feet+toes mean / max | dragged mean / max | worst joint mean / max | step ms median | IK targets |
|---|---|---|---|---|---|---|
| D1 | 2.0 | 0.34 / 0.73 | 287.78 / 427.58 | 298.47 / 492.05 | 26.6 | hand_L: hand_ik.L / pole upper_arm_pole.L; hand_R: hand_ik.R / pole upper_arm_pole.R; foot_L: foot_ik.L / pole thigh_pole.L; foot_R: foot_ik.R / pole thigh_pole.R |
| D3 | 2.0 | 0.45 / 1.05 | 88.54 / 111.95 | 300.02 / 431.06 | 26.7 | hand_L: hand_ik.L / pole upper_arm_pole.L; hand_R: hand_ik.R / pole upper_arm_pole.R; foot_L: foot_ik.L / pole thigh_pole.L; foot_R: foot_ik.R / pole thigh_pole.R |
| D5 | 2.0 | 0.03 / 0.06 | 31.45 / 58.40 | 38.96 / 60.30 | 25.7 | hand_L: hand_ik.L / pole upper_arm_pole.L; hand_R: hand_ik.R / pole upper_arm_pole.R; foot_L: foot_ik.L / pole thigh_pole.L; foot_R: foot_ik.R / pole thigh_pole.R |

### e. Full step cost

Hand drag D1 with the real meshes: median 16.9 ms per step (59 steps/s), solve 2.95 ms, write 0.78 ms, rig update(s) with mesh evaluation 12.95 ms, 2 rig update(s) per step. Without mesh evaluation [Corrected after review: this did not hide the meshes, so it is a repeat run]: 26.2 ms. Headless; excludes drawing.

### f. Nothing added

Bones 384 -> 384, constraints 221 -> 221, drivers 69 -> 69, bone collections 20 -> 20; identical (names of bones and constraints, custom property keys on bones, object and armature): yes; custom property values restored: True.

### Notes

Old Rigify (file saved with 2.63, `rig_ui.py` text block not run). Deform bones are parented to ORG bones that copy FK or IK helpers through Copy Transforms with a driven influence (`ikfk_switch` on `hand_ik.L`, found by the guesser; all limbs default to IK, FK value 0). Between hips and neck there are only two deform bones (`DEF-spine`, `DEF-ribs`; the guesser also saw `LOOK-spine`, a deform copy, and excluded 'ribs' as a spine word): the third spine joint is a virtual joint in the middle of `DEF-ribs`, without degrees of freedom of its own. The torso controls are `torso`, `hips`, `spine`, `ribs` with pivots at z 1.13 while the deform hips joint is at 0.99: the hand drag (small hip motion) is accurate (2.7 mm mean, 5.0 max; feet 2.3 mm), but the crouch rotates the pelvis about the wrong pivot and the worst joint is 94 mm mean / 117 mm max, feet 94/117 mm. [Corrected after review: the fix is to move the unlocked `torso` by the hips residual, no extra update; then 1.2 / 3.0 / 2.5 mm, feet within 0.7 mm.] IK mode: feet hold (0.3 mm) but the hands fail (288 mm mean in D1); the IK tips are `MCH-forearm_ik` bones, probably the IK control is not a rigid parent of the IK target as the writer assumes; not investigated further. [Corrected after review: these failures look like the same root and target mistakes as in FK mode; still not investigated.]

## Game character rig (local measurement only) / game-character.blend

Licence as stated next to the files: no licence file in the folder; the folder name says CC-BY and the file has a readme.txt text block (no licence text). The model is a game-company character: used for local measurements only; no files and no pictures of it were copied into the spike folder (only logs and numbers).

### a. Inventory

| item | value |
|---|---|
| Blender version the file was saved with | 2.81.16 |
| opened by | wm.open_mainfile |
| armature objects in the file | the character armature plus several small prop and outfit armatures (not used) |
| character armature used | rig.gamechar: 683 bones, 199 deform, 484 non-deform, 224 with a custom shape (likely controls), 433 prefixed helper bones (MCH/ORG/DEF/...) |
| constraints / drivers | 576 constraints, 53 drivers |
| drivers that need scripts or fail without them | 0 python-expression drivers, 0 invalid drivers |
| text datablocks | pbg-4.py (4323 lines), readme.txt (9 lines), space_topbar.py (785 lines), Text (1 lines) |
| character meshes (armature modifier or parented) | 168 objects, 505300 vertices as evaluated by the depsgraph (viewport settings); subdivision: Subdivision viewport 1 / render 1 (off in viewport); Subdivision viewport 1 / render 2 (off in viewport); Subdivision viewport 2 / render 2 (off in viewport); Subsurf viewport 1 / render 1 (off in viewport) |
| linked libraries / missing files | library.blend (MISSING); missing image files: 446 of 448 |
| object transform | scale [1.0, 1.0, 1.0], rotation [0.0, -0.0, 0.0] deg |

### b. Rig cost

One pose update after changing one control (`view_layer.update()`), 300 repetitions, limbs in FK: armature only median 18.63 ms, p95 30.35 ms; with the character's real meshes evaluated (25855 vertices, first vertex of each mesh read to force the evaluation) median 19.91 ms, p95 33.19 ms. Check that the meshes really deform: largest vertex shift after a big hand rotation 0.143 (scene units). Headless: no drawing.

### c. Guessing the rig description

The generic guesser (`guess.py`, same code for every rig) resolved 22 of 22 body joints to a deform bone; 5 joints were right in both deform bone and control with no help; 19 needed a correction (table). Strict count: anything I only got right after looking at the rig counts as a correction. Guess time 12 ms.

Guessed root/torso control: rotation `tweak_spine`, translation `torso`, world root `root`. Guessed switch properties: arm_L: MCH-upper_arm_parent.L [IK/FK], arm_R: MCH-upper_arm_parent.R [IK/FK], leg_L: MCH-thigh_parent.L [IK/FK], leg_R: MCH-thigh_parent.R [IK/FK].

| joint | what | guessed | final (hand-written) | kind of knowledge | why |
|---|---|---|---|---|---|
| spine3 | deform bone | ['DEF-spine.004', 'head'] | ['DEF-spine.003', 'head'] | name |  |
| neck | deform bone | ['DEF-spine.005', 'head'] | ['DEF-spine.004', 'head'] | name |  |
| hips | control | tweak_spine | hips | fewer controls than joints | only the controls torso, hips and chest exist for the whole spine; the deform spine chain is blended between hips and chest by helper bones |
| spine1 | control | tweak_spine.001 | hips | fewer controls than joints |  |
| spine2 | control | tweak_spine.002 | chest | fewer controls than joints |  |
| spine3 | control | tweak_spine.004 | chest | fewer controls than joints |  |
| neck | control | tweak_spine.005 | neck | constraint-driven helper |  |
| uarm_L | control | upper_arm_tweak.L | upper_arm_fk.L | stretch or bendy | the deform bone follows the tweak bone; the FK control is the one that moves the chain |
| farm_L | control | forearm_tweak.L | forearm_fk.L | stretch or bendy |  |
| hand_L | control | hand_tweak.L | hand_fk.L | stretch or bendy |  |
| thigh_L | control | thigh_tweak.L | thigh_fk.L | stretch or bendy |  |
| shin_L | control | shin_tweak.L | shin_fk.L | stretch or bendy |  |
| foot_L | control | foot_tweak.L | foot_fk.L | stretch or bendy |  |
| uarm_R | control | upper_arm_tweak.R | upper_arm_fk.R | stretch or bendy |  |
| farm_R | control | forearm_tweak.R | forearm_fk.R | stretch or bendy |  |
| hand_R | control | hand_tweak.R | hand_fk.R | stretch or bendy |  |
| thigh_R | control | thigh_tweak.R | thigh_fk.R | stretch or bendy |  |
| shin_R | control | shin_tweak.R | shin_fk.R | stretch or bendy |  |
| foot_R | control | foot_tweak.R | foot_fk.R | stretch or bendy |  |

Kinds of knowledge: constraint-driven helper: 1, fewer controls than joints: 4, name: 2, stretch or bendy: 12.

### d. Write-back accuracy

IK/FK switch properties found by the guesser: arm_L: `MCH-upper_arm_parent.L[IK/FK]` default 0.0, FK value 1.0 (the limb is in IK by default); arm_R: `MCH-upper_arm_parent.R[IK/FK]` default 0.0, FK value 1.0 (the limb is in IK by default); leg_L: `MCH-thigh_parent.L[IK/FK]` default 0.0, FK value 1.0 (the limb is in IK by default); leg_R: `MCH-thigh_parent.R[IK/FK]` default 0.0, FK value 1.0 (the limb is in IK by default). For the FK tests these property values were set to the FK value and restored afterwards (property values only; nothing added or removed).

All write-back tests start from the true rest pose (all pose bone transforms zero; the skeleton is built from the rest pose); the file's own pose is restored at the end.

| drag | mesh | updates per step | feet+toes mean / max | dragged mean / max | worst joint mean / max | pinned hands max | step ms median / p95 | steps/s |
|---|---|---|---|---|---|---|---|---|
| D1 | real meshes | 2.0 | 5.01 / 9.10 | 30.88 / 57.94 | 30.78 / 57.29 | - | 48.2 / 86.9 | 21 |
| D3 | real meshes | 2.0 | 111.94 / 143.24 | 111.02 / 142.03 | 162.48 / 208.08 | - | 57.9 / 108.1 | 17 |
| D5 | real meshes | 2.0 | 32.17 / 52.17 | 32.15 / 52.86 | 38.53 / 52.18 | 38.94 | 86.3 / 153.7 | 12 |
| D1 | no mesh evaluation [Corrected after review: hid nothing, same as with meshes] | 2.0 | 5.01 / 9.10 | 30.88 / 57.94 | 30.78 / 57.29 | - | 48.5 / 88.9 | 21 |
| D5 | no mesh evaluation [Corrected after review: hid nothing, same as with meshes] | 2.0 | 32.17 / 52.17 | 32.15 / 52.86 | 38.53 / 52.18 | 38.94 | 35.1 / 47.4 | 28 |

Worst joints in D3 (max mm): hand_L 208.077, farm_L 207.79, spine3 207.543, neck 207.543, head 207.543. Rest baseline (deform bone heads vs the skeleton at rest): max 0.00 mm at toe_R.

**Limbs in IK** (switch properties set to IK, hands and feet written to the IK controls, elbows and knees to the pole controls, rest as FK):

| drag | updates per step | feet+toes mean / max | dragged mean / max | worst joint mean / max | step ms median | IK targets |
|---|---|---|---|---|---|---|
| D1 | 2.0 | 1.97 / 4.16 | 4.76 / 7.95 | 38.66 / 64.49 | 31.6 | hand_L: hand_ik.L / pole None; hand_R: hand_ik.R / pole None; foot_L: foot_heel_ik.L / pole None; foot_R: foot_heel_ik.R / pole None |
| D3 | 2.0 | 25.37 / 50.75 | 111.02 / 142.03 | 162.24 / 207.54 | 32.1 | hand_L: hand_ik.L / pole None; hand_R: hand_ik.R / pole None; foot_L: foot_heel_ik.L / pole None; foot_R: foot_heel_ik.R / pole None |
| D5 | 2.0 | 8.25 / 12.32 | 32.15 / 52.86 | 45.17 / 61.17 | 33.9 | hand_L: hand_ik.L / pole None; hand_R: hand_ik.R / pole None; foot_L: foot_heel_ik.L / pole None; foot_R: foot_heel_ik.R / pole None |

### e. Full step cost

Hand drag D1 with the real meshes: median 48.2 ms per step (21 steps/s), solve 3.97 ms, write 1.02 ms, rig update(s) with mesh evaluation 42.48 ms, 2 rig update(s) per step. Without mesh evaluation [Corrected after review: this did not hide the meshes, so it is a repeat run]: 48.5 ms. Headless; excludes drawing.

### f. Nothing added

Bones 683 -> 683, constraints 576 -> 576, drivers 53 -> 53, bone collections 25 -> 25; identical (names of bones and constraints, custom property keys on bones, object and armature): yes; custom property values restored: True.

### Notes

Rigify 2.8-era rig with 683 bones, 576 constraints, 53 drivers; the file is gzip compressed (2.81) and opens normally, a linked `library.blend` from the author's add-on folder and 446 of 448 images are missing (not needed for the armature). The text block `pbg-4.py` and others were not run. 168 mesh objects are attached to the rig (505,300 vertices as evaluated with every outfit enabled); only the meshes visible in the file are evaluated in the cost test: 25,855 vertices. Armature update 18.6 ms, with meshes 19.9 ms; two updates per step: 48 ms (hand drag) to 86 ms (four pins). The deform limb bones follow `*_tweak` bones (single Copy Transforms), so the guess stops at the tweak, which does not carry the limb: 12 corrections (stretch or bendy) to reach the `*_fk` controls. The spine is `basic_spine` with only `torso`, `hips` and `chest` controls: spine1 and spine2 share the controls of the ends (4 corrections). The guesser also placed the chest and neck joints one deform bone too high (name-free geometric rule 'top spine bone at or below the shoulder height'). IK/FK is the Rigify property `IK/FK` on `MCH-*_parent` bones (found by the name fallback, its FK value is 1 and the limbs are in IK by default). The write-back is poor: hand drag 31 mm mean / 58 mm max, crouch 112 mm for the feet, because the tweak bones, the pivot-offset controls (`hips` at chest height) and the stretch setup are not reproduced. IK mode: hand drag 4.8 mm mean, feet 2 mm in D1, but 25 to 51 mm in the crouch (no pole targets in the IK chains).

## MrBHead.blend

Licence as stated next to the files: no licence file next to the file (an older MrBHead-CC0.blend1 backup lies beside it, not used); nothing is stated for MrBHead.blend itself.

### a. Inventory

| item | value |
|---|---|
| Blender version the file was saved with | 5.1 [Corrected after review: first report said 'n/a (FBX, no .blend)'; it is a .blend] |
| opened by | libraries.load (data blocks only) |
| armature objects in the file | RIG_mrbhead (133 bones) |
| character armature used | RIG_mrbhead: 133 bones, 107 deform, 26 non-deform, 20 with a custom shape (likely controls), 1 prefixed helper bones (MCH/ORG/DEF/...) |
| constraints / drivers | 73 constraints, 15 drivers |
| drivers that need scripts or fail without them | 0 python-expression drivers, 1 invalid drivers (e.g. pose.bones["R_foot"].constraints["Limit Rotation"].influence) |
| text datablocks | none |
| character meshes (armature modifier or parented) | 4 objects, 9884 vertices as evaluated by the depsgraph (viewport settings); subdivision: Subsurf viewport 0 / render 3; Subsurf viewport 1 / render 3; Subsurf viewport 2 / render 2 |
| linked libraries / missing files | MrBHead.blend (found) [Corrected after review: this is the file itself, not a linked library]; missing image files: 0 of 0 |
| object transform | scale [1.0, 1.0, 1.0], rotation [0.0, -0.0, 0.0] deg |

### b. Rig cost

One pose update after changing one control (`view_layer.update()`), 300 repetitions, limbs in FK: armature only median 6.60 ms, p95 7.23 ms; with the character's real meshes evaluated (9884 vertices, first vertex of each mesh read to force the evaluation) median 7.59 ms, p95 8.67 ms. Check that the meshes really deform: largest vertex shift after a big hand rotation 0.239 (scene units). Headless: no drawing.

### c. Guessing the rig description

The generic guesser (`guess.py`, same code for every rig) resolved 19 of 22 body joints to a deform bone; 18 joints were right in both deform bone and control with no help; 8 needed a correction (table). Strict count: anything I only got right after looking at the rig counts as a correction. Guess time 2 ms.

Guessed root/torso control: rotation `hips`, translation `hips`, world root `root`. Guessed switch properties: none found.

| joint | what | guessed | final (hand-written) | kind of knowledge | why |
|---|---|---|---|---|---|
| spine2 | deform bone | None | ['upperSpine', 'head'] | name | upperSpine copies the rotation of lowerSpine: one control for two bones |
| spine3 | deform bone | ['upperSpine', 'head'] | ['upperSpine', 'mid'] | fewer bones than joints |  |
| clav_L | deform bone | None | ['L_clavice', 'head'] | name | the bone is spelled 'clavice' |
| clav_R | deform bone | None | ['R_clavice', 'head'] | name |  |
| spine2 | control | upperSpine | lowerSpine | fewer controls than joints | upperSpine copies the rotation of lowerSpine: one control for two bones |
| spine3 | control | lowerSpine | None | fewer bones than joints |  |
| clav_L | control | L_clavice | L_clavice | name | the bone is spelled 'clavice' |
| clav_R | control | R_clavice | R_clavice | name |  |

Kinds of knowledge: fewer bones than joints: 2, fewer controls than joints: 1, name: 5.

### d. Write-back accuracy

All write-back tests start from the true rest pose (all pose bone transforms zero; the skeleton is built from the rest pose); the file's own pose is restored at the end.

| drag | mesh | updates per step | feet+toes mean / max | dragged mean / max | worst joint mean / max | pinned hands max | step ms median / p95 | steps/s |
|---|---|---|---|---|---|---|---|---|
| D1 | real meshes | 2.0 | 0.02 / 0.05 | 34.23 / 83.17 | 40.87 / 94.07 | - | 20.4 / 22.0 | 49 |
| D3 | real meshes | 2.0 | 0.41 / 0.60 | 91.45 / 183.91 | 140.22 / 175.07 | - | 16.8 / 22.9 | 60 |
| D5 | real meshes | 2.0 | 0.03 / 0.05 | 9.73 / 17.99 | 83.57 / 115.47 | 107.28 | 22.4 / 25.5 | 45 |
| D1 | no mesh evaluation [Corrected after review: hid nothing, same as with meshes] | 2.0 | 0.02 / 0.05 | 34.23 / 83.17 | 40.87 / 94.07 | - | 17.5 / 18.5 | 57 |
| D5 | no mesh evaluation [Corrected after review: hid nothing, same as with meshes] | 2.0 | 0.03 / 0.05 | 9.73 / 17.99 | 83.57 / 115.47 | 107.28 | 19.1 / 22.3 | 52 |

Worst joints in D3 (max mm): spine1 175.071, spine2 175.071, spine3 150.919, clav_L 138.464, uarm_L 138.464. Rest baseline (deform bone heads vs the skeleton at rest): max 0.00 mm at toe_R.

**Limbs in IK** (switch properties set to IK, hands and feet written to the IK controls, elbows and knees to the pole controls, rest as FK):

| drag | updates per step | feet+toes mean / max | dragged mean / max | worst joint mean / max | step ms median | IK targets |
|---|---|---|---|---|---|---|
| D1 | 2.0 | 37.59 / 93.12 | 124.67 / 269.65 | 124.47 / 268.95 | 20.6 | hand_L: L_handIK / pole L_armPV; hand_R: R_handIK / pole R_armPV; foot_L: L_footIK_target / pole L_legPV; foot_R: R_footIK_target / pole R_legPV |
| D3 | 2.0 | 249.18 / 303.82 | 91.45 / 183.91 | 249.91 / 303.78 | 16.8 | hand_L: L_handIK / pole L_armPV; hand_R: R_handIK / pole R_armPV; foot_L: L_footIK_target / pole L_legPV; foot_R: R_footIK_target / pole R_legPV |
| D5 | 2.0 | 110.91 / 178.65 | 9.73 / 17.99 | 118.21 / 178.65 | 22.7 | hand_L: L_handIK / pole L_armPV; hand_R: R_handIK / pole R_armPV; foot_L: L_footIK_target / pole L_legPV; foot_R: R_footIK_target / pole R_legPV |

### e. Full step cost

Hand drag D1 with the real meshes: median 20.4 ms per step (49 steps/s), solve 3.01 ms, write 0.60 ms, rig update(s) with mesh evaluation 16.60 ms, 2 rig update(s) per step. Without mesh evaluation [Corrected after review: this did not hide the meshes, so it is a repeat run]: 17.5 ms. Headless; excludes drawing.

### f. Nothing added

Bones 133 -> 133, constraints 73 -> 73, drivers 15 -> 15, bone collections 4 -> 4; identical (names of bones and constraints, custom property keys on bones, object and armature): yes; custom property values restored: True.

### Notes

`MrBHead.blend` was saved by a newer build (file header `BLENDER17-01v0501`, 5.1) and fails to open in this build [Corrected after review: the failure is a bug of the build, see Corrections] with 'Corrupt .blend file, unexpected data size'; objects were read with `libraries.load`. The rig has `*_arm` FK bones with Copy Rotation to `*_armIK` bones, the influence being driven by the location Z of a switch bone (`L_armIK_FKSwitch`), not by a custom property: the guesser's switch search does not know this kind (it found none), the default value happens to be FK. The clavicle is spelled `L_clavice` (name rule misses it), the spine has two bones (`lowerSpine`, `upperSpine` copies the rotation of `lowerSpine`; a virtual third joint was needed). Errors: feet are held (0.0 mm, D1) but the upper body is 40 to 94 mm off in D1: the two-bone spine with one control, the control pivot offsets and the IK-overlay copy rotation bones (the FK bone is the control, the IK bone only an overlay). [Corrected after review: the pivot offsets are 0 mm on this rig. The translation was written to the locked `hips`; `lowerSpine` is a sibling of `hips` under `bodyRoot`. Translating `bodyRoot` gives 16 / 65 / 62 mm. The real coupling: `upperSpine` and `upperNeck` copy `lowerSpine` and `lowerNeck` at 100%, `head` at 50%.] IK mode (found IK constraints with pole targets) is wrong by 125 to 300 mm; probably the IK targets of the feet were matched to the wrong controls (`L_footIK_target`), not investigated. The mesh has a subdivision modifier (viewport level 1) and particle systems; the cost test evaluates 9,884 vertices.

## What generalised, what did not


Caveat first: the guesser was written once and then extended while looking at the first guesses of these same six rigs (the spine rule, the non-deform fallback, the custom-shape and parent-chain rules). It is therefore not a blind test. The first version, before any of those extensions, resolved a deform bone for 22 (plain skeleton), 15 (sky), 17 (cartoon), 17 (Rain), 15 (MrB) and 16 (Game character rig) of 22 body joints; those first-run counts come from the console output of the first guess runs and were not saved as JSON.
What generalised (measured):

- The generic guesser found a deform bone for all 22 body joints on plain skeleton, sky, Rain and Game character rig, and for 21 or 19 of 22 on the cartoon and MrB, using only name tokens (camelCase, separators, side markers, ordinals), the deform flag, hierarchy and bone heights. On the plain game skeleton it needed no help at all (22 of 22), on the animation-school rig 21 of 22 (the one miss is a hierarchy fact).
- Following constraints from a deform bone to the bone that moves it worked for Copy Transforms style rigs (sky, cartoon) [Corrected after review: the original text also named the Game character rig limbs; there it stopped at the tweak bones] and stops usefully at custom shapes (a bone the animator picks).
- Switch properties stored as custom properties read by constraint influence drivers were found in 4 of the 5 rigs that have switches (sky `IK`, Rain `ik_*`, cartoon `ikfk_switch`, Game character rig `IK/FK` by name fallback); the FK value (0 or 1) differs per rig and was measured by evaluating the influences, not assumed.
- The solver itself is unchanged and runs in about 3 to 10 ms per step (median) on all six skeletons. Write-back is exact (worst joint 0.001 mm) when the deform bone is its own control and the parents are plain bones (plain skeleton); on the school rig (sky, one hand-written correction) the dragged hand is 1.0 mm off on average, the worst joint 3 mm in FK and 5.7 mm in IK.

What did not generalise:

- Strict guess scores (joints right in deform bone and control with no help, out of 22): plain skeleton 22, sky 21, Rain 13, MrB 18 (3 unresolved by the guesser), cartoon 14, Game character rig 5. Corrections per rig: 0, 2, 9, 8, 10, 19. The knowledge needed was: hierarchy (spine not under the hips), fewer controls than joints, fewer bones than joints, stretch/bendy setups (deform bones driven through STR/tweak chains), constraint-driven helpers (MCH bones, Rigify 2.6 style), names (clavice, ribs), and switches that are not custom properties.
- Rig quality tiers: plain skeleton (exact), school rig (few mm), generated Rigify-family rigs (tens of mm to 100+ mm in some drags, with corrections).
- Nothing was added to any rig (bone, constraint, driver counts and custom property keys identical in all six runs); the IK/FK property values were changed for the FK tests and restored.


## Walls found

1. **Not every library file opens in the Release build used here.** `rain_v2.1.blend` (saved by 2.90) and `MrBHead.blend` (file format of 5.1) fail with 'Corrupt .blend file, unexpected data size' and 'mismatched area space type' in `File > Open` (also for a decompressed copy of the Rain file). Reading only the data blocks with `bpy.data.libraries.load` works but gives a scene without collections visibility, units or UI (logs in `p2/logs/`). A tool that must work on user files cannot rely on opening them in a different build. [Corrected after review: the failure is a bug of the build used (five of nine files fail, all containing Toolbar editor blocks), not a property of the rigs.]

2. **Bone roll decides the joint limits and hinge axes.** plain skeleton crouch with the bone frames as imported: hips tracking error 96 mm mean / 199 mm max; after rebuilding the rest frames from the bone direction and the character's lateral axis: 7.5 mm mean / 13.7 mm max (interim run, not saved as JSON). The same rule is used for all six rigs in this report, so the part 1 numbers (Rigify roll) are not directly comparable. [Corrected after review: this is a solver frame convention that the spike had already solved, not a wall of the rigs. The 96 mm figure was never saved.] A straight leg or arm also has no rest bend plane: the hinge axis had to be taken as limb direction x character forward (the cases printed in the per-rig `hinge_how`).

3. **The control pivot is often not the deform joint.** Rain spine controls pivot at z 0.91 / 1.09 / 1.21 for deform joints at 0.82 / 1.01 / 1.16 (hand drag: upper body 25 to 45 mm off); cartoon `hips` control pivot at z 1.13, deform hips at 0.99 (crouch: 94 mm); Game character rig `hips` control at chest height. An FK write that only sets rotations cannot compensate; it would need location on those controls (often locked) or a fit of the control values to the deform positions (iterative, more evaluations). [Corrected after review: unlocked controls with location existed on the cartoon, Rain and the game character rig, and writing the residual to them worked; on MrBHead the pivot offsets are 0 mm.]

4. **Spines do not match a three-joint spine.** Sky and Rain: the spine chain is not under the hips control (corrections 'hierarchy'); cartoon and MrB: only 2 deform bones between hips and neck (a virtual joint without degrees of freedom was needed); Game character rig: three controls (torso, hips, chest) for the whole spine; Rain: three FK controls for four deform joints.

5. **One rig update per step only holds for rigs with predictable parents.** plain skeleton 1 update/step (3.8 ms step). Sky, Rain, cartoon, Game character rig, MrB all used the 2-update path (parents with constraints, so their posed matrices are read from the previous evaluation and the write is repeated): 14.9, 43, 17, 48, 20 ms per hand-drag step with the real meshes. Predicting those parent frames from rest matrices and constraints (as part 1 did for Rigify) was not implemented generically. [Corrected after review: two updates are not needed during a drag, one update with the previous step's parent matrices gives the same error.]

6. **The rig update cost spans two orders of magnitude.** Median ms of one update, armature only: plain skeleton 0.27, sky 3.4, cartoon 5.4, MrB 6.6, Rain 17.0 (2216 bones, 2787 constraints), Game character rig 18.6 (683 bones). With the two updates a step needs, Rain and Game character rig run at about 12 to 23 steps/s headless, before any drawing; the part 1 Rigify meta-rig is at the cheap end (2.5 ms).

7. **IK/FK switches are not one thing.** Custom property read by influence drivers (sky, Rain, cartoon, Game character rig) but with different polarity (FK value 0 on sky/Rain/cartoon, 1 on Game character rig), a property on different bones, and a bone transform (MrB, location Z of a switch bone) that the guesser did not find. Driver outputs only change after `rig.update_tag()`: setting a custom property and calling `view_layer.update()` left the influences unchanged in the first test. Four of the six rigs have all limbs in IK by default [Corrected after review: three (Rain, cartoon, game character rig); sky has only the legs in IK], so any 'write to the FK controls' feature has to switch them (a state change the user sees).

8. **IK mode works only where the IK chain is simple.** Sky: hands 0.3 mm mean, worst joint 4.6 mm (pole angle not modelled). Rain: hand 0.2 mm but 41 to 63 mm elsewhere (the spine problem). Cartoon, MrB: IK targets matched to the wrong tips / orientations, errors of 125 to 300 mm; Game character rig has IK chains without pole targets: 5 mm hand drag but 25 to 51 mm in the crouch. IK mode was written once and not tuned per rig by design.

9. **Mesh deformation is cheap compared to the rig.** Evaluating 36k (plain skeleton), 38k (Rain), 26k (Game character rig visible) and 10k to 11k vertices (sky, cartoon, MrB) added at most 1.3 ms to a rig update; the rig itself is the cost. [Corrected after review: wrong for the light rigs. See the reviewer's figures above; the original 'armature only' run still deformed hidden meshes.] Subdivision at viewport level 1 or 2 is on some meshes (sky, MrB) and stays small; Game character rig has 168 mesh objects but only the visible ones were evaluated (505,300 vertices if every outfit is on, not measured as deformation cost).

10. **Scripts and drivers.** None of the six rigs has a python-expression driver (0 in the inventory). Invalid drivers: sky 4 (scarf), Rain 1, MrB 1. Script text blocks present (`rig_ui.py`, `cloudrig.py`, `rain.py`, `pbg-4.py`) were never run (`--disable-autoexec`); everything above was measured without them.
