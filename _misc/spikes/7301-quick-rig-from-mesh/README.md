# Quick Rig from Mesh (#7301): research prototype, rounds 1 and 2

Select a mesh no rig template fits (a rubber duck, a bare tree, an octopus, a tail), press one button, get a rig to pose with plain bones, bendy bones or the Puppet Pose prototype.

## Where to start

- `tool/TRY_ME.md`: how to start the prototype and a numbered list of things to test.
- `tool/review/REVIEW.md`: the independent review of the tool. Read it before `tool/FINDINGS.md`: the add-on in `tool/bfa_quick_rig/` is the reviewed and patched one (bone counts, root choice, method pick), so where the two differ the review is right.
- `methods/review/REVIEW.md`: why the tool is built on mesh contraction with voxel thinning for blob shapes, and why the sphere method was dropped.
- `pictures/`: the test meshes, the three methods side by side, the rigs, a window screenshot.

## Folders

| Folder | What |
|---|---|
| `meshes/` | Script that builds 20 test meshes from known skeletons (free to use, made by code), the ground truth format, the scorer and its self-test |
| `methods/m1_voxel/`, `m2_spheres/`, `m3_contract/` | Three ways to find the centre lines of a mesh, each with its record |
| `methods/review/` | The comparison on the 20 meshes and 8 unseen shapes |
| `tool/` | The add-on `bfa_quick_rig`, launchers, tests, records and its review |

## State

Works on the duck, the tree (also as loose overlapping tubes), the tentacle, the tail, the octopus, the cactus and the starfish. Known weak points, all in the review: limbs of a teddy-like body start at the body centre line (no hip or shoulder joint), a flat palm becomes a ladder of short links, Puppet Pose accepts the rigs but finds no limb pairs, a low Detail setting removes real limbs. A second round works on these.

## Round 2

`round2/` holds the second round, reviewed and patched. Start there for a hands-on test: `round2/tool/TRY_ME.md`.

- `round2/tool/`: the current add-on and launchers. It replaces `tool/bfa_quick_rig/`, which stays as the round 1 record.
- `round2/review/REVIEW_R2.md`: the independent review, with seven shapes made after the round was finished. Read it before `round2/FINDINGS_R2.md`.
- `round2/pictures/`: before and after joints, the posed lamp, the new shapes, a window screenshot.

What changed: a limb starts where it leaves the body, so hips and shoulders bend at the surface. The main chain follows the biggest part. Puppet Pose finds the limbs of a teddy or a human figure. Detail drops the smallest limbs first. Assemblies of separate parts get one bone per part. The rig is recognised by data, so Remove works after bones are renamed. The menu entry sits in Object > Parent.

Still weak: flat wings, ears and flippers are often missed, a flat palm is a ladder of short links, trousers get one ankle-to-ankle chain, role names are guesses.

## Not included

Binary test files (rebuilt by `meshes/build_meshes.py`), logs, session copies, private settings folders, per-mesh result files and most pictures.
