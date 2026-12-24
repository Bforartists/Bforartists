p = "code_patched/bfa_rigging/flat_chain.py"
s = open(p, "rb").read().decode("utf-8")
old = '''    cu, cv = F.shape(torso)["centre"]
    heads = [q'''
new = '''    cu, cv = F.shape(torso)["centre"]
    top = float(F.cells(torso)[:, 1].max())
    # BFA #7394 - a broad upright body (monster, robot) has its head over the middle: read as four-legged it lost the head, and its legs were named Front and Hind and left the hip sockets
    if any(q is not torso and q.id not in backdrops(F) and F.shape(q)["centre"][1] > top and abs(F.shape(q)["centre"][0] - cu) < 0.25 * wide and touches(F, torso, q) for q in F.pieces):
        return 0
    heads = [q'''
assert s.count(old) == 1
open(p, "wb").write(s.replace(old, new).encode("utf-8"))
