import sys
p=sys.argv[1]+"/flat_chain.py"
s=open(p,newline='').read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a)
    s=s.replace(a,b)
r('''BODY_WIDTH = 1.7           # a piece this many times wider than the middle-sized piece is the body
''','''BODY_WIDTH = 1.7           # a piece this many times wider than the middle-sized piece is the body
SMALL = 0.015              # pieces under this share of the largest one's area (eyes, fingers, buttons) do not count for the middle size
''')
r('''        F.cache["med"] = float(np.median([F.shape(p)["half"] for p in F.pieces]))
''','''        # BFA #7394 - without the small details: a face with eyes and brows made the middle-sized piece so small that a thigh was taken for the body
        least = SMALL * max(F.shape(p)["area"] for p in F.pieces)
        F.cache["med"] = float(np.median([F.shape(p)["half"] for p in F.pieces if F.shape(p)["area"] >= least]))
''')
r('''END_RATIO = 2.0            # the two ends of a joint have about the same radius (a glove is wider than the wrist)
''','''END_RATIO = 2.0            # the two ends of a joint have about the same radius (a glove is wider than the wrist)
END_RATIO_TIP = 3.5        # ... a short piece drawn over the end of a longer, thinner one may be wider still (a big shoe on a thin leg)
''')
r('''    if max(r2, E["r"]) > END_RATIO * min(r2, E["r"]):
        return None
''','''    short, long_ = (B, A) if B["length"] < A["length"] else (A, B)
    tip = n and short["length"] < 0.75 * long_["length"] and short["half"] > long_["half"]          # BFA #7394 - a hand or a foot, wider than its limb
    if max(r2, E["r"]) > (END_RATIO_TIP if tip else END_RATIO) * min(r2, E["r"]):
        return None
''')
r('''    if len(chain) <= n_seg:
        return chain
    i = chain.index(start)
''','''    # BFA #7394 - a round plate over an elbow or a knee is no segment: it does not count for the length of the row (merge_to puts it with a neighbour)
    plates = [nd for k, nd in enumerate(chain) if 0 < k < len(chain) - 1 and is_plate(F, chain[k - 1], nd, chain[k + 1])]
    bare = [nd for nd in chain if nd not in plates]
    if plates and start not in plates:
        run = window(F, bare, start, n_seg, leg)
        lo, hi = chain.index(run[0]), chain.index(run[-1])
        return chain[lo:hi + 1]
    if len(chain) <= n_seg:
        return chain
    i = chain.index(start)
''')
r('''def window(F, chain, start, n_seg, leg):''','''def is_plate(F, a, b, c):
    """BFA #7394 - b is a round piece, much shorter than both its neighbours, that lies on the end of each of them (they nearly meet under it)"""
    S = F.shape(b.main)
    if S["length"] > 1.4 * 2 * S["half"] or S["length"] > 0.6 * min(F.shape(a.main)["length"], F.shape(c.main)["length"]):
        return False
    ends = [min(F.shape(x.main)["ends"], key=lambda e: _d(e["tip"], S["centre"])) for x in (a, c)]
    return all(_d(e["tip"], S["centre"]) <= S["length"] / 2 for e in ends)


def window(F, chain, start, n_seg, leg):''')
r('''    return 2.0 * (body_at(F, node, end) - body_at(F, other_node, other_end)) + (1.0''','''    at, other = body_at(F, node, end), body_at(F, other_node, other_end)
    near = 0.0
    if not at and not other and bodies(F):          # BFA #7394 - an arm that hangs beside the body without touching it: the root is the end nearer the body, whatever the radii say
        d = [min(_d(e["c"], F.shape(q)["centre"]) for q in bodies(F)) for e in (a, b)]
        near = 2.0 if d[0] < d[1] else -2.0
    return near + 2.0 * (at - other) + (1.0''')
open(p,'w',newline='').write(s)
