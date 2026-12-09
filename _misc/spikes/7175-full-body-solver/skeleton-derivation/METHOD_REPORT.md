# Puppet skeleton derivation: method report (research spike)

Frozen on 2026-12-07. Scripts: `code\derive.py`, `check.py`, `score.py` (hashes in `code\FREEZE.txt`).
Development rigs only: sky (hand built), Jack (Rigify), bird (CloudRig). The eleven held-out rigs were not opened.

## 1. The method in plain language

Input: one armature object and the meshes bound to it (Armature modifier on that object, or parented to one of its bones).
No bone-name patterns, no add-on properties, no presets. Names are used only to look bones up and to label output.

1. **Candidates.** A bone is a candidate if it has the deform flag or carries vertex weight. (Both kinds were met; the flag alone is not trusted.)
   Each bone gets a "mass": its share of the bound surface area, using the normalised vertex weights. Bone-parented meshes count as weight 1 on that bone.
2. **Measuring.** The rig is posed 40 times in each of three posing stages, 120 poses, 2 view-layer updates per pose, with all other objects hidden for speed.
   Rotations are random (+-0.5 rad per axis, 60 % of the posed bones per pose). Translation (1 % of height) is applied only to bones that are IK targets or poles (read from IK constraints) and to parentless bones. Translating other bones tears a rig apart.
   The three stages pose different bone sets: (a) bones an animator can see (not hidden, in a visible bone collection), (b) bones nothing drives (no constraint except limits, no driver), (c) all bones.
   A stage is the "primary" one if it moves at least 60 % of the surface. All stages are used for evidence (below). Everything is restored afterwards; restore error was 0.0 on all runs.
3. **Rigid bodies.** For every pair of candidates the skin motion (pose matrix times inverse rest matrix, scale allowed) is compared at probe points on both bones.
   Two bones are one body only if they stay together (below 0.2 % of height, below 1.5 degrees, 85th percentile over poses) in every stage.
4. **Parent of a body.** Body C has body P as parent if C's pivot (the rest head of one of its bones) stays fixed in P's frame (below 0.2 % of height). A stage counts for a pair only if C really moves relative to P in it (otherwise everything looks fixed).
   Two bodies that both pivot about the same point are siblings, not parent and child. Of such a pair the one that has more dependents (then the rig's own parent chain, then mass) goes above.
   If the strict test finds nobody: the rig's own parenting through non-deform bones to another body (weak evidence), then a looser tolerance (0.75 %). Bodies still without a parent are attached to the nearest joint of the main tree and marked as such in the output.
   The pivot is the member head closest to the parent body.
5. **Things that are not joints.**
   - *Twist pieces*: a body whose rotation relative to its parent is pure twist about its own axis (swing below 3.4 degrees in all stages), that continues the parent segment and carries less than 3 % of the surface. It is carried by the parent.
   - *Zero-weight bodies*: nothing below them controls a vertex. Ignored, with reason.
   - *Helpers*: a leaf with less than 0.6 % of the surface that lies inside the parent bone's span. Carried by the parent.
   - *Fans*: 7 or more small leaf children of one body (feathers, hair). Ignored, with reason.
   - *Lone tips*: a single end bone with under 0.15 % of the surface. Ignored, with reason.
   Every ignored bone is listed with the joint it hangs on; nothing is dropped silently (`unassigned` was empty on all runs).
6. **Root.** The body with the largest subtree mass. Joints are numbered depth first, root = 0.
7. **Output per joint.** Pivot (world), rest orientation (from the main bone), bones carried with roles (main / rigid / twist / helper), length to child, vertex share (top-weight bone), area share, stretch ratio, rider off-rigidity, bbone segments, a `rigid` flag, parent evidence text, and a `kind` guess (root, spine, head, tail, limb, wing, end, digit, other).
   The kind guess uses only tree shape: look-alike chains from a hub are limbs, the heaviest chain without a twin is the spine, a bare chain leaving the root against the spine is a tail, a limb with 6 or more attached ignored bones is a wing. It is weak (see 4).

## 2. Results on the three development rigs

Truth tables are hand made by me (`dev\<rig>\truth.json`) **after** seeing the rigs and a first derived result. They are my judgement, not blind ground truth. Scores favour the method somewhat for that reason.

### Structure (score.py, frozen script)

| rig | truth joints | derived joints | matched | missing | extra | wrong parent | truth bones on the right joint | joint recall |
|---|---|---|---|---|---|---|---|---|
| sky (52 deform) | 31 | 50 | 31 | 0 | 19 | 4 | 31/45 = 68.9 % | 100 % |
| Jack, Rigify (71 deform) | 52 | 48 | 40 | 12 | 8 | 2 | 49/71 = 69.0 % | 76.9 % |
| bird, CloudRig (86 deform) | 36 | 30 | 23 | 13 | 7 | 4 | 24/44 = 54.5 % | 63.9 % |

What the numbers hide:
- sky: all 31 truth joints found. The 19 extras are small helper bones kept as joints (eye, cup, cap bones: 12) and the scarf chains (7), which my truth calls cloth.
  Four finger joints hang under the forearm / the other finger instead of the hand.
- Jack: the 12 missing are finger tips (`.03` bones, ignored as lone tips) and the whole ring finger (it carries no weight). Extras are palm bones, `.001` upper-arm and thigh pieces and the two pelvis bones that stayed separate. The root is a pelvis bone, not the spine bone.
- bird: the right shin, foot and toes carry no weight and are ignored (10 of the 13 missing), plus 3 left toe tips. Wing_Feathers (both sides) hangs on the chest instead of the wing chain and two toes have the wrong parent (4 wrong parents). A few right-side feather bones survive as joints, the left ones are all ignored: left and right are not treated alike.

### Check (check.py, frozen; 24 random poses, plus 2 action frames for sky)

Poses: rotation per axis +-0.1 / 0.2 / 0.35 rad (8 poses each), 40 % of the visible or unlocked bones, locks respected, translation only for IK targets and roots.
Fit: top-down, root free, each joint rotation by least squares on its own bones, offsets fixed. Errors are in % of character height.

| rig | evaluations / seconds | typical joint (median over poses, median / worst joint) | joints over 1 % in the worst pose of each joint | poses where any joint is over 3 % | vertex error, worst vertex per pose, median / worst pose |
|---|---|---|---|---|---|
| sky | 56 / 0.4 s | 0.00 % / 1.34 % | 8 of 50 | 6 of 26 | 3.1 % / 11.2 % |
| Jack | 52 / 0.4 s | 0.38 % / 0.99 % | 36 of 48 | 10 of 24 | 2.7 % / 32.0 % |
| bird | 52 / 3.5 s | 0.16 % / 1.41 % | 20 of 30 | 8 of 24 | 3.0 % / 9.8 % |

By pose size, median joint error of the worst pose per joint: sky 0.00 / 0.00 / 0.00 %; Jack 1.45 / 5.0 / 17.5 %; bird 0.68 / 0.99 / 1.84 % (0.1 / 0.2 / 0.35 rad).
Mean vertex error over all vertices and poses: sky 0.14 %, Jack 1.4 %, bird 0.17 %.
Reading: in most poses the plain skeleton carries the rig within about 1 % of height. A minority of poses break it badly.
In Jack the large errors sit in the arms and fingers in the strong poses: the hand is an IK target that stays behind when the torso is rotated, so the limb stretches. A rigid-bone skeleton cannot do that, and the check says so.
I did not separate "limb stretched by the rig" from "wrong parent in my tree" for Jack's arms. Both could contribute.
Joints flagged `rigid: false` in skeleton.json (bendy bones, stretch) are the ones that carry most of the error; the flag was not scored.

### Variants tried (scored with the same truth and check; `dev\variants\<name>`)

Rows give matched joints / extra joints / bones on the right joint % per rig (sky, Jack, bird).

| variant | result | kept? |
|---|---|---|
| final | sky 31/19/68.9, Jack 40/8/69.0, bird 23/7/54.5 | yes |
| posing stage "visible" only | sky collapses to 9 joints (only 8 visible bones, surface moved 6 %), Jack 40/4/74.6 and 0 wrong parents (better), bird 14 matched (wings fuse into one body) | dropped: fails on sky and bird |
| posing stage "free" only | sky 31/17/73.3, Jack 40/8/69.0, bird 23/14, check worse (vertex median 7.8 %, 21 bad poses) | dropped |
| all stages, but max instead of 85th percentile | bird 21 matched, 10 extra (worse); sky, Jack unchanged | dropped: IK stretch in some poses spoils max |
| 20 poses instead of 40 | bird 14 extra (noisier), others equal | kept 40 |
| no rig-parent-chain evidence | scores equal; sky check slightly worse (p90 2.1 % vs 1.5 %) | kept, weak but harmless |
| no loose pivot tolerance | bird 16 matched (down from 23), bones 38.6 % | kept loose |
| no helper rule | sky 21 extra, bird 11 extra | kept |
| no twist rule | Jack 17 extra, bones 56.3 % (from 69.0) | kept |

Earlier versions, before `score.py` existed (observed in the structure dumps, not scored):
- Translating every posed bone: limbs detached at the joints and the pivot test failed. Fixed by translating only IK targets / poles / roots.
- Rotating every bone including hidden mechanism bones: Jack's arm roots moved 2-4 % of height against the shoulder, no fixed pivot. Fixed by posing visible bones.
- Visible-only posing left sky with 9 bodies, which led to the three-stage design.
- Pivot test on max over poses: IK-stretched poses broke legs. Fixed with the 85th percentile.
- Pivot test with rest-pose rigid inverse: stretch-to bones carry scale and gave 10-50 % false residuals. Fixed with full 4x4 inverse.
- Parent of co-pivoted bodies by mass: spine bone ended below the pelvis bones. Fixed by dependents, rig parent chain, then mass.

## 3. What the method cannot do

- Rotation-only evidence: bodies that never rotate relative to each other under my posing look like one body. Controls that are only driven through custom properties (finger sliders, IK/FK switches) are not posed.
- Parents are found per body from the same poses. Where a bone sits between two stretch systems (Jack's finger bases, the Rigify palm bones) the evidence is weak and the parent can be wrong (rig-parent or loose evidence is used, and printed in `parent_evidence`).
- No notion of symmetry. Left and right can come out different (bird feathers, Jack's right leg `kind`).
- The deform flag matters only through the candidate set. A weighted non-deform bone is a candidate, a deform bone without weight can be ignored. No rig of that first kind was available; that path is untested.
- Shape keys, geometry nodes, corrective modifiers and Mesh Deform / Lattice binding are not seen. Only Armature-modifier binding and bone parenting.
- Bendy-bone shape and twist fidelity are not modelled. Stretch and bbone count are only reported.
- `kind` is a shape guess and was not scored. On dev rigs it looked right for spine, head, tail and wing in bird and for spine and head in Jack; in sky the head is labelled spine and the forearm "end", and in Jack the right leg is labelled tail (the tree root there is a pelvis bone, so the leg is not paired with the left one).
- Joint orientation comes from the main bone's rest roll, not from a measured axis.

## 4. Cases I expect to fail on the held-out rigs, and why

1. **Rigs where all controls are hidden or only reachable through properties** (Auto-Rig Pro with hidden control collections, rigs driven by sliders). The three stages help, but the "all bones" stage tears mechanisms, and drivers are not excited. Expect merged bodies or missing joints.
2. **Rigs with no Armature-modifier mesh** (bound by Mesh Deform, Surface Deform, or meshes without any binding). The script stops with "no bound meshes". Meshes with deformation by other modifiers before the armature are measured at rest only.
3. **Spider, many legs, tails, no spine.** Look-alike chains are paired (same joint count within 1, length within 35 %, mass within 2.5x). Eight legs with a missing weight or one extra bone on one side break the pairing; the heaviest leg then becomes the "spine". The synthetic four-legged robot I built passed (all limbs, no spine), the spider itself was not seen.
4. **Machine parts that only spin about their own axis** (wheel, rotor, wrist roll). Merged into the parent as "twist" when they carry under 3 % of the surface and continue the parent bone. A DoF is then lost. Heavy spinners stay joints.
5. **Snail / soft bodies, bendy chains.** Chains of bendy bones with small relative rotation may merge into one body or be split by noise; `rigid:false` flags will fire everywhere.
6. **Ball with legs, rigid bodies with scale.** Rigid test uses probe-point displacement, so scaled bones do not merge; a rig whose main motion is squash and stretch will give many bodies. Not tested.
7. **Rigs where the bones in the head/face are many and large** (full facial rig of Auto-Rig Pro): helper and fan rules were tuned by what bird, sky and Jack have; a big face may leave dozens of joints.
8. **Rigs with a unit scale or a parent transform on the armature.** Handled by using world matrices; tested only on scale 1 (sky 1.0, Jack ~20 units tall, bird 0.24 units).
9. **IK-heavy rigs in `check.py`.** The fit will report large errors in strong poses even when the structure is right (as in Jack). Read the `amp 0.10` group and the median-over-poses numbers first.
10. **Thresholds are absolute fractions of character height.** Very small features (a 2 % of height digit) sit close to the 0.2 % pivot tolerance. A character with a very long tail or an odd bounding box (height = largest extent) shifts all tolerances.
11. **Large meshes.** Reading vertex groups is Python and took 6-7 s of the 9 s on the bird (136k vertices). A 1M vertex character would take minutes.

## 5. Cost

Per rig derive: 246 evaluations (3 stages x 40 poses x 2 updates, plus 6), seconds on the dev rigs: sky 1.9, Jack 3.6, bird 9.1 (including reading 136k vertices).
check.py: 52-56 evaluations, 0.4 to 3.5 s. score.py: instant. Restore error was 0.0 on every run (verified by comparing the full evaluated pose before and after).
Runs are deterministic (fixed seeds); the frozen copy gave identical scores to the working copy.

## 6. Not checked

- No held-out rig was opened. No claim about them.
- Blind truth: none. Truth tables were made after seeing the rigs.
- `kind` correctness was not scored. Left/right consistency was not scored.
- Whether the fitted puppet skeleton can be driven to move the rig (the other direction) was not tested.
- Weighted non-deform bones, rigs with several armatures bound to one mesh, shape-key-driven poses, bbone curves, rigs scaled non-uniformly: untested.
- Only the "Relax" action of sky (2 frames) was available as real animation; its fit was clean (0.01 %).
- The variant table was run once each; no repeats with other seeds, so differences of one or two joints are within noise.
- I did not verify which of the large Jack arm errors come from IK stretch and which from my tree.

## 7. Commands (frozen script on a new rig)

Use a fresh folder for `BLENDER_USER_RESOURCES`. Do not pass `--enable-autoexec`. Every run should get a timeout (the dev rigs took under 15 s).

```
set BLENDER_USER_RESOURCES=work\res_<rigname>
"bforartists" -b --factory-startup "<rig.blend>" --python "code\derive.py" -- --armature "<armature object name>" --out "<out folder>"
```
Writes `skeleton.json`, `skeleton.txt`, `stats.json` in `<out folder>`.

Check (independent fit, needs the `skeleton.json` from the step above):
```
"bforartists" -b --factory-startup "<rig.blend>" --python "code\check.py" -- --armature "<armature object name>" --skeleton "<out folder>\skeleton.json" --out "<out folder>"
```
Writes `check.json`, `check.txt`.

Score against a hand-made truth (plain Python 3, no bpy; the Bforartists-bundled `python.exe` or the system one):
```
python -I "code\score.py" --skeleton "<out folder>\skeleton.json" --truth "<truth.json>" --out "<out folder>\score.json"
```
Truth format: see `dev\jack\truth.json` (joints with id, parent, main, bones; ignored bones with reason).

Extra option for derive: `--debug` writes `debug.json` and `debug_poses.npz` (cluster table and the measured skin matrices). `PSK_OVERRIDE` (json of thresholds) exists only for the variant runs above and must not be set for the test.

## 8. Files

- `code\` derive.py, check.py, score.py, FREEZE.txt (do not change). `code\` holds the same files as the working copy.
- `dev\<rig>\` skeleton.json/txt, stats.json, check.json/txt, score.json, truth.json, debug files, logs. `dev\variants\<name>\` scored variant runs.
- `work\` helper scripts only (run.ps1, batch.ps1, make_truth.py, analysis snippets, synthetic robot test).
