# Test meshes with known centre lines (Quick Rig from Mesh, Quick Bendy Bone)

All 20 meshes are built by `build_meshes.py` from code alone (fixed seeds, CC0, free to publish). Every mesh is built from a skeleton and that skeleton is the ground truth (`out/<name>.skel.json`, format in the track rules). Metres, Z up, facing -Y, standing on Z = 0, transforms applied.

## Table (measured by the build script, `out/checks.json`)

| mesh | objects | triangles | shells | watertight | size x,y,z (m) | truth nodes/chains | inside fails | radius fails (of checked) |
|---|---|---|---|---|---|---|---|---|
| duck_rubber | 1 | 8000 | 1 | yes | 0.086 x 0.149 x 0.102 | 39/6 | 0/39 | 0 (+4 end effect) of 25 |
| tree_bare | 1 | 30494 | 1 | yes | 2.295 x 2.955 x 4.180 | 804/28 | 0/804 | 3 (+0 end effect) of 804 |
| tree_bare_shells | 28 | 21708 | 28 | no | 2.295 x 2.955 x 4.180 | 804/28 | 0/804 | 3 (+0 end effect) of 804 |
| tree_bare_dense | 1 | 241082 | 1 | yes | 2.295 x 2.959 x 4.196 | 2677/28 | 4/2677 | 20 (+0 end effect) of 2673 |
| tentacle | 1 | 4640 | 1 | yes | 0.398 x 0.120 x 1.359 | 108/1 | 0/108 | 0 (+0 end effect) of 108 |
| snake_coiled | 1 | 7224 | 1 | yes | 0.560 x 0.603 x 0.114 | 252/1 | 0/252 | 0 (+0 end effect) of 252 |
| tail_fluffy | 1 | 5880 | 1 | yes | 0.150 x 0.542 x 0.469 | 95/1 | 0/95 | 0 (+0 end effect) of 95 |
| hose_loop | 1 | 5344 | 1 | yes | 0.656 x 0.628 x 0.137 | 167/1 | 0/167 | 0 (+0 end effect) of 167 |
| octopus | 1 | 14000 | 1 | yes | 0.527 x 0.527 x 0.220 | 207/9 | 0/207 | 0 (+2 end effect) of 207 |
| starfish | 1 | 9000 | 1 | yes | 0.292 x 0.282 x 0.034 | 76/5 | 0/76 | 0 (+0 end effect) of 0 |
| glove_hand | 1 | 10000 | 1 | yes | 0.152 x 0.044 x 0.194 | 74/6 | 0/74 | 0 (+0 end effect) of 53 |
| cactus | 1 | 16000 | 1 | yes | 0.674 x 0.191 x 1.250 | 69/3 | 0/69 | 2 (+0 end effect) of 69 |
| teddy_biped | 1 | 12000 | 1 | yes | 0.404 x 0.170 x 0.422 | 95/8 | 0/95 | 0 (+2 end effect) of 94 |
| balloon_dog | 1 | 9000 | 1 | yes | 0.113 x 0.409 x 0.288 | 126/10 | 2/126 | 2 (+0 end effect) of 122 |
| flower_stalk | 1 | 29998 | 1 | yes | 0.286 x 0.158 x 0.543 | 100/7 | 0/100 | 0 (+0 end effect) of 64 |
| lamp_desk | 7 | 2544 | 8 | yes | 0.180 x 0.315 x 0.494 | 59/4 | 0/59 | 0 (+0 end effect) of 48 |
| scarf_ribbon | 1 | 9984 | 1 | yes | 1.570 x 0.338 x 0.087 | 154/1 | 0/154 | 0 (+0 end effect) of 0 |
| duck_rubber_lowpoly | 1 | 400 | 1 | yes | 0.086 x 0.148 x 0.102 | 39/6 | 0/39 | 0 (+4 end effect) of 25 |
| tentacle_open | 1 | 4403 | 1 | no | 0.398 x 0.120 x 1.336 | 108/1 | 0/108 | 0 (+0 end effect) of 108 |
| robot_arm_blocks | 1 | 480 | 3 | yes | 0.080 x 0.364 x 0.412 | 30/3 | 0/28 | 1 (+0 end effect) of 18 |

## How each is built and why it is hard

- **duck_rubber**: Blob test: centre-line methods that over-branch; a rig with body, neck, head, tail and two wings. Hard: It is a blob: no tube shapes; the head, body and wings are all fat and merge. Built: six ellipsoids + two tubes, voxel remesh 2.2 mm, smoothed, decimated.
- **tree_bare**: Branching test: leafless tree, 3 levels of branching, thin twigs. Compare centre-line graphs. Hard: Thin twigs (5 mm) next to a thick trunk; many branch points; slight bends. Built: one swept tube per branch (16 sides, 3 cm rings), exact boolean union into one shell.
- **tree_bare_shells**: The same tree the way tree assets usually come: one tube per branch, not joined, intersecting. Hard: Many shells; open ends inside the parent; no watertight volume as a whole. Built: one swept tube per chain (12 sides), branch base ends open, trunk base and all tips capped (round).
- **tree_bare_dense**: Speed test: the same tree at about 250k triangles. Hard: Size: slow methods that sample every vertex get 8 times the work. Built: as tree_bare with 44 sides and 9 mm rings, exact boolean union.
- **tentacle**: Single chain: bendy bones along a curved tube; the base for Quick Bendy Bone. Hard: Strong taper (11 to 1 mm radius); S bend. Built: one swept tube, 20 sides, round caps.
- **snake_coiled**: Long chain that coils: needs many bones along one path; passes must not merge. Hard: Neighbouring passes lie about one diameter apart (surface gap about 4 cm) and a method that smooths or thins by distance may bridge them. Built: one swept tube along a spiral, 14 sides.
- **tail_fluffy**: Chain with a fat middle and thin ends; Bendy Bone width and envelope test. Hard: Radius changes by a factor of 20 along the chain; cross-section is slightly oval. Built: one swept tube with an oval section (width radius = truth radius, thickness 88 %).
- **hose_loop**: A closed loop: a cycle has no ends, so end-based logic fails; a rig needs a break point. Hard: Zero end points and zero branch points; the graph is one cycle. Built: one closed swept tube (torus-like, wavy in Z).
- **octopus**: Radial branching: eight arms leave one head; test of a many-way branch point. Hard: Eight branches meet at the head; arms curl and nearly touch the ground; thin tips. Built: ellipsoid head + eight swept tubes, voxel remesh 1.6 mm, smoothed, decimated.
- **starfish**: Flat radial shape: five arms in a plane, thin in Z; thickness is not the width. Hard: Thin sheet: surface distance measures half thickness, not half width; truth radius is the in-plane width. Built: central lens + five flattened tubes, voxel remesh 1.6 mm, smoothed, decimated.
- **glove_hand**: Flat palm with five fingers: finger chains joined to a flat palm; the palm has no tube centre line. Hard: The palm is a flat slab (thickness 3.6 cm, width 9 cm); fingers are thin and touch at the base. Built: flattened ellipsoid palm + cuff + five tubes, voxel remesh 1.8 mm, smoothed, decimated.
- **cactus**: Thick trunk with two thick arms that bend up: thick limbs with few branches. Hard: Thick tubes: a method that thins to a skeleton by erosion sees a fat blob; ribbed surface. Built: one trunk tube + two arm tubes with 8/6 ribs, voxel remesh 4 mm, smoothed, decimated.
- **teddy_biped**: A biped for the Puppet Pose pairing: body, head, two ears, two arms, two legs; A-pose. Hard: Fat limbs that touch the body; ears and head close together; the arms hang close to the torso. Built: ellipsoids + four swept tubes, voxel remesh 3.2 mm, smoothed, decimated.
- **balloon_dog**: Quadruped made of tube segments with pinched joints; the radius changes at the pinches. Hard: Pinched twists are thin necks where a distance-based method may cut the chain; four legs close together. Built: prolate ellipsoid lobes (pinched where they overlap) + tail tube, voxel remesh 3 mm, smoothed, decimated.
- **flower_stalk**: Thin tubes plus flat sheets: stem and side stems are tubes, leaves and head are thin sheets (3 mm). Hard: Mixed: 5 mm tubes and 3 mm sheets in one shell; sheets have no tube centre line. Built: tubes + flattened ellipsoids + a petal disc, voxel remesh 1.1 mm, smoothed, decimated.
- **lamp_desk**: Rigid parts: the rig is a hinge chain, each part moves rigidly; skinning by object. Hard: Several objects (7), overlapping at the hinges; parts are not one surface. Built: tubes (discs, rods, hinge cylinders, shade) as separate objects; the head object has two shells.
- **scarf_ribbon**: A sheet, not a tube: long flat ribbon, 10 cm wide and 5 mm thick; chain along the middle. Hard: The thickness is 5 mm: distance to the surface measures 2.5 mm, not the 5 cm half-width. Built: one swept rounded-box section (10 cm x 5 mm, exponent 8) along a wavy path.
- **duck_rubber_lowpoly**: The same duck at about 400 triangles: does the method still find the shape on a coarse mesh? Hard: Coarse faces, so the surface distance is noisy and features such as the beak are a few triangles. Built: the duck decimated (collapse) to 400 triangles.
- **tentacle_open**: The tentacle with the base cap removed and four holes: methods that need a watertight mesh. Hard: Not watertight: inside/outside tests and volume methods break; surface methods still work. Built: the tentacle with base cap and four face patches deleted.
- **robot_arm_blocks**: An arm of three boxes with gaps: one object, three shells; the rig must bridge the gaps. Hard: Three disconnected shells (gaps of 3 cm) in one object; a method that follows the surface finds three components while the artist wants one chain. Built: three rounded boxes (exponent 8) in one object; the truth graph is connected across the gaps.

## Checks

- Counts, shells (connected by shared vertices), watertight (every edge has exactly two faces), winding consistent, signed volume of every shell positive (closed meshes), zero-area faces: see `out/checks.json`. Zero-area faces: 493 in total.
- Truth inside the mesh: every truth node (except nodes in deliberate gaps) tested against each shell by the nearest-face-normal sign. Radius: distance to the surface of the shell that contains the node must be within 25 % of the truth radius (nodes of flat sheets, flat end faces and block ends are skipped and listed in the skel json as `skip_radius_check`; nodes close to a chain end where the end cap is nearer than the side are counted as end effect).
- Running the build twice: vertex and triangle counts identical for all meshes (True). Coordinates identical for all but tree_bare_dense (the exact boolean of 28 tubes gives the same counts but not bit-identical coordinates).
- `score_selftest.py` passes (truth against itself for every mesh gives zeros; shifted, pruned, extended, cut and duplicated-node cases give the hand-computed numbers).

## Known flaws

- Truth radii of blobs (duck, teddy, balloon dog, glove) are the inscribed radius of the design shapes; after voxel remesh, smoothing and decimation the mesh differs by a few percent. Radius ratios (measured/design) have medians between 0.83 and 1.0; tail_fluffy 0.87 and glove 0.83 are by design (oval section, flattened fingers).
- Remaining radius failures sit at branch junctions (tree, cactus arms inside the trunk) where the nearest surface is the parent's.
- Remaining inside fails: balloon_dog ear nodes (2) and tree_bare_dense (4 nodes at junctions) - see checks.json for node ids.
- Flat things (starfish, glove palm, leaves, flower head, scarf) have no radius check: the truth radius is the in-plane half-width, the surface distance is the half thickness.
- The duck has no eyes; the octopus eyes are small bumps; the glove palm is rounder than a real hand; the lamp is simple.
- tree_bare height is 4.18 m including the round cap; tips thinner than 5 mm after decimation of blobs are not tested.
- Zero-area faces (area below 1e-10 m2): tree_bare 58, tree_bare_dense 435, from the exact boolean at crossings; all other meshes 0. Not cleaned.
- Shell variant of the tree is not watertight by design; tentacle_open is open by design.
- Pictures are a software painter's-algorithm drawing, not a render; they show front, side and top.

## Not checked

- Opening the .blend files in a window (only headless saves, reopened by no test). UV maps, materials: none exist.
- Whether other add-ons read the files; Blender (non-Bforartists) compatibility.
- Truth chains are by intent and were not reviewed by a rigger.

## Files

`build_meshes.py` (+ `meshlib.py`, `run_bfa.sh`), `draw_pics.py`, `score.py`, `score_selftest.py`, `write_docs.py`; outputs in `out/`: `testmeshes.blend`, `<name>.blend`, `<name>.skel.json`, `manifest.json`, `checks.json`, `contact_sheet.png`, `pics/`, `DONE.txt`.
