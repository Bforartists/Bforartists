import sys
D=sys.argv[1]
def edit(f, pairs):
    p=D+"/"+f; s=open(p,newline='').read(); nl='\r\n' if '\r\n' in s else '\n'
    for a,b in pairs:
        a,b=a.replace('\n',nl),b.replace('\n',nl)
        assert s.count(a)==1,(f,s.count(a),a)
        s=s.replace(a,b)
    open(p,'w',newline='').write(s)
edit("flat_chain.py",[('''            if not is_body(F, q) and F.shape(q)["length"] >''','''            if not is_body(F, q) and q.id not in backdrops(F) and F.shape(q)["length"] >''')])
edit("drop.py",[
('''    if (state.get("guess") or {}).get("kind") in ("tree", "group", "shape", "default", "flat"):          # BFA #7394 - flat
''','''    if state.get("flat") is not None:          # BFA #7394 - which side of its own body: a character away from the world origin had two left arms (Arm.L and Arm.L.001)
        from . import flat_chain
        side = flat_chain.side_of(state["flat"])
        if side:
            return side
    if (state.get("guess") or {}).get("kind") in ("tree", "group", "shape", "default", "flat"):          # BFA #7394 - flat
'''),
])
p=D+"/flat_chain.py"; s=open(p,newline='').read()
s=s.replace('''def choose_under_cursor(F, hits, leg):''','''def side_of(model):
    """BFA #7394 - L or R of the character: its left is +X (or the viewer's right where the plane has no X). None without a body, or when the root is on its middle."""
    F = model["F"]
    body = [q for q in bodies(F) if q.id in model["comp"]]
    if not body or not model["joints"]:
        return None
    q = max(body, key=lambda q: F.shape(q)["area"])
    off = float(model["joints"][0][0] - F.shape(q)["centre"][0]) * (-1.0 if F.u[0] < -0.1 else 1.0)
    return None if abs(off) < 0.15 * F.shape(q)["half"] else "L" if off > 0 else "R"


def choose_under_cursor(F, hits, leg):''',1)
open(p,'w',newline='').write(s)
