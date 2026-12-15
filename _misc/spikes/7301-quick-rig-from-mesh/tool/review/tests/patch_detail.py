"""patch_detail.py - review patch (graph.centre_line): Auto picks the method at the default Detail, then Detail only prunes."""
import os, sys
D = sys.argv[1]
p = os.path.join(D, 'graph.py'); s = open(p).read()
old = '''    The ends are counted on the graphs after join_pieces, so both are seen as the tool sees them."""
    info = {'timing': {}}'''
new = '''    The ends are counted on the graphs after join_pieces, so both are seen as the tool sees them.
    Review patch: the pick is made at the default Detail (AUTO_PICK_DETAIL) and the picked method then runs at the Detail asked for.
    Before, Detail changed the pick itself: the octopus lost all eight arms at Detail 0.2 (contraction pruned them, voxel thinning had
    "too many" ends) and the duck lost its wings at 0.9 (voxel thinning kept stubs, so contraction was taken). Cost: one more
    centre-line run when Detail is not the default."""
    if shape == 'AUTO' and abs(detail - AUTO_PICK_DETAIL) > 1e-6:
        t0 = time.perf_counter()
        _n, _e, pinfo = centre_line(objects, 'AUTO', AUTO_PICK_DETAIL, voxel_budget, voxel_max_ends)
        pick = pinfo['method']
        nodes, edges, info = centre_line(objects, pick, detail, voxel_budget, voxel_max_ends)
        info['auto'] = dict(pinfo.get('auto', {}), picked=pick, picked_at_detail=AUTO_PICK_DETAIL)
        info['timing']['auto_pick'] = time.perf_counter() - t0
        return nodes, edges, info
    info = {'timing': {}}'''
assert old in s; s = s.replace(old, new)
old = "def centre_line(objects, shape='AUTO', detail=0.6, voxel_budget=6_000_000, voxel_max_ends=12):"
new = "AUTO_PICK_DETAIL = 0.6   # review patch: Auto decides the method at this Detail (the operator's default)\n\n\n" + old
assert old in s; s = s.replace(old, new)
open(p, 'w').write(s)
print('patched')
