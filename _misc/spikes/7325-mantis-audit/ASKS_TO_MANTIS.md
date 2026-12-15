# Eleven small asks for Mantis Rigging Nodes

Hello, and thank you for Mantis. We looked at version 0.13.4 (commit 9fb13d31) as a possible way to build rigs from joint positions that a user places in the 3D View, and we are very happy with what we found: a rig built from a graph poses identically after the add-on is switched off, in two programs (Bforartists 5.3.0 and Blender 5.4.0 Alpha), over several frames, including Stretch To, Damped Track, Spline IK, scripted drivers and a schema loop. No network, no subprocess, no script in the saved file. That is a rare and valuable property.

What follows is what we ran into while calling Mantis from Python, with the numbers we measured and how small we think each change is. Please treat them as suggestions; you know the code and we do not.

**1. Make a graph runnable without a node editor.**
Why: we call Mantis from our own add-on, with no node editor on screen. `tree.update_tree(None, force=True)` followed by `tree.execute_tree(context)` already works, which is great (about 5 ms parse and 5 ms execute for a 72-node arm). Two things still need an editor: the output sockets of a bone node for its custom properties are created in the node's `display_update` (a graph made by script must add them by hand), and exporting to `.rig` calls `update_tree` with the editor's context.
Measured: with `context.space_data` missing, `update_tree(context)` raises `'NoneType' object has no attribute 'path'`.
Size: small. Create the sockets when the tree is parsed, and let the export run without an editor.

**2. Execute into an existing armature without removing what the graph does not name.**
Why: executing a graph removes every bone, pose constraint, driver, bone collection and object property of the armature named by the Armature node. That makes a graph a whole character, and a user cannot add a graph-built arm to a rig that already has other parts.
Measured: a second graph naming the same armature left 0 of 10 bones of the first; everything not in the graph is deleted on each run.
Size: medium. A "merge" option on the Armature node (keep what the graph does not create) would be enough for us.

**3. Custom properties on Bone data, armature data and bone collections.**
Why: custom property nodes write to pose bones and the armature object. A rig description (ids, kinds, switch fields) naturally lives on Bone data, the armature data and bone collections, where it survives an armature copy and reads without a pose.
Measured: nothing written by a property node reached those places (read from the code; we write them ourselves after the run).
Size: small to medium: a "target" choice on the Custom Property node.

**4. A small, stable `.rig` export.**
Why: we would like to keep graphs in a repository and read their diffs. For a 72-node graph the export is 467 kB and 11,964 lines. It writes `__firstlineno__` and `__static_attributes__` (Python 3.13 class attributes) for the tree and for every node, and the tree's `hash_recursive`, which comes from Python's `hash()` of strings and, as far as we can read, changes between processes.
Measured: two exports in one session are byte-identical, and one changed value changes 4 lines, which is good. Export also failed on a Blender 5.4 Alpha build until we ignored the new `NodeTree.deep_hash` property (one entry in the ignore list).
Size: small. Skip names that start with a double underscore, skip hashes, and ignore properties that are not JSON-able instead of raising.

**5. Leave selection, active object and mode alone.**
Why: a run makes the armature the selected, active object, even when the user was working on something else.
Measured: with another object selected and active, after a run the armature became the selected, active object. Scene objects, frame and mode were unchanged.
Size: small. Restore the previous selection and active object at the end of a run.

**6. Set group inputs by name and get the bones made back.**
Why: from Python we write into input nodes by node name and read the result by guessing bone names. A call such as `execute(tree, inputs={"Shoulder": (x, y, z)})` that returns the armature and the names of the bones it made would make Mantis easy to use from other tools.
Measured: the arm graph's four joint inputs and the side were set through the input nodes' output sockets, and it worked (16 ms for a run).
Size: small. A thin public function over what exists.

**7. A clean switch-off, a few tests and one example graph.**
Why: when Mantis is switched off its handlers stay registered (10 of them) and the module stays imported. With a Mantis tree in the file, switching it off printed 45 tracebacks (`'NodeTree' object has no attribute 'is_quitting'`), apparently because the tree types are compared as one string (`['MantisTree, SchemaTree']`) in `unregister`. The repository has no tests and no example `.rig`, so we could not tell what a Blender change breaks.
Size: small for the unregister; tests and an example are as much work as you like.

**8. A collapsed bone node.**
Why: a Bone node is about 1,434 px tall at default zoom (it has about 70 sockets), so ten bones are a thin strip a few thousand pixels long and a rig is hard to read at a glance.
Measured: node sizes in the editor, 140 px wide; a vector node 48 px, a constraint node 246 to 268 px, a bone node 1,434 px.
Size: medium. A compact view with only the connected sockets, or panels that start closed.

**9. Roll back (or leave the armature untouched) when a run fails.**
Why: a run that fails half way leaves a half-built armature.
Measured: an exactly straight arm (a zero-length pole bone) left 7 of 10 bones, with no rollback.
Size: small to medium. Check the inputs first, or build into a temporary armature and swap on success.

**10. Build the per-tree caches when Mantis is switched on with trees already in the open file.**
Why: the caches are built in a file-load handler, so a tree that is already open when the add-on is enabled cannot run until the file is opened again.
Measured: enabling Mantis with a Mantis tree in the open file printed 45 tracebacks and the tree could not execute until reopening.
Size: small. Run the same cache build from `register()` for the trees already in the file.

**11. Declare the `files` permission in the manifest.**
Why: the add-on reads and writes `.rig` files and reads widget files, but the manifest has no `[permissions]` block, so users are not told. It makes the extension easier to trust.
Size: tiny. One line with a short reason.

Two smaller notes: a `SyntaxWarning` (invalid escape sequence `\w`) in `utilities/i_o.py` when the module is first compiled, and a Vector input node feeding a bone's tail fails (`bpy_prop_array - Vector`) because `matrix_from_head_tail` does not convert its arguments with `Vector(...)`; wrapping them is a one-line fix we can send as a patch if you like.

Thank you again, and please tell us if any of this is already planned or if a different approach would suit you better.

