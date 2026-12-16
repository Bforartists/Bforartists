# Probe: the puppet pose system on a facial rig and on bendy bones (tracker task #7175)

Research record, not a feature. A builder tried the puppet pose window ([window v6.6](../window/v6_6/README.md), kit v6.1) on bendy-bone rigs and on a generated Rigify human with its face, then a reviewer re-ran every number and corrected the builder's conclusions. **This README states the reviewed conclusions**, from [`REVIEW.md`](REVIEW.md); where the builder's first reading differed, it says so. Everything was measured headless and in a self-quitting window driven by simulated events (Bforartists 5.3.0 (Blender 5.4.0 Alpha core)). The animator tried the puppet on the bendy-bone rigs by hand by 16 December 2026: it seemed stable enough, but the bend tangents were hard to adjust, so a drag gesture for them is noted for later. The face has not been tried by hand. The test rig is what Rigify generates from its bundled human metarig, and a CloudRig biped; no rig file is published, the maps and launch files are (`maps/`, `launch/`, `review/patch/`).

Three levels: [1. Overview](#1-overview), [2. For artists](#2-for-artists), [3. Technical details](#3-technical-details).

## 1. Overview

**The question:** how would the pose system work on a facial rig or a bendy-bone setup?

- **Bendy-bone chains work today.** A bendy tail, a single curved bone, a bendy arm and a fully bendy CloudRig body: dragged joints land within about 1 cm of the mouse (mostly 1 to 9 mm), pins hold under 1 mm, bones never stretch, a drag step takes 2 to 30 ms. Rough edges: grabbing the skin where the bend changes during the drag misses by up to 2.7 cm, and the bend handle bones cannot be grabbed.
- **The Rigify jaw works once the map turns it about the right point.** The builder's map failed (jaw 16 mm off, head dragged 39 mm) and blamed "leaves of the head". The review found the map turned the jaw about a point 134 mm from Rigify's real hinge. With the hinge fixed and the head pinned the jaw opens within 2.7 mm, a contact on the jaw tip holds within 0.02 mm, and a pin on the chin holds while the head is dragged (0.1 mm, was 31 mm).
- **Controls that slide do not work yet.** Lips, brows, tongue and the eye target of Rigify's face, and the Stretch To bendy arm, are moved by *sliding* controls; the tool can only *turn* controls. They need a **location write** that exists only as a throwaway in-memory test (six lines): with it the controls follow within 0.1 to 0.7 mm headless and 1.4 mm in a real window, and the eye itself ends 2.4 mm from the mouse because it turns on its own centre. In the kit as it is, they stay still.
- **Baking a face contact stalls at 99 %.** Baking the jaw contact into the file did not finish (stuck at 99 % after 17 minutes; the tail bakes in 5 s). The cause was not found. Until then a face contact only holds while the tool is loaded.
- **The automatic map on a generated Rigify rig does not work** (98 separate skeletons, nothing moves), and the window only says so after a drag in a cryptic red line. A two-check start-up test would flag it in under 2 ms.

![Face drags on the generated Rigify human, head pinned: builder's map, corrected map, corrected map with the location write prototype](pictures/face_head_pinned_three_maps.png)

## 2. For artists

| Rig | Does it work? | What to know |
|---|---|---|
| Bendy tail, single curved bone | **yes** | Press Home first: a lying rig opens zoomed inside the mesh. Pin the root, drag the tip. Skin grabs in strong curls can miss by 2.7 cm. |
| Free bendy arm | **yes, rough on the skin** | Wrist within 3.5 mm free, but 2 cm short with the shoulder pinned (the builder's note said 4 mm for both). Handles cannot be grabbed. |
| Bendy arm built with Stretch To | **no, not today** | Stretch To owns the bones the automatic map writes. It works with a map on the control bones plus the location write. |
| CloudRig biped (all bendy) | **yes** | Hand within 1.5 to 5.6 mm, skin grabs within 0.5 to 2 mm. With the elbow pinned the hand can only swing around the elbow (reach, not a fault). |
| Rigify human, body | **yes** | As the earlier Rigify rounds. |
| Rigify face, jaw (corrected map) | **yes** | Pin the head (P and O), turn to a side view, drag the chin down and back: it opens on its hinge. A straight-down drag in a front view is partly impossible for a hinge. |
| Rigify face, lips, brows, tongue, eye | **not yet** | They slide; they need the location write. |
| Rigify face, automatic map | **never** | Use the hand map. |

![A bendy tail with automatic handles: tip up, curled back, a pinned middle, skin grabs](pictures/bendy2_tail.png)

![A bendy arm with Stretch To, as riggers build it: nothing follows](pictures/bendy3_arm_stretchto.png)

**What it means for the idea of "grab the chin or a mouth control and everything follows".** The part that works today is turning controls (jaw, ear) and bendy chains. The part that does not is the sliding face controls, and that is a small, well-understood writer change, not a solver change. Face points that must slide freely (a lip corner pulled straight out) need a solver extension, which is a large step and not needed for a first face demo.

## 3. Technical details

Full detail, claim by claim: [`REVIEW.md`](REVIEW.md). The numbers below are the reviewer's.

**Why the builder's face conclusions were corrected.** (1) Jaw: the map's joint is the DEF-jaw head at (0, -94.5, 1743.9) mm; the control it writes, `jaw_master`, turns about its own head, 133.8 mm away. Pinning the head makes the builder's map worse (jaw 71 mm off), so "leaves of the head" was not the cause. (2) Brow, eye, lips, tongue: every face control was turned 10 degrees about each axis and moved 10 mm along each (`review/scripts/r_face_jac.py`): turning them moves **no** face joint (0.00 mm); moving them by location moves their joint 1:1. Only `jaw_master` and `ear.L` are turning controls. Also wrong in the map: "tongue_tip" is the throat end, "brow_L_tip" is the nose control, "lip_L" is the middle of the upper lip.

**Location write.** A per-joint map key (for example `"loc": {joint: control}`) that adds the kit's existing 'translate' item per joint would unlock lips, brows, tongue, the eye target and control-point rigs such as the Stretch To arm: wrist 3.46 mm, elbow 2.40 mm, bones keep their length. Prototype in memory only (`review/scripts/r_face.py`); keys, undo and tests for it were not done (builder's size guess: 40 to 80 lines plus tests).

**Contacts.** Tail tip: 0.84 mm live, 1.25 mm in a saved copy opened without the tool (the bake holds), 155.9 mm with the live handler off. Jaw tip, corrected map: 0.02 mm live, 77 to 81 ms per frame (builder's map: 8.3 mm, 454 ms); bake does not finish (2000 slices, 17 min, 99 %, state 'stale'); the saved copy opened without the tool does not hold (155.9 mm).

**Speed.** 41 face and body joints: 11 to 38 ms per step (`pictures/speed_vs_joints.png`, builder's plot). The automatic map: 262 joints in 98 roots, 295 to 304 ms headless, 230 ms in the window.

![Cost of one drag step per rig](pictures/speed_vs_joints.png)

![The automatic map on the generated Rigify: 262 joints, 98 separate roots](pictures/face2_automap_forest.png)

**Map health check.** `review/patch/map_health.py` (17 lines, a proposal, not applied) flags a map with many skeletons or with written bones owned by constraints; tested on 9 rig and map pairs (it flags the automatic map on Rigify and on the Stretch To arm, passes the seven good pairs), 0.8 to 1.6 ms. It does not catch a wrong pivot or a sliding control; the kit's `check_map` posing test does, but stops early on the builder's map ("bone is not a deform bone").

**The reviewer's list of needs** (smallest useful step first, sizes are guesses): short true notes in the launch files and "press Home" (done in `review/patch/launch/`); the corrected map for face demos; map health at load; let `check_map` continue past the first note; find why the face bake stalls; the per-joint location write; automatic map aware of generated Rigify; curve-aware skin grab; a hinge-aware drag target (closest point of the reachable circle to the mouse ray); free sliding face points.

**Not tested:** other face rigs (Auto-Rig Pro, CloudRig faces, shape-key or driver faces; a newer Rigify face), keys and undo with the location write, skin grabs on a face mesh (the test head is an ellipsoid), several face pins at once, a jaw "hinge" kind instead of "ball", long window sessions.

**Folder.** `scripts/` (builder), `review/scripts/` (reviewer), `maps/` (the builder's maps; the 66 KB automatic map is left out), `launch/` (builder's launch files), `review/patch/` (corrected maps and launch files, `map_health.py`), `out/speed_table.json`, `pictures/` (five pictures). Left out: Blender files, rig files, logs, tmp, `rigs/`, raw result dumps and the window screenshots of the review (`review/live`, `review/out` results larger than 30 KB or in binary form). Paths are placeholders (`<work>`, `<rigs>`; scripts read `PUPPET_WORK`, `PUPPET_RIGS`, `BFORARTISTS`). The launch command in `REVIEW.md` is `launch_user_window.ps1 -Launch <launch file>` of [window v6.6](../window/v6_6/TRY_ME.md). The helper module `scripts/rk.py` is marked CC0.
