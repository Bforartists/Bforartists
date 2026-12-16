# Quick Rig from Mesh (#7301), round 2: try it by hand

Select a mesh, press one button, get a rig you can pose at once. A research prototype (Python add-on `bfa_quick_rig`) to judge the result before a C++ port.
Nothing is installed: the launcher starts a separate Bforartists window with its own settings and loads the add-on and the current Quick Bendy Bone add-on (from `7292_bendy`).
What changed since round 1 is in the list "What is new" below; the numbers are in `FINDINGS_R2.md` of round 2 and in the review `REVIEW_R2.md`, both in this folder.
This copy carries the review's patches (listed at the end of "What is new").

## Start (PowerShell, in this folder)

```
.\launch_user_window.ps1 -Mesh teddy         a teddy bear: spine, head, two arms, two legs (the main test for hips and shoulders)
.\launch_user_window.ps1 -Mesh duck          a rubber duck (fat blob: wings, neck, head, tail)
.\launch_user_window.ps1 -Mesh glove         a hand with five fingers
.\launch_user_window.ps1 -Mesh tree          a bare tree, 29 branch ends
.\launch_user_window.ps1 -Mesh lamp          a desk lamp made of 7 objects (one bone per part)
.\launch_user_window.ps1 -Mesh chair         a chair of 6 separate parts
.\launch_user_window.ps1 -Mesh trousers      an open cloth-like mesh
.\launch_user_window.ps1 -Mesh octopus       (also: tentacle, tail, cactus, starfish, tree_shells, trex, spider, centipede, coral, hand_long)
.\launch_user_window.ps1 -Mesh all           19 test meshes in a grid: click one, then run the tool
.\launch_user_window.ps1 -Mesh heldout\mannequin.blend   a plain human figure (one of the review's seven new shapes; also frog, lizard, elephant, seal, eagle, ant)
.\launch_user_window.ps1 -Mesh C:\path\your.blend
.\launch_user_window.ps1 -Mesh teddy -DryRun  only prints what it would start
```
Puppet Pose on a rig (the Puppet Pose prototype is read from its own folder; it makes its own working copy):
```
.\launch_puppet.ps1 -Rig teddy               (also duck, tree, octopus, tentacle: prepared rigged files in blend\rigged, made with this version)
.\launch_puppet.ps1 -Blend D:\...\your_rigged.blend
```
The window works on a copy of the file (in `session\`), never on the original. Close it yourself when you are done.

## What is new in round 2

- A limb starts where it leaves the body (hip, shoulder), not on the body's centre line. It hangs on the nearest body bone with a parent link that is not connected (a dotted line in Pose Mode).
- The main chain continues into the biggest part (the teddy's spine ends in the head, not in an ear); a pair of ears or horns that mirror each other does not continue the spine.
- Mirror symmetric shapes get names by role where it is clear: `spine`, `head`, `arm.L`, `leg.L`, `wing.L`, `tail`, `neck`; a tree and everything without a mirror pair keep `main`, `limb.A`, `limb.B`.
- Detail is now the size of the smallest limb that gets a bone chain. 0.2 drops ears, snouts, beak bumps and thin twigs and keeps arms, legs and wings. The default 0.6 leaves what the centre line found.
- Parts that are separate closed objects touching each other (lamp, chair, robot arm) get one bone per part with the joint at the contact, and rigid weights. Open cloth-like meshes (trousers) are taken as Blob.
- The rig is recognised by data, not by bone names: Remove and the second-run refusal work after you rename the bones or run Quick Bendy Bone. Remove also deletes the bendy shape object when nothing else uses it.
- The menu entries moved: Object > Parent > Quick Rig from Mesh (and Remove Quick Rig). Add > Armature and the sidebar Tool tab are unchanged.
- Redo panel: a new option In Front (default on) and the Shape entry Separate Pieces.
- Review patches: a limb that hugs the body (the duck's wings) starts halfway along it instead of near its tip, so it can still be lifted;
  on a mirror symmetric shape a side limb never continues the main chain (on a standing human figure the spine used to turn at the chest and run down one leg);
  Remove deletes only the bone shape object that Quick Bendy Bone made, never an object of your own used as a bone shape.

## Things to test

1. Select the mesh (in the `all` file: click it). Object menu > Parent (move the mouse over it; the entry is at the bottom of its menu; the menu is longer or shorter depending on what is selected), or Add > Armature > Quick Rig from Mesh, or the button in the Tool tab of the sidebar. You get one armature, drawn in front of the mesh. Ctrl+Z takes it away, Ctrl+Shift+Z brings it back.
2. Teddy: look at the hips and shoulders in front view. Does each joint sit where you would put it? Pose Mode (Shift+2), click the first bone of an arm or a leg (the one with the dotted link) and rotate it (Ctrl+E, type 30, Enter; in the Bforartists keymap R only picks the Scale tool): does the limb turn about the joint at the body surface, does the body stay, is the skin smooth at the joint?
3. Open the redo panel (the Last button in the top bar, or bottom left of the 3D view). Detail 0.2 on the duck and the teddy: the wings and the arms and legs stay, the snout and one ear go (the other ear is a longer chain and stays). Detail 0.9: stubs come back. Shape: Auto, Limbs and Sheets, Blob, Separate Pieces.
4. Bone Length: Auto gives a limb a bone count from its length. Untick Auto and try 4 (more bones) and 16 (fewer); on fat short shapes such as the teddy the count hardly changes (26 bones for both at Detail 0.9), try the tentacle or the tree. Straighten 0 and 2. Max Bones 40 on the tree. Root: Lowest Point, Thickest Point, 3D Cursor (move the cursor first). In Front off: the bones hide inside the mesh again.
5. Weights: Automatic (default), Smooth, Rigid Pieces, None. Lamp and chair use rigid weights by themselves (one bone per part): pose the lower arm of the lamp, the arm and the head follow, the base stays. Every part must be selected: the window opens with all parts selected; after a click on one part, press A (Select All) before you run the tool, otherwise only that part gets a bone.
6. Trousers: Shape Auto picks Blob: one chain of 6 bones from one ankle over the crotch down to the other ankle (the waist has no bone and the root sits at an ankle). Switch to Limbs and Sheets in the redo panel (about 28 bones) and see the fans at the open rims.
7. Symmetry on the duck, the teddy and the T-rex: bones get `.L` and `.R`. Pose one side, then switch X-Mirror on in Pose Options and see if the other follows.
8. Run the tool twice on the same mesh: the second run refuses and says so. Rename a few bones (double click in the Outliner, or F2 in Pose Mode on the active bone), run again: still refused. Object menu > Parent > Remove Quick Rig takes armature, modifier and the vertex groups away.
9. With the rig made: Edit Mode (key 2), click once in empty space (a click on a bone that is already selected picks the bone behind it), then click and Shift+click the bones of one limb, Armature menu > Quick Bendy Bone (the sister prototype is loaded). Remove Quick Rig still works afterwards and also removes the bendy shape object.
10. Puppet Pose: `launch_puppet.ps1 -Rig teddy`, then drag a hand or a foot. The map should find four limbs and two feet (default pins are off in this launch form; the feet touch the ground, so P pins them). Try the octopus and the tree too: they stay without limbs on purpose.
11. Where would you look for the entry? Which option do you never want in the redo panel? What name would you give it?

## Known limits (measured, see FINDINGS_R2.md and REVIEW_R2.md)

- Trousers get one chain from ankle to ankle (see step 6), not a waist root with two legs.
- Role names are guesses and some are wrong: the duck's tail is called `neck` and its wings `arm`, the dragon's head `tail`, the balloon dog's ears `arm.B`. Names do not change how the rig poses.
- On shapes made after round 2 (frog, lizard, human figure, elephant, seal, eagle, ant): flat wings, ears and flippers are often not found (eagle, elephant, seal), a frog's folded hind legs do not follow their bone, an ant gets 41 bones against about 25.
- The teddy's head is a fork at the top of the neck with one long and one short ear chain: the two ears are not a mirror pair, so the Puppet Pose map takes the head, not the chest, as its chest joint (limbs and feet are still found). The same on the giraffe.
- The glove's palm still has two junctions 1.9 radii apart (a flat palm has a small inside radius); merging at one radius leaves them, merging at two radii breaks the balloon dog's legs. The palm is a short ladder of links.
- The octopus has no mirror pairs the Puppet Pose map accepts (arms radially around the body), so it has no chest, no limits and no pins. The tree has no limbs and no pins either; the map gives its trunk a chest and joint limits (a stiffer trunk when you drag, not checked).
- Bone chains cut a few percent off thin, long limbs (spider legs, centipede legs) to avoid a joint for every wiggle: on 6 of 38 shapes a bone chain is more than 1.5 local radii off the centre line (7 in round 1), and by more than that on the teddy's head ear chain (2.35).
- Fewer vertices of a limb root move rigidly with the limb than in round 1 (follow 0.888 against 0.942 over 38 shapes). Most of that is the body between the centre line and the surface, which a joint at the surface rightly leaves with the body: counting only the limb outside the body it is 0.965 against 0.977. The skin is smoother at the joint.
- In Front draws the bones over thin parts (the lamp's arms disappear behind wide bones); untick In Front in the redo panel to see the mesh.
- Separate Pieces: a part that touches nothing of the group (a gap wider than 0.35 of its thickness) is not in the group and follows the nearest bone. Parts need to be closed (watertight) objects.
- A dragon's wing membranes, a gingerbread man's head and a squid's fins are not found; a wrench's ring is a cut ring.
- The tree takes about 3 s, a 241k-triangle tree longer; voxel thinning (Blob) is slow on fine trees.
- With Smooth weights, bending the limbs of a fat body tears the surface (octopus: edges stretched up to 45 times). Keep Automatic.
- Modifiers that change the vertex count before the Armature modifier (Subdivision, Mirror) are not accounted for in the weights.
