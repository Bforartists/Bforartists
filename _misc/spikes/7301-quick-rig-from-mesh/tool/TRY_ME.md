# Quick Rig from Mesh (#7301): try it by hand

Select a mesh, press one button, get a rig you can pose at once. A research prototype (Python add-on `bfa_quick_rig`) to judge the result before a C++ port.
Nothing is installed: the launcher starts a separate Bforartists window with its own settings and loads the add-on and the current Quick Bendy Bone add-on (from `7292_bendy`).

## Start (PowerShell, in this folder)

```
.\launch_user_window.ps1 -Mesh duck          a rubber duck (fat blob: wings, neck, head, tail)
.\launch_user_window.ps1 -Mesh tree          a bare tree, 29 branch ends
.\launch_user_window.ps1 -Mesh tree_shells   the same tree as 28 loose, overlapping tubes
.\launch_user_window.ps1 -Mesh octopus       (also: teddy, tentacle, tail, glove, cactus, lamp, starfish)
.\launch_user_window.ps1 -Mesh all           19 test meshes in a grid: click one, then run the tool
.\launch_user_window.ps1 -Mesh C:\path\your.blend
.\launch_user_window.ps1 -Mesh duck -DryRun  only prints what it would start
```
Puppet Pose on a rig (the Puppet Pose prototype is read from its own folder; it makes its own working copy):
```
.\launch_puppet.ps1 -Rig duck               (also tree, teddy, octopus, tentacle: prepared rigged files in blend\rigged)
.\launch_puppet.ps1 -Blend D:\...\your_rigged.blend
```
The window works on a copy of the file (in `session\`), never on the original. Close it yourself when you are done.

## Things to test

1. Select the mesh (in the `all` file: click it). Object menu > Quick Rig from Mesh (the last entry, with an icon; in a small window scroll the menu down with the mouse wheel), or Add > Armature > Quick Rig from Mesh, or the Tool tab of the sidebar. You get one armature, drawn in front of the mesh; Ctrl+Z takes it away, Ctrl+Shift+Z brings it back.
2. Open the redo panel (the Last button in the top bar, or bottom left of the 3D view). Change Shape (Auto, Limbs and Sheets, Blob) and Detail on the duck: does Blob find the wings, does Limbs and Sheets lose them? Does Detail 0.2 remove small limbs and 0.9 keep stubs? (Detail 0.2 also removes the duck's wings and the teddy's limbs: say what you expected.)
3. Bone Length: Auto gives a limb a bone count from its length (tentacle about 7, a twig 2). Untick Auto and try 4 (more bones) and 16 (fewer). Straighten 0 and 2. Max Bones 40 on the tree. Root: Lowest Point, Thickest Point, 3D Cursor (move the cursor first).
4. Weights: Automatic (default), Smooth, Rigid Pieces (try it on the lamp), None. Go to Pose Mode (Shift+2), click the first bone of a limb and rotate it (Ctrl+E, or the rotation fields; R picks the Scale tool in the Bforartists keymap): does the mesh follow, does the rest stay?
5. Symmetry on the duck and the teddy: bones get `.L` and `.R`. Pose one side, then switch X-Mirror on in Pose Options and see if the other follows.
6. The `lamp` (7 objects) and `tree_shells`: loose parts. Several unrelated objects (select two meshes far apart, e.g. in the `all` file) should give two rigs under one `root`; touching parts one rig.
7. Run the tool twice on the same mesh: the second run refuses and says so. Object menu > Remove Quick Rig takes armature, modifier and the vertex groups named after its bones away.
8. With the rig made: select a chain's bones in Edit Mode (key 2, then click and Shift+click the bones) and use the Quick Bendy Bone entry of the Armature menu (the sister prototype is loaded). It switches the armature to B-Bone display. Remove Quick Rig still works afterwards; the bendy control shape object stays.
9. Puppet Pose: `launch_puppet.ps1 -Rig tentacle`, then drag a joint or the skin. Try the tree and the octopus too.
10. Where would you look for the entry? Which option do you never want in the redo panel? What name would you give it?

## Known limits (measured, see FINDINGS.md)

- The duck's wings have two bones each; the outer wing carries about 0.9 of its weight on the wing bones (Automatic), the inner wing shares half with the body.
- A dragon's wing membranes, a gingerbread man's head, a squid's fins are not found; a wrench's ring is a cut ring.
- The tree takes about 3 s, a 241k-triangle tree longer; voxel thinning (Blob) is slow on fine trees.
- Hard edges: with Smooth weights, bending the limbs of a fat body tears the surface (octopus: edges stretched up to 45 times). Keep Automatic.
- The teddy's legs and arms start at the middle of the body (no hip or shoulder joint) and the spine runs into one ear.
- Puppet Pose finds no limb pairs on these rigs: joints bend without limits.
- The robot arm's hand block is a separate piece with its own bone (not joined). The lamp rigid pieces follow the wrong bone for several parts.
- Modifiers that change the vertex count before the Armature modifier (Subdivision, Mirror) are not accounted for in the weights.
