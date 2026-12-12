# #7288: an adjust mode after the drop, for limbs that are not a single skin

Build: Bforartists 5.3.0 (Blender 5.4.0 Alpha core). Headless runs: `-b -Y --factory-startup --python-exit-code 1`, GPU never initialised. Live runs: real windows, one at a time, `--factory-startup --enable-event-simulate`, private settings, simulated mouse and key events, screenshots, on `--gpu-backend opengl` and `--gpu-backend vulkan`. Numbers come from `results\` (headless `g1_*`, `a1_*`, `a5_*`, `a6_*`, `a23_*`, `e1_*` and round 4's `m*`; live `results\live\*.json`), `logs\` and `screens\`.

## 1. Overview

The kit built a part where it was dropped when the target was one skin-like mesh. That is not robust: robots are many rigid pieces, characters wear clothes, a limb can be several objects or no tube at all. This round adds what the maintainer asked for on 11 December. After a drop that is not a confident guess (several objects, a mesh that is not a simple skin, a root far from the drop, nothing found) nothing is built yet and an **adjust mode** opens. It has a handle on each joint of the part (name drawn next to it, ghost bones and the bend arrow following live). The view stays free: right-mouse orbit, middle-mouse pan, the numpad and zoom all work while the handles are on, proven live. A block in the 3D View header (right after the menus, not centred) says how the joints were guessed and has **Build**, **Cancel** and the options. A confident drop still builds at once and offers "Arm.L built - Adjust" in the same place for about six seconds (5.2 s measured), gone at the next action (0.48 s after a click in the viewport).

The guesses run in the brief's order:
1. A socket.
2. The **object tree**: joints go to the named nodes. On the robot arm shoulder, elbow and wrist land on `Shoulder_Joint`, `Elbow_Joint` and `Wrist`.
3. The limb measured on the mesh, and on a fused copy of the group when the mesh alone gives none (the alien arm).
4. The overall **shape** (the skeleton arm: shoulder, elbow, wrist and hand tip land on the bones).
5. The part's default shape at the drop point.

Build makes bones and nothing else. **Parenting** pieces to the nearest deform bone (rigid, world matrix kept, sub-trees by their top) and **skinning** are options:
- Parenting is on for several objects.
- Skinning is on only for a closed, unweighted single mesh. It is offered off, with a plain warning, for a mesh that already has weights or another armature. On a Rigify test body that gives 35 groups, weights, modifiers and parent identical to the last bit after Build. Opting in adds only the new bones' groups, and the new bones are renamed when a group of the same name exists.
- Skinning is not offered for a pile of pieces.

A built rig stores its anchors and options and can be **adjusted again** as a whole: a shared socket moves both parts, and Apply rebuilds in place only the parts whose anchors changed. Bone names and ids stay the same, a keyed pose still plays, and edge stretch is not worse (female: 53 to 44 edges over 2x with weights redone, 53 to 57 without). Armature Edit Mode on a kit rig shows the same header block with **Adjust Rig** (not forced), and the handles and Apply work inside Edit Mode.

Headline live results (both backends):
- A1 robot arm: tree drawn white, guess "from the object tree", release opens adjust (nothing built), orbit and numpad during adjust, one handle moved, Build gives 14 bones. All 28 pieces hang from the bones through 5 sub-tree tops and none moved (1.7e-6 m). Posed elbow and wrist: every piece moves rigidly with one deform bone (largest deviation 0.0005 mm), no piece's vertex data changed, and one undo restores every parent.
- A4 clean arm, A5 rigged body, A6 five-part character and A7 Edit Mode pass the same way.
- Round 4's headless numbers are unchanged (264 compared fields identical) and its live set passes on both backends (section 3.8).

Failed or not good:
- Skinning the alien arm gives messy weights (10,837 of 243,407 edges stretched over 4x when posed), which is why skinning defaults off there.
- Blender's envelope weights from the envelopes the build sets are worse than the heat weights on all four test bodies, also when the envelope run gets the same hold bone as the heat bind (like-for-like, section 3.3): more edges stretch, the worst stretch is smaller. Heat stays.
- Alt+click does not reach a handle in the Bforartists keymap, so Ctrl is the free-move key.
- Handle names: with more than 8 handles (Adjust Rig on a whole character has 26) names are drawn only for the hovered handle's part and for moved handles (they overlapped).

After the independent review (section 4) the first-minute traps are fixed: Ctrl+Z while the mode is on puts back the last handle move and never undoes the build; a split 3D View (538 px) keeps Build / Apply and Cancel visible; the robot wrist handle sits where the hand meets the forearm (31 mm from the seam, was 221); the skeleton elbow moved 0.68 m to the distal humerus (about 0.15 m from the reviewer's reading, was 0.6 m); free bone edits in Edit Mode are read back; a second drop on a rigged robot leaves the already rigged pieces out and says so.

## 2. For the artist

### 👀 What you see (the three situations)

- **A drop that is sure** (a clean mesh) builds at once as before. In the header (after the orientation, pivot and snapping buttons) you see "Arm.L built" and an **Adjust** button. Ignore it: it goes away by itself after about six seconds, or the moment you do something else. Nothing about the rig changes.
- **A drop that is not sure** (a robot of many pieces, a mesh with another rig on it, a limb that is not a tube, a drop far from the limb's root, or nothing under the cursor) builds nothing. Handles appear on the joints with their names. The names are Shoulder, Elbow, Wrist, Hand tip; Hip, Knee, Ankle, Toe tip; Hips, Spine 1, Spine 2, Chest, Neck base plus five socket points for a spine. You also see ghost bones and a pink arrow where the elbow or knee bends. The header says how the guess was made in plain words ("from the object tree", "from the group", "from the shape: check", "default shape: check", "from the mesh"), and has **Build** and **Cancel**.
- **A rig you built earlier**: the Object, Pose and Armature menus have **Adjust Part** and **Adjust Rig**; so do the Rig tab of the sidebar and the Rig tab of the tool shelf. In Armature Edit Mode on a kit rig the header offers **Adjust Rig**.

### 🖱 What you do

- **Move a handle**: drag it. It snaps to the middle of whatever is under it (the centre of the thickness along your view ray, across the target objects). Hold **Ctrl** to move it freely in the view plane, **Shift** to move it along the limb. A handle you moved turns blue and gets a star after its name, and is never overwritten by a new guess (Flip Root End keeps it).
- **Look around while you adjust**: orbit, pan, zoom and numpad views all work. In the Bforartists keymap the right mouse drag rotates and the middle mouse pans.
- **Click a piece** of a many-piece target: it leaves the set that gets parented to the bones (a second click puts it back).
- **Build** (button or Enter) or **Cancel** (button or Esc). While the mode is on, **Ctrl+Z** puts back your last handle move (Ctrl+Shift+Z redoes it; with no move left the status bar says "nothing to undo") and never undoes the build underneath. After a Build or an Apply one Ctrl+Z undoes it.
- **Options** (inline checkboxes when the header is wide, an Options popover when it is narrow):
  - "Parent to bones" is rigid parenting, on when the target is several objects.
  - "Skin mesh" is automatic weights. It is on only for a clean single mesh, off with a warning when the mesh has weights or another armature, and not offered for a pile of pieces.
  - "Snap" is snap to middle.
  - Flip root end.

### 🧩 Per test limb, in plain steps

- **Clean arm (light biped).** Drag Arm onto the forearm, release: built. Click Adjust in the header within six seconds: handles appear on the arm. Drag the elbow handle (it snaps to the middle of the arm) and press Apply: the bones moved, same names, a keyed pose still plays. Ctrl+Z puts them back.
- **Robot arm (28 pieces).** Select nothing and drag Arm onto any piece: all pieces light up white and the status bar says "from the object tree". Release: the handles sit where the pieces meet (shoulder at the seam of the shoulder disc and the upper arm, elbow on the hinge, wrist where the hand meets the forearm), one line per bone; the header has Build, Cancel and "Parent to bones" ticked. Move a handle if you like and press Build: 14 bones, the pieces hang from them. A second drop on the same robot leaves the pieces that already hang from the first rig out and the header says "21 pieces already rigged: left out". In Pose Mode (set the IK switch to FK) turn the forearm and the hand: every piece follows rigidly.
- **Alien arm (two meshes).** Drag Arm onto it: "from the group of 2 meshes". Release: handles appear. From the front the elbow and wrist handles overlap because the forearm points at you (they are 1.54 m apart); from the side the guess is good: the elbow at the bend, the wrist 40 mm from the seam between the two meshes, the hand tip at the claw. Options: "Skin mesh" is offered, off, with the warning that each mesh is skinned on its own; tick it and the weights are messy (see 3.3).
- **Skeleton arm (one open mesh).** "From the shape: please check": the shoulder, wrist and fingertip handles land on the bones and the elbow handle sits on the thick distal end of the humerus (the review found it 0.6 m too high on the shaft; now about 0.15 m from where it read the elbow). Skinning is off because the mesh has 2 % open edges.
- **A body that already has a rig (Rigify test body).** Drop Arm on the forearm: the adjust mode opens and Options says "this mesh already has weights from the other rig: skinning would only add the new bones' groups". Build makes bones only; the mesh's groups, weights and modifiers are exactly as before.
- **Five-part character.** Build Spine, two Arms and two Legs by dropping as in round 4. Object menu > Adjust Rig shows all handles. Drag the shoulder socket (shared by the spine and the arm: both move) and a knee, then Apply: only Spine, Arm.L and Leg.L are rebuilt; the other arm and leg are untouched.
- **Edit Mode.** Tab into Armature Edit Mode on the rig: the header shows "Kit rig - Adjust Rig". Click it for the same handles; Apply rebuilds in place and Edit Mode stays on. Plain bone editing is never blocked.

### ⚠ What is rough

- Handle names: with more than 8 handles (26 in Adjust Rig) only the names of the hovered handle's part and of moved handles are drawn, scaled with the UI scale; "bends here" follows the same rule.
- The alien arm's guess is good from the side; from the front the elbow and wrist handles overlap because the forearm points at the viewer (an earlier version of this text said the guess was wrong: it was not).
- Skinning a group gives messy weights (3.3); that is why it is off and says so.
- The header block replaces the transform settings while the adjust mode is on, and sits right after the menus, not in the middle of the header. Measured (block centre against header centre, as a share of the header width): 538 px about 1 % (menus collapsed), 700 px 11 %, 897 px 21 %, 1247 px 6 %. So it is within 10 % of the centre only at the narrowest and widest headers measured; it is not centred in general, because it follows the menus. In Edit Mode on a kit rig and during the offer it is drawn after the orientation, pivot and snapping buttons, which stay.
- Alt+click on a handle does nothing in this keymap; use Ctrl for a free move.

## 3. Technical

### 3.1 The guesses

Order and rules (`guess.py`, `drop.make_state`):

1. **Socket under the cursor**: unchanged from round 4. Confident.
2. **Object tree** (`tree_guess`).
   - Used when the object under the cursor hangs in a tree of empties and meshes with at least 3 meshes and at least one empty. An armature is not a node: a body a rig deforms is parented to the rig and is not a tree.
   - The root is the top of the tree. The chain is read by names from a small English word list used as a hint only: shoulder, upper arm, bicep, elbow, forearm, wrist, hand | hip, thigh, knee, shin, ankle, foot.
   - For each landmark the best candidate wins: exact word, then a name with "joint", then an empty over a mesh, then the shortest name.
   - A node's position is its pivot when the pivots of the tree differ by more than 2 % of its size, else the centre of the meshes directly under it (else of those below it). Hand tip: the far end of the pieces below the hand node.
   - With fewer than three names matched, the joints come from proportions along the longest chain from the root to the node farthest from it (confidence 0.5; names 0.9; names through a fallback word 0.7).
   - **Measured on the robot arm** (28 meshes, 60 empties, root `Cybernetic_Arm`): shoulder, elbow, wrist matched `Shoulder_Joint`, `Elbow_Joint`, `Wrist`, and the hand from `Hand`. 10.5 ms headless, 11.6 ms live per search (the tree guess is cached for the drag).
   - **The pivots carry no information on this model: all 60 empties are at (-4, -1, -3)**, so positions come from the pieces. **Where the end joints go (review fix).** A node's own piece is not the joint: the `Wrist` node holds the big forearm sleeve and the first version put the wrist handle at its centre, 221 mm from where the hand meets the forearm. Now the root joint goes to the seam between the root node's own pieces and the pieces of the first segment, and the last joint to the seam between the last node's pieces and the pieces below the hand node (the middle joint, an elbow hinge, stays at the centre of its own piece). A seam is the middle of where two groups of pieces come closest (the nearest 3 % of each side's vertices to the other side, averaged) and is used when the two sides touch within 15 % of the chain. **Measured against the reviewer's visible seams:** shoulder 84 mm to 9 mm from the disc / upper-arm seam; wrist 221 mm to 31 mm from the hand / forearm seam; elbow 43 mm from the upper-arm / hinge seam and 0 mm from the hinge centre (unchanged). Segments now 632 / 554 / 439 mm (were 665 / 312 / 655).
3. **The limb measured on the mesh** (rounds 3 and 4, unchanged).
   - It is confident only on a simple skin with a root not farther than 0.75 of the limb length from where the cursor hit.
   - **The group**: when the mesh alone gives no limb, the meshes that belong together are joined in world space into a temporary object. They are parents and children, plus meshes of a shared collection whose boxes touch within 2 % of the group's size. A voxel proxy is made (5,590 vertices for the alien arm) and the limb is measured on it. Radius limits 0.12, 0.3, 0.6 m are tried in turn: the alien arm is 2.6 m long and was found at 0.6 m; 270 ms headless.
   - The finder is not run on the group first. A body with eyes or clothes as child objects (the female, the male, the heavy biped) is still found as one mesh and builds at once as in round 4. A first version fused them and opened the adjust mode on all three; the headless regression found it and the rule was changed.
4. **Overall shape** (`shape_guess`).
   - The principal axis of the target's vertices, 28 slices along it (centroid and 80th-percentile radius).
   - The thicker end (or the end nearest the drop when within a third of the length) is the root; the strongest bend above 15 degrees is the elbow, otherwise the part's proportions.
   - Skeleton arm (24,079 vertices, open edges): shoulder (-7.81, 0.29, 1.15), elbow (-7.27, 0.65, -0.18), wrist (-6.97, 0.75, -0.90), hand tip (-6.69, 0.93, -1.78); length 3.57 m; 5.7 ms. The finder for the mesh alone said "too long for this part (281 cm)". **Elbow (review fix):** the 60.7 degree bend at 0.83 m from the root lay in the middle of the humerus, 0.63 m from where the part's proportions put the elbow, and was taken for the elbow (0.6 m too high, 17 % of the arm). A bend now counts only within 10 % of the root-to-wrist length of the proportion; otherwise the elbow goes to the interior radius maximum (a joint is a bulge between two thinner shafts, 15 % above the window's median) nearest the proportion: here the distal end of the humerus (radius 1.8 times the window's median). The elbow moved 0.68 m; against the reviewer's reading of the true elbow (old position plus 0.6 m along the arm) it is 0.15 m away (4 % of the arm, was 0.6 m). The reading has an error of about 0.1 m. Upper arm 1.48 m, forearm 0.79 m. The alien arm uses the group guess, which does not use this rule: its joints are unchanged (elbow and wrist 1,538 mm apart, wrist 40 mm from the seam between the two meshes).
   - **Names that say nothing (review fix).** With every robot node renamed `Empty.NNN` / `Mesh.NNN` the proportion fallback along the hierarchy started at the centre of all pieces. When the names give fewer than three landmarks the guess is now the shape of the tree's pieces (the shape guess below). Measured against the named guess: shoulder 616 / elbow 428 / wrist 171 mm off with hierarchy proportions (the review: 623 / 428 / 397), now 223 / 42 / 60 mm with the shape of the pieces; the hand tip 92 against 105 mm.
5. **Nothing**: the part's default shape at the drop point on the view's focus plane, facing the view, scaled to the view. A release over the viewport with nothing under the cursor opens the adjust mode with it. Not for a spine (no default shape in this prototype), and not when the reason is the selection filter.

Each guess records its kind and confidence (`state["guess"]`), shown in the header in words (`SHORT_GUESS`).

### 3.2 The adjust mode: why gizmos, how it works

- **Gizmos, not a modal.** A modal operator owns the events, but the artist must orbit, pan, zoom and use the numpad while the handles are on screen. A `GizmoGroup` gets only the events that land on one of its gizmos and leaves the rest to the view. Proven live on both backends, with the adjust mode on and the handles still there:
  - right-mouse drag rotated the view 45.8 degrees;
  - middle-mouse drag panned it 0.565 m;
  - Alt+middle-mouse rotated 50.8 degrees;
  - numpad 3 then 1 turned the view 166 and 90 degrees.
- **The handle** is a Python gizmo (`BFA_RIG_GT_anchor`) with its own `test_select` (16 px), `invoke`, `modal` and `exit`, because the built-in move gizmo moves in the view plane only.
  - Dragging snaps to the middle of the thickness along the view ray through the mouse (entry and next surface of the same object, across the target objects).
  - Ctrl (or Alt) moves freely in the view plane. Shift moves along the line through the neighbouring joints.
  - Measured live: a handle put 80 mm off in depth snapped to within 0.5 mm of the centre depth (5.4 mm in all, about 1.5 px of mouse). With Ctrl: 134.5 mm moved, depth change 0.0 mm. With Shift: 126.3 mm, depth change 1.9 mm. With Alt the handle was not invoked (0 of 2 tries): the Alt+click never reaches the gizmo in this keymap.
- **Ghost bones and bend arrow** are `drop.preview_geometry` of the live anchors (one line per bone and a ring per joint, see below) plus a pink arrow along the elbow's bend (the pole direction of the IK). Moved anchors are blue with a star, guessed ones amber, the one under the mouse white and larger.
- **The header block.**
  - The 3D View header draws `draw_xform_template` between two spacers (menus left, view buttons right). The add-on wraps that one static method, so while the mode (or the offer, or Edit Mode on a kit rig) is on, the block takes the place of the transform settings (only while the adjust mode itself is on; the offer and the Edit Mode entry are drawn after them) and the transform settings return afterwards.
  - Block: title, how the guess was made, Build or Apply (scale 1.25), Cancel. At 1150 px region width or more it adds the checkboxes that apply (checkbox before label) and a small popover for the rest; below that it adds an Options popover.
  - Measured: window 1080 px (header 897 px): options in a popover; window 1500 px (header 1247 px): checkboxes inline.
- **The offer** is the same block in short form ("Arm.L built", Adjust). A timer ends it after 6 s (5.2 s measured) or at the next action (a change of active object, mode or selection): a click in the viewport ended it in 0.48 s.
- **Keys**: Enter builds or applies and Esc cancels while the mode is on (add-on keymap). A click on an object of the target toggles it; the press, release and click are consumed so the click does not also select.
- **Undo**: Build and Apply are one undo step each (operators with UNDO). The session lives in Python outside the undo stack. Objects are re-read by name before a build, and an `undo_post` / `redo_post` / `load_post` handler ends the session when what it adjusts is gone, also when only the part's collection is gone (a Ctrl+Z right after the drop).
- **Handle history (review fix).** Ctrl+Z while the mode is on took the file's undo and removed the build underneath (the session stayed with a broken part). The session now keeps its own history: a snapshot of every anchor, the moved sets and the taken objects before each handle drag, flip or piece toggle. Ctrl+Z (and Ctrl+Shift+Z) are add-on keymap items in the 3D View and Screen keymaps with a poll on the session, so over the viewport, the header or any panel they act on the session and never reach the file's undo. With no move left Ctrl+Z does nothing and the status bar says "Adjust: nothing to undo (no handle move left)". A click without a move, and an Esc during a drag, are no history steps. Live on both backends (A9): two drags, Ctrl+Z over the viewport back to the first move (0.0 mm), Ctrl+Z over the header back to the start, a third Ctrl+Z says nothing to undo, Ctrl+Shift+Z redoes, the rig and its collection are never gone, Cancel leaves 15 bones as built.
- **Narrow headers (review fix).** On a split 3D View the menus pushed Build and Cancel out of sight (538 px: only "Adjust: 5" showed). Build / Apply and Cancel now come first at narrow widths, and a timer collapses the area's menus (its own "Show Menus" switch) below 820 px of header width (UI-scale-free), drops the editor type button below 560 px, and puts both back when the header is wide again and when the session ends. Tiers by width: 1150 and over title, guess, Build, Cancel, checkboxes, popover; 800 to 1150 title, guess (or "N pieces already rigged: left out"), Build, Cancel, Options; 640 to 800 short title, Build, Cancel, popover; under 640 Build, Cancel, popover. Live on both backends at header widths 1247, 897, 697 and 541 / 536 px, each at UI scale 1, 1.25 and 0.8 (`hdr_*` screenshots): Build / Apply and Cancel are visible in all twelve per backend; the smallest unit width tried is 429 (536 px at scale 1.25).
- **Ghost bones and names (review fix).** The preview of a guess and of the adjust mode draws one line per bone of the chain and a small ring at each joint (the octahedral outlines read as a fan of lines from the shoulder on the robot). Handle names: all names up to 8 handles; with more only the hovered handle's part and moved handles, size scaled with the UI scale; the same rule for the "bends here" words.
- **Snap across pieces (review fix).** The handle snapped to the middle of the front piece only (depth error against the middle of the whole limb up to 159 mm on the robot, 26 mm on the skeleton). It now snaps to the middle between the first entry and the last exit across all target objects within a depth limit (the larger of 2 x the limb radius limit and half the limb length; the limit keeps a torso behind an arm out). Measured on the same rays as the review: robot 159 / 125 / 17 mm to 0.0 mm, skeleton 26 mm to 0.0 mm, light biped arm 0.0 mm to 0.0 mm.

### 3.3 Options and the non-destructive rules

- **Build makes the bones (recipe, description, sockets) and nothing else** by itself. The rig of a bones-only build stands in the frame of the single target object, else at the origin.
- **Parent objects to bones (rigid).**
  - Default on for several separate objects. Each object goes to the nearest deform bone by its bounding-box centre against the bone segments (pivots coincide on the robot arm).
  - Bone parenting with the world matrix kept: parent inverse = inverse of the bone's rest matrix at its tail. A sub-tree whose objects all go to one bone is parented by its top only.
  - Robot arm: 28 pieces, 5 sub-tree tops (`Shoulder_Joint`, `Bicep`, `Elbow_Joint`, `Rotator`, `Arm.001`), none moved when parented (largest matrix difference 1.7e-6). Posed elbow 40, wrist 50 and both: 24, 23 and 24 pieces moved, each rigid with its bone (largest deviation 0.001 mm), 0 pieces left behind, 0 pieces with changed vertex data. Remove restores every parent (0 differ, matrices identical).
  - Live (both backends): the same, plus one `ed.undo` restores every parent and removes the armature.
  - Skin and parent are exclusive (ticking one clears the other).
- **Skin the mesh.**
  - Offered and on only when the mesh is one object, closed (open edges at most 0.5 %), has no Armature modifier and no weights. A rig of this kit that already deforms the mesh is round 4's case (unchanged).
  - Offered, off, with a plain warning: the mesh has weights or another armature; or is not a closed skin; or the joints were guessed (not measured); or (a group of up to 4 meshes) several objects.
  - Not offered: a pile of pieces.
  - The seven test meshes of round 4 (light, heavy, female, male, the simple arm, the 3k booleaned arm, the 198k sculpt) all come out "simple": default on, as in round 4. The skeleton arm comes out off (2.07 % open edges).
- **A5 (Rigify test body, 666 vertices, 35 groups, Armature + Subdivision modifiers, parented to the Rigify rig).**
  - Guess "measured on the mesh: please check (an Armature modifier from RIG BIPED Light; vertex groups with weights)", skin off with the warning.
  - Build: bones only, in a new armature `RGF BIPED Light Rig`. Vertex groups 35 to 35, largest weight difference 0.0, modifiers and parent identical (headless and live, both backends).
  - Opt-in (headless): 6 new groups, original weights still identical (0 entries changed). The first version overwrote 295 entries of the Rigify groups because the kit's `DEF-upper_arm.L` groups carry the same names; the new bones are now named with a suffix (`.002`) when a group of that name exists. **The rule, decided after the review:** opt-in skinning on a mesh that already has weights or another armature adds the new bones' groups and ONE MORE Armature modifier (after the existing ones; the review saw the second modifier on a mesh that already had one), never touches the old weights, keeps the mesh's own parent, and gives the new rig as parent only to a mesh that had none (the review saw that too). The warning in the Options popover says so. A mesh with shared data (a linked duplicate) or library data is not offered skinning (it opens adjust, bones only, with a warning; the review's twin and override cases stay untouched and a reload is clean).
- **Envelopes.**
  - Each built deform bone gets head and tail radius from the measured limb radius (the centre line's radius at the bone's ends; the median over the tree's pieces when nothing was measured) and an envelope distance of 1.25 times that (0.037 m on the robot arm). The same radius defines the weight region, as in round 4.
  - **Do the weights get better with them? (like-for-like, the review's method.)** Heat weights (round 4's bind: weights around the part, the rest of the body held by the hold bone) against Blender's envelope weights from these envelopes (`bone.evaluate_envelope`, capped at 1), once raw (the whole body weighted by the arm bones alone, no hold bone: a torso vertex with a small arm weight follows the arm fully) and once with the same hold bone as the heat bind. One arm built on each body, posed (elbow 0.7, wrist 0.9, shoulder 0.5, elbow+wrist), edges stretched over 2x / over 4x / largest stretch. My first comparison used a different envelope run (fewer edges) and called the envelope "worse everywhere" for the wrong reason; these are the like-for-like numbers (headless `h5_*`, identical to the review's):

| Case | Heat (round 4's bind) | Envelope, raw (no hold bone) | Envelope with the same hold bone |
|---|---|---|---|
| light | 0 / 0 / 1.3x | 46 / 37 / 26.0x | 151 / 105 / 14.4x |
| heavy | 38 / 34 / 36.3x | 240 / 203 / 130.2x | 2,025 / 1,472 / 20.5x |
| female | 20 / 10 / 6.8x | 418 / 364 / 71.5x | 1,563 / 965 / 18.2x |
| male | 61 / 23 / 17.6x | 316 / 260 / 99.5x | 1,449 / 839 / 16.2x |
| alien arm (243,407 edges) | 32,577 / 15,208 / 50.9x | 1,417 / 626 / 524x | not run |
| skeleton arm (73,115 edges) | 78 / 0 / 3.4x | 102 / 101 / 38.5x | not run |

  - **Heat stays, but for a different reason than first written.** Raw, the envelope run stretches fewer edges than the held run but tears far worse; with the hold bone more edges stretch (more than heat on every body) while the worst stretch drops 2 to 6 times (to 14 to 21x). The envelope reach (radius plus 1.25 radius) also covers fewer vertices (106 of 666 on the light biped) than the heat region (135). Posed pictures of each: not checked. The envelopes are a picture of what each bone takes and the weight region.
  - Live, skinning the alien arm (two meshes): 24,896 / 10,837 / 34.6x of 243,407 edges, which is why it is off by default. The skeleton arm skinned (headless): 78 / 0 / 3.4x of 73,115, so for that open mesh skinning works and the warning is cautious.

### 3.4 Re-adjusting a built rig; Edit Mode

- **Stored on the rig** (prefix `bfa_rigging_`): on each part's bone collection the anchors (rig space), the moved names, the recipe the part was built from, the options (skin, parent), the guess, the suffixes, the bone list and the envelope radius. `bfa_rigging_kit` on the armature data tags the rig.
- **Adjust Rig** shows the anchors of all parts (5 parts: 26 anchors). Anchors of two parts that start within 2 mm are one point (the spine's shoulder socket and the arm's shoulder: 4 links on the character). Moving one moves both (live: dragging the shared socket marked `sock_shoulder_L` of the spine and `shoulder` of Arm.L).
- **Apply rebuilds only the parts whose anchors changed**, in place (`build.rebuild_part`).
  - The recipe's expressions are evaluated again with the new landmarks and only head, tail and roll of the bones are written; the pole angle is fitted again. Names, ids, constraints, drivers and properties stay.
  - Pieces parented to the part's bones are parented again with their old world matrices.
  - Weights are redone only where the option says so (the same blend a part added to a rig uses; every vertex sums to 1 again, minimum 0.999 measured).
- Headless on the light biped and the female: a shoulder socket 5 cm up and a knee 3 cm forward changed Spine, Arm.L and Leg.L; Arm.R and Leg.R were untouched.
  - Same bone names and ids. The Apply text used to say "Arm.L: 13 bones moved" and "Leg.L: 21 bones moved" (the number of bones written, not moved; review change 6); it now counts the bones that moved: live Spine 1, Arm.L 5, Leg.L 7 (an elbow Apply on Arm.R: 7). A keyed forearm still resolves (3 F-curves) and plays (0.63 at frame 10 between 0.4 and 0.9).
  - Edge stretch after against before: light 0 / 0 / 1.2x against 0 / 0 / 1.3x. Female with weights redone 44 / 24 / 11.4x against 53 / 24 / 11.4x, without 57 / 24 / 11.4x. The female's knee poses stretch the inner thighs before and after; that is round 4's known place.
- Live (both backends): the same on the light biped with the mouse and the header Apply (Spine 1, Arm.L 5, Leg.L 6 bones moved; Arm.R and Leg.R untouched), with a keyed pose and one undo.
- **Free bone edits are read back (review fix).** Before, moving the forearm bones 40 mm in Edit Mode and then Adjust Part with only the hand tip moved put the forearm back on the stored anchor, silently (the elbow handle showed 40 mm off the bone). Now, when Adjust Part / Adjust Rig opens, the landmarks of each part are read from the bones that start (or end) at them (fk_forearm starts at `elbow`, fk_hand ends at `hand_tip`, a spine socket bone starts at `sock_shoulder_L`; the bone that moved most when several share a landmark); where a bone is more than 1 mm from the stored anchor the handle shows the bone and is marked moved, and Apply keeps it. Headless (the review's 40 mm case): the elbow handle against the bone 40.0 mm to 0.0 mm; the edited forearm bones after a knee Apply 40.0 mm to 0.0 mm from their edited place and after a hand-tip Apply 40.0 to 0.0 mm; linked anchors are found from the stored positions.
- **Edit Mode, built**: entering Armature Edit Mode on a kit rig shows "Kit rig - Adjust Rig" in the header block (not forced; plain bone editing works). Inside adjust the same handles and Apply work, and Apply leaves Edit Mode on (live: Arm.R rebuilt, 6 bones moved, mode still EDIT_ARMATURE).
- **Edit Mode, after the review.** Order the reviewer proposed and this round followed as far as built: (1) Edit Mode stays plain bone editing with orientation, pivot and snapping kept and "Kit rig - Adjust Rig" offered after them (built); (2) the session reads its anchors from the current bones so a free edit is never undone silently and the part counts as edited by hand (built, above); (3) only then "adjust by default" as an option (not built). The original proposal, still open:
  - Edit Mode on a kit rig opens the adjust mode by default, with an "Edit bones freely" toggle in the same block (off: handles; on: plain editing).
  - The kit re-reads the anchors from the bones when Edit Mode is left, so a freely edited rig stays adjustable, and marks a part "edited by hand" when its bones no longer match its recipe.
  - Reason for not forcing it: symmetry, extrude and the other armature tools need the bones free, and stored anchors would silently disagree with the bones after a free edit.
  - Open for the maintainer: whether leaving Edit Mode after free edits should ask or just re-read.

### 3.5 Live table (checks passed / total; screenshots in `screens\<tag>_<backend>_<name>.png`)

| test | OpenGL | Vulkan | what it covers |
|---|---|---|---|
| a4 | 17/17 | 17/17 | clean arm: confident build, offer, expiry, click the offer, handles, mouse pan, right-mouse orbit, Alt+middle orbit, numpad, snap, Ctrl and Shift drags, Apply in place, keyed pose, undo |
| a4b | 3/3 | 3/3 | the offer ends at the next action; ignoring it changed nothing |
| a1 | 13/13 | 13/13 | robot arm: tree guess, adjust, navigation, handle drag, click toggles a piece, Build, 28 pieces parented, pose, undo |
| a2 | 10/10 | 10/10 | alien arm: group guess, skin popover with the warning, two handles, skin on, edge stretch, undo |
| a3 | 10/10 | 10/10 | skeleton arm: shape guess, skin off with reasons, bones only, undo |
| a5 | 4/4 | 4/4 | Rigify body: adjust opens, warning, bones only, groups, weights and modifiers identical |
| a6 | 17/17 | 17/17 | five parts: Object, Pose and Armature menus, sidebar and tool shelf tabs, Adjust Rig, shared socket and knee, Apply, keyed pose, Edit Mode header, Adjust Rig in Edit Mode, Apply in Edit Mode |
| a8_1080, a8_1500 | pass | pass | header block at window widths 1080 and 1500 |
| a9 | 8/8 | 8/8 | Ctrl+Z while adjusting: handle history, never the build; Ctrl+Shift+Z; nothing-to-undo message |
| a10 | 5/5 | 5/5 | second drop on a rigged robot: 21 pieces left out, header says so, nothing taken from the first rig |
| hdr_w1247, hdr_w897, hdr_w700, hdr_w538 | pass | pass | header at 1247, 897, 697 and 541/536 px, each at UI scale 1, 1.25, 0.8 (12 screenshots per backend: `hdr_<w>_<backend>_<w>_scale_<s>.png`); Build / Apply and Cancel visible in all |

Round 4's live set (now 22 tests: `l3_sculpt198k` aims at the 198k-vertex arm, `l3_sculpt` at the 2,990-vertex one; the review found `l3_sculpt` was the only live sculpt test) passes on both backends in the same run: l1, l2, l3 (six), l4, l5, rereg, l7, n1 to n7, stale_v4, first4. The reviewer's own live tests, run unchanged against the fixed add-on (a copy of their scripts in `rvfix\tests`; two expectations changed because the behaviour is the fixed one: Ctrl+Z puts the handle back, and the robot's sub-tree tops differ): nav 27/27, header 3/3, offer 11/11, guess 6/6, regress light 8/8, stand 3/3, sculpt 2/2, on both backends. The console logs of every live window (176) were scanned for Traceback, ValueError, KeyError, AttributeError, TypeError, RuntimeError, ReferenceError, NameError and "Error:": 0 lines. Run `python tests\live_table.py` and `python tests\scan_logs.py`.

### 3.6 Headless numbers

- `g1_guess`: robot, alien and skeleton guesses (3.1).
- `a1_robot_headless`: 28 pieces rigid, remove restores parents (3.3).
- `a5_foreign_*`: bones only and opt-in (3.3).
- `a23_*`: alien and skeleton, heat, envelope and none (3.3).
- `a6_rig_*`: Adjust Rig on the light biped and the female, with and without weights redone (3.4).
- `e1_envelope_*`: heat against envelope on four bodies (3.3).

### 3.7 Costs

Tree guess 10.5 ms (headless) and 11.6 ms (live); group guess 270 ms; shape guess 5.7 ms; robot Build 56 ms; alien Build with skin 4.7 s headless; Adjust Rig Apply on the light biped 0.15 s without weights, 0.25 s with; the female 0.34 s and 1.9 s.

### 3.8 Regression on the final code

- Round 4's headless set: 264 compared result fields identical to round 4 (finder found counts and joint medians for arm, leg and spine on four bodies and the sculpts, tears, weight sums, description validation, parts). Only timings vary.
- Round 4's live set, both backends: all pass. Four tests needed changed expectations because the new behaviour is the intended one:
  - `l3_light_hand`, `l3_apose_hand`, `n4` (a drop on the hand end): the root is far from the drop (a wrong-limb risk), so the adjust mode opens with "measured on the mesh: please check (the root is far from where you dropped)"; the test then presses Build and the old checks pass.
  - `l7` (the female at the shoulder pixel and empty space): the finder gives no limb, so the group or default guess opens the adjust mode (`group` for the shoulder, default for empty space); nothing is built and Cancel leaves the scene as it was.
- Bugs the regression found, fixed and rechecked: the eyes and clothes children hijack (3.1), a body parented to a rig taken for a tree, and an unbound variable in `remove_last_built`.
- After the review fixes (the last edit) the whole set was run again on both backends: round 4's headless set (264 fields identical again), my headless tests, the reviewer's headless tests (`rvfix\run_all_h.sh`: h1 to h8 on the fixed add-on, compared with the review's patched results: only the intended changes differ), round 4's live set, A1 to A10, the header width tests and the reviewer's live tests: all pass.

### 3.9 Failed, rough, not checked

Failed or rough:
- Alt+click does not reach a handle (Ctrl is the free key).
- Envelope weights are worse than heat.
- Skinning the alien arm is messy.
- The names of the handles of a whole character are drawn only for the hovered part and moved handles (they overlapped).
- From the front the alien arm's elbow and wrist handles overlap (the guess is good from the side).
- The header block replaces the transform settings while on and is not centred (section 2); the menus are collapsed on narrow headers while the mode is on.

Not checked:
- A real hand; other hardware; macOS and Linux; plain Blender.
- UI scales other than 0.8, 1 and 1.25; header widths under 429 UI units.
- Skinning a group of more than 4 meshes (not offered).
- Reskin on Apply, live (headless only); re-parenting on Apply with the parent option, headless only.
- Adjust Rig with the spine's hip or neck sockets moved; several 3D views open at once.
- Free bone edits followed by Adjust Rig in a window (headless only); the free-edit read-back for recipes whose landmark has no bone starting or ending at it.
- The correctness of the group guess at a torso seed.
- How often the "root far" rule triggers (it fired on the 3 hand-aim tests).

### 3.10 Files

Add-on `bfa_rigging\` (README.md; `guess.py`, `attach.py`, `adjust.py`, `adjust_ui.py` new in #7288; `drop.py`, `build.py`, `shelf.py` changed; LF line endings); asset tools in `tools\`; tests in `tests\` (new this round: `live_a9.py`, `live_a10.py`, `live_hdr.py`, `g2_guards.py`, `scan_logs.py`, `tests\edit_*.py` are edit helpers of the round); the reviewer's tests copied for the fixed add-on in `rvfix\` (`rvfix\tests`, results in `rvfix\results`); runners `run_fix.sh` (the whole set), `run_final.sh`, `run_last.sh`, `run_one.ps1`, `run_live_set.ps1`; `NATIVE_NEEDS.md`; `TRY_ME.md`.

## 4. After review

The independent review (`review\REVIEW.md`) found 12 changes to my claims and 18 defects. State after this round (before and after numbers; a live proof where it is a live thing):

| No. | Item | State |
|---|---|---|
| C1 | Robot wrist / shoulder / elbow "on the named nodes" (221 / 84 / 43 mm from the seams) | fixed: seam rule; 31 / 9 / 43 mm (elbow on the hinge, 0 mm from its centre); stated honestly in 3.1 |
| C2 | Alien "elbow and wrist close together" | claim corrected (1,538 mm apart, good from the side); guess unchanged |
| C3 | Skeleton "joints land on the bones" (elbow 0.6 m high) | fixed: elbow 0.68 m lower, about 0.15 m from the reviewer's reading; claim corrected |
| C4 | Envelope comparison not like-for-like | redone with the review's method, table in 3.3; "heat stays" kept, reason corrected |
| C5 | Opt-in "adds only the new bones' groups" | rule decided and stated (extra Armature modifier, parent rule), also in the warning text |
| C6 | "13 bones moved" | fixed: the moved count (Spine 1, Arm.L 5, Leg.L 7) |
| C7 | Apply re-parents pieces of the whole rig | fixed by the review patch (only objects with no parent are parented on Apply) |
| C8 | `or True` check in `a5_foreign_headless.py` | fixed: compares the Rigify rig's bone list before and after |
| C9 | Alt text in `adjust.py` | fixed (Ctrl; Alt+click never reaches a gizmo) |
| C10 | ValueError in 24 of 60 logs; scan only looked for Traceback | fixed (review patch); `scan_logs.py` looks for ValueError, KeyError, Error: and more; 176 live logs, 0 lines |
| C11 | Round 4 `l3_sculpt` aims at the small arm; 198k first search | test added (`l3_sculpt198k`, passes on both backends); first search on the 198k 278 ms (round 4) and 357 ms (now) in my run (the review: 242 and 322); the extra ~80 ms is the skin check of the mesh at the first hover; where round 4 said "no limb here" the adjust mode opens with a shape guess whose root is the hand end (Flip Root End) |
| C12 | "Replaces the transform settings ... while it is on" | corrected: only the active adjust mode replaces them (review patch); the offer and Edit Mode entry come after them |
| D1 | Edit Mode hides orientation, pivot, snapping | fixed by the review patch (live: `header_*_07_*`) |
| D2 | Ctrl+Z undoes the build, broken session | fixed: session ends when its part is gone (patch) and Ctrl+Z puts back the last handle move (A9, both backends) |
| D3 | Narrow header hides Build / Cancel | fixed: 538 / 697 / 897 / 1247 px at scale 1, 1.25, 0.8, both backends |
| D4 | Robot wrist mid-forearm | fixed (C1) |
| D5 | Skeleton elbow on the humerus | fixed (C3) |
| D6 | Left-out piece still follows | fixed by the review patch (0.0 mm; 27 objects in 6 sub-trees) |
| D7 | Apply re-parents other parts' pieces | fixed by the review patch (`h2_steal2`) |
| D8 | Second drop steals pieces from the first rig | fixed: pieces bone-parented to a kit rig are left out by default, header "21 pieces already rigged: left out"; live (A10, both backends): the second Build took 0 pieces |
| D9 | Tree guess ignores the selection filter | fixed by the review patch (targets 28 to 2) |
| D10 | Shared / library mesh data | fixed by the review patch (adjust opens, bones only, reload clean) |
| D11 | Free bone edits lost silently | fixed: anchors re-read from the bones (40.0 mm to 0.0 mm) |
| D12 | Console ValueError at every session start | fixed (review patch) |
| D13 | Snap lands in the front piece (up to 159 mm) | fixed: first entry to last exit within a limit (0.0 mm on the review's rays) |
| D14 | Names like Empty.NNN | fixed for the first minute: shape of the tree's pieces; 616 / 428 / 171 mm off the named guess (hierarchy proportions) to 223 / 42 / 60 mm |
| D15 | Offer after a new file | fixed: the offer is dropped when its rig or part is gone (reviewer's `lv_offer`, 11/11) |
| D16 | Handle names overlap | fixed: names for the hovered part and moved handles above 8 handles, scaled with the UI scale |
| D17 | Header wrap not guarded | fixed: `getattr`; with the method missing register still succeeds and prints one line (`g2_guards.py`); the shelf poll wrap is guarded the same way |
| D18 | Offer timer not removed at unregister; modifier order | timer fixed (`g2_guards.py`); the Armature modifier goes after existing ones (round 4's behaviour, kept and stated) |
| Also | CRLF line endings in the add-on | fixed: LF in every text file of the add-on |
| Also (screenshots) | ghost fan of lines on the robot | fixed: one line per bone |
| Also (screenshots) | header block "centred" | corrected in 2: measured, not centred in general |
