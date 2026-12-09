# Rig report: packbot (frozen puppet skeleton method)

## The rig in three lines
- Two-wheeled machine robot: torso, 4-bone spine, head block, two telescoping arms with 3 two-segment fingers, two 4-bone hips with a wheel each.
- CloudRig, 81 bones (65 deform), 55 bound meshes, 38 088 vertices, height 0.927 (units), eval about 0.13 s per update (manifest value).
- IK chains: legs (X bone IK to wheel), arms (IK-Arm2), spine (Spine4 IK). Torso/wheel floor logic uses Shrinkwrap and Limit Distance.

## Binding: how the frozen script copes (important)
- The 53 geometry meshes are **object-parented to the armature** (parent_type OBJECT) and moved by an **Armature object constraint** on the mesh, with one target bone at weight 1.0. There is no bone parenting and, for 53 of them, no Armature modifier.
- Only 2 meshes have a working Armature modifier with vertex groups: `GEO-hip_base` (695 verts) and `GEO-sensor` (266 verts). Six more have an Armature modifier with no object set (ignored).
- Frozen result: it ran without an error and **used 961 of 38 088 vertices (2.5 %)**. It computed the height as 0.561 (true 0.927). Nothing in the log warned about this. check.py uses the same two meshes, so it also judges only those.
- Verified: `skeleton.json` "meshes" lists only GEO-hip_base and GEO-sensor.

## Truth (blind, written before any derive run)
- File: `per_rig\packbot\truth.json`, sha256 `4e07c90b8854eaaaef98269cfba1625e5d391e73e5b77d40e19d22c6aae6d562`. Not changed afterwards. No revision made.
- 37 joints: torso (root), Spine1-4, Head_Y, Head_X (Eye rides), per side: Pelvis, ROBO-Z, ROBO-Y, ROBO-X thigh, Wheel; Arm0, Arm1, Arm2 (slide, DT/IK ride), Arm3 hand (Fingers holder rides), 6 finger joints.
- Doubts in the file: Spine1 vs Torso could be one joint; Eye could be its own joint; the wheel motor bone may be a separate body; arms hang from Head_X in the rig and I kept that.

## Score table (frozen scripts, unchanged)
| | truth | derived | matched | missing | extra | wrong parent | bones on right joint | joint recall |
|---|---|---|---|---|---|---|---|---|
| frozen | 37 | 9 | 8 | 29 | 1 | 3 | 10/52 = 19.2 % | 21.6 % |

The 10 "correct" bones are mostly the 6 ignored-agree bones plus Torso, Spine1-4. Precision is 88.9 %, but it is meaningless: it describes 2.5 % of the character.

## Check results (frozen check.py, 24 poses, 9 joints, height 0.561)
- Typical joint error (median over poses and joints): 0.00 % of height. Worst per joint: median 0.0, max 5.4 % (Arm0.L).
- Joints over 1 % in their worst pose: 3 of 9. Poses with any joint over 3 %: 3 of 24.
- Vertex error: worst vertex per pose median 0.54 %, worst pose 3.1 %, mean 0.11 %.
- Non-rigid flags: Head_X and Arm0.L (stretch 0.0 %, rider off 10 and 12 % of height).
- These numbers say nothing about the full character: they cover the hip block and the sensor only.
- Cost: derive 246 evaluations, 2.6 s; check 52 evaluations, 0.4 s. Rough: ten other testers were running. The manifest's 127 ms per update did not show here (derive took about 10 ms per evaluation with hidden objects), so I do not trust the manifest number for this use.
- Restore error 0.0.

## The misses explained
All three of the frozen result's problems come from the blind spot above unless said otherwise.
1. **29 missing joints: legs, wheels, arms, fingers, Head_Y (verified).**
   Their meshes are bound by object constraints. With no surface mass attached, derive calls them "controls no vertex, nor does anything below it" and puts them in the ignored list (50 bones ignored). Verified by variant 1 below: once those meshes are counted, 33 of the 37 come back.
2. **Extra root `Socket-IK-Spine` (guess, consistent with the log).**
   A deform-flagged socket bone with no weight and no motion became the root, because it has the largest subtree mass (it sits above Torso in measured pivot terms). Truth root is Torso. One re-parent fixes it.
3. **Wrong parents (3).** `Eye` hangs under `Arm0.L` instead of Head_X (evidence "measured pivot, residual 0.087 % h"); Head_X sits directly on Spine4 (Head_Y is ignored as weightless); the "arm2" joints came out as `Head_X` and `Arm0.L`. Guess: with the arm and head bones all moving rigidly with the head block, a rigid-together test cannot tell which of several co-moving bodies is the parent, and the fixed-pivot test passes for any of them. Not verified.
4. **Left and right differ.** Right-arm bones are carried by Head_X as "twist"; left-arm bones are carried by Arm0.L. Same cause as the missing joints: the evidence differs per side because of tiny numerical differences (known failure: no notion of symmetry).
5. **Arm1 as twist.** Arm1 (shoulder rotate) turns about its own axis, carries 2.5 % of the surface and continues the parent segment, so the twist rule folds it into Arm0 and the roll degree of freedom is lost. Verified: variant 3 (twist mass limit 0.5 %) gives Arm1 back as a joint. This is expected failure case 4 (spinner parts).

## Optional variants (my copies in `scripts\var1\`, not frozen results; derive and check both patched)
| variant | what changed | derived | matched | missing | extra | wrong parent | bones right | recall |
|---|---|---|---|---|---|---|---|---|
| frozen | none | 9 | 8 | 29 | 1 | 3 | 19.2 % | 21.6 % |
| v1 | meshes bound by an Armature object constraint count as weight 1 on the target bone | 17 | 16 | 21 | 1 | 1 | 32.7 % | 43.2 % |
| v2 | v1 plus skip hidden meshes (the two HLP helper meshes made the height 21.8 instead of 0.93) | 44 | 33 | 4 | 11 | 2 | 67.3 % | 89.2 % |
| v3 | v2 plus twist mass limit 0.5 % instead of 3 % (PSK_OVERRIDE) | 48 | 37 | 0 | 11 | 4 | 71.2 % | 100 % |

- v1 alone is still wrong because the huge hidden floor/path helper meshes (bound to Root) inflate the height; tolerances then become far too loose (verified: height 21.79 in the log).
- Both changes are general: no names. They are suggestions only.
- v2 check (44 joints, height 0.927): median joint error 0.97 %, p90 23 %, max 69 %; vertex error mean 6.0 %, worst pose 80 %, median pose worst vertex 18.8 %. Poses with a joint over 3 %: 21 of 24.
- v3 check: median joint error 1.07 %, vertex mean 6.0 %. Same wheel failure as v2.
- Only one run each; no repeats.

### What stays wrong in v3 (11 extras, 4 wrong parents)
- Extras: `Socket-IK-Spine`, `HNG-IK-Spine` (weightless hinge bones above Torso), `CON-Wheel.L/R`, `DEF-Wheel.L/R` (these ride on the wheel in truth), `Fingers.L/R` (a holder that rotates with the hand), `DT-Arm2.L/R` (upper slide), `Eye`. Several are real separate rigid bodies (DT-Arm2 slides relative to the arm: my truth merged it, maybe wrongly).
- Wheel.R and its helper bones hang under the **left** leg (`ROBO-X-Thigh.L`). Left and right wheels are fused into one leg. Cause (guess): the wheels follow the floor chain and an IK, not the leg; they never rotate relative to the leg parent in the poses, so any leg looks fixed. Not verified.
- Head_X on Spine4, hand parented on Arm1 instead of Arm2 (arm2 is DT-Arm2 / IK-Arm2 mix).

## Rigid vs bendy (separating the two causes)
- "The rig stretches or bends here": legs. `ROBO-X-Thigh` is flagged non-rigid (stretch 11 to 13 %). Its IK to the wheel makes the leg length change when the torso moves. Also the arm chain (stretch 9 to 12 %, rider off 4 to 8 % of height). A rigid puppet cannot carry that.
- "The tree is wrong here": wheels under the wrong leg, Eye under an arm, Socket root. These are not stretch problems.
- The worst check errors (67 to 69 % of height) sit on Wheel.L/R. Wheel is not a rigid child of the leg in this rig (floor IK, shrinkwrap). This is a rig property, not a tree-derivation fault per se, but a leg-mounted wheel is the natural tree anyway.

## Usability judgement (would a solver posing this skeleton be sensible?)
- **Frozen: no.** The user would get a spine, a head block and one arm stump with an eye. No legs, wheels, hands or fingers can be grabbed. Left and right differ. The character cannot be posed.
- **v3: partly.** Every part can be grabbed. Wheels hang off one leg, the root is a socket, wheel rolling would be stretched through the leg IK, and the extras make the tree larger than a rigger would want.
- Hand corrections:
  - frozen: about 34 (add 29 joints, re-parent Eye, Head_X and 2 arm joints, replace root).
  - v3: about 15 (delete or merge 11 extras, re-parent 2 wheels to their own legs, hand to Arm2, Head_X to Head_Y).

## Expected failure cases from the method report that showed up
- Case 2 (no Armature-modifier mesh): it did **not** stop with "no bound meshes" because 2 meshes did qualify. This is a worse, silent version: 2.5 % of the vertices, wrong height, plausible-looking but nearly empty result.
- Case 4 (spinners merged as twist): Arm1 (shoulder rotate). Verified with v3.
- Case 9 (IK-heavy rig in check): wheel and leg errors in v2/v3.
- Left/right asymmetry (section 3 of the report): arms.
- Case 1 (hidden or property-only controls): partly; CloudRig hides deform and helper bones, and weightless sockets became the root.

## New failure cases
- **Meshes bound by object-level Armature constraints** (and Armature modifiers with an empty object field): invisible to the frozen script, with no warning. Needs at least a log line: "N of M armature-parented meshes skipped".
- **Hidden helper meshes** (floor, path visualization) bound to Root change the character height by 20x once they are counted. Height should come from visible meshes.
- **Weightless root socket** takes the root over a real bone.
- **Wheels on a floor chain**: mounted at a leg end but driven by floor IK, they attach to the wrong leg.

## What I did not check
- Whether any better tree exists for the hips (one ball joint vs four joints): I kept four.
- Whether v3's check errors would drop if the wheel were parented to the floor chain (not tried).
- Shell meshes parented to other meshes (index1.shell etc.), meshes with nodes/geometry-nodes: not seen by any variant.
- The 53 meshes' own Bevel/Nodes modifiers are evaluated at rest only.
- Repeats with other seeds; timings are rough because of machine load.
- Files: truth `truth.json`; frozen run `out\` (skeleton.json/txt, check.json/txt, score.json, logs); variants `out_var1`, `out_var2`, `out_var3`; scripts `scripts\` (inspect*.py, make_truth.py, `var1\derive_v1/v2.py`, `check_v1/v2.py`).
