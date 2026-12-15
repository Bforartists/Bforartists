"""write_docs.py - writes FINDINGS.md and out/DONE.txt from out/manifest.json, out/checks.json, out/determinism.json."""
import json, os
H = os.path.dirname(os.path.abspath(__file__))
O = os.path.join(H, 'out')
man = json.load(open(os.path.join(O, 'manifest.json')))
chk = json.load(open(os.path.join(O, 'checks.json')))
det = json.load(open(os.path.join(O, 'determinism.json')))
L = ["# Test meshes with known centre lines (Quick Rig from Mesh, Quick Bendy Bone)", "",
"All 20 meshes are built by `build_meshes.py` from code alone (fixed seeds, CC0, free to publish). Every mesh is built from a skeleton and that skeleton is the ground truth (`out/<name>.skel.json`, format in the track rules). Metres, Z up, facing -Y, standing on Z = 0, transforms applied.", "",
"## Table (measured by the build script, `out/checks.json`)", "",
"| mesh | objects | triangles | shells | watertight | size x,y,z (m) | truth nodes/chains | inside fails | radius fails (of checked) |", "|---|---|---|---|---|---|---|---|---|"]
for n, m in man.items():
    c = chk[n]
    L.append("| %s | %d | %d | %d | %s | %s | %d/%d | %d/%d | %d (+%d end effect) of %d |" % (
        n, len(m['objects']), m['triangles'], m['shells'], 'yes' if m['watertight'] else 'no',
        ' x '.join('%.3f' % x for x in m['size_m']), m['truth_nodes'], m['truth_chains'],
        c['inside_fail'], c['inside_checked'], c['radius_fail'], c['radius_fail_end_effect'], c['radius_checked']))
L += ["", "## How each is built and why it is hard", ""]
for n, m in man.items():
    L.append("- **%s**: %s Hard: %s Built: %s." % (n, m['intended_use'], m['what_makes_it_hard'], m['built_with']))
L += ["", "## Checks", "",
"- Counts, shells (connected by shared vertices), watertight (every edge has exactly two faces), winding consistent, signed volume of every shell positive (closed meshes), zero-area faces: see `out/checks.json`. Zero-area faces: " + str(sum(c['zero_area_faces'] for c in chk.values())) + " in total.",
"- Truth inside the mesh: every truth node (except nodes in deliberate gaps) tested against each shell by the nearest-face-normal sign. Radius: distance to the surface of the shell that contains the node must be within 25 % of the truth radius (nodes of flat sheets, flat end faces and block ends are skipped and listed in the skel json as `skip_radius_check`; nodes close to a chain end where the end cap is nearer than the side are counted as end effect).",
"- Running the build twice: vertex and triangle counts identical for all meshes (%s). Coordinates identical for all but %s (the exact boolean of 28 tubes gives the same counts but not bit-identical coordinates)." % (det['all_counts_identical'], ', '.join(k for k, v in det['identical_geometry_hash'].items() if not v) or 'none'),
"- `score_selftest.py` passes (truth against itself for every mesh gives zeros; shifted, pruned, extended, cut and duplicated-node cases give the hand-computed numbers).", "",
"## Known flaws", "",
"- Truth radii of blobs (duck, teddy, balloon dog, glove) are the inscribed radius of the design shapes; after voxel remesh, smoothing and decimation the mesh differs by a few percent. Radius ratios (measured/design) have medians between 0.83 and 1.0; tail_fluffy 0.87 and glove 0.83 are by design (oval section, flattened fingers).",
"- Remaining radius failures sit at branch junctions (tree, cactus arms inside the trunk) where the nearest surface is the parent's.",
"- Remaining inside fails: balloon_dog ear nodes (2) and tree_bare_dense (4 nodes at junctions) - see checks.json for node ids.",
"- Flat things (starfish, glove palm, leaves, flower head, scarf) have no radius check: the truth radius is the in-plane half-width, the surface distance is the half thickness.",
"- The duck has no eyes; the octopus eyes are small bumps; the glove palm is rounder than a real hand; the lamp is simple.",
"- tree_bare height is 4.18 m including the round cap; tips thinner than 5 mm after decimation of blobs are not tested.",
"- Zero-area faces (area below 1e-10 m2): tree_bare 58, tree_bare_dense 435, from the exact boolean at crossings; all other meshes 0. Not cleaned.",
"- Shell variant of the tree is not watertight by design; tentacle_open is open by design.",
"- Pictures are a software painter's-algorithm drawing, not a render; they show front, side and top.", "",
"## Not checked", "",
"- Opening the .blend files in a window (only headless saves, reopened by no test). UV maps, materials: none exist.",
"- Whether other add-ons read the files; Blender (non-Bforartists) compatibility.",
"- Truth chains are by intent and were not reviewed by a rigger.", "",
"## Files", "",
"`build_meshes.py` (+ `meshlib.py`, `run_bfa.sh`), `draw_pics.py`, `score.py`, `score_selftest.py`, `write_docs.py`; outputs in `out/`: `testmeshes.blend`, `<name>.blend`, `<name>.skel.json`, `manifest.json`, `checks.json`, `contact_sheet.png`, `pics/`, `DONE.txt`."]
open(os.path.join(H, 'FINDINGS.md'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
open(os.path.join(O, 'DONE.txt'), 'w').write('\n'.join('%s: %d triangles, %d shells, watertight %s' % (n, m['triangles'], m['shells'], 'yes' if m['watertight'] else 'no') for n, m in man.items()) + '\n')
