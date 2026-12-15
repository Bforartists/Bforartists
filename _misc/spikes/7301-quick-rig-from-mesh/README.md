# Quick Rig from Mesh (#7301): research prototype, round 1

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

## Not included

Binary test files (rebuilt by `meshes/build_meshes.py`), logs, session copies, private settings folders, per-mesh result files and most pictures.
