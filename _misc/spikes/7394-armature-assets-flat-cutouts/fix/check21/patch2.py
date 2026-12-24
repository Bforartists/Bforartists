import sys
p=sys.argv[1]+"/flat_chain.py"
s=open(p,newline='').read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a)
    s=s.replace(a,b)
r('''    short, long_ = (B, A) if B["length"] < A["length"] else (A, B)
    tip = n and short["length"] < 0.75 * long_["length"] and short["half"] > long_["half"]          # BFA #7394 - a hand or a foot, wider than its limb
''','''    (s_len, s_r), (l_len, l_r) = sorted(((A["length"], E["r"]), (B["length"], r2)))
    tip = n and s_len < 0.75 * l_len and s_r > l_r          # BFA #7394 - a hand or a foot, wider than its limb
''')
r('''    """the torso (or a head as wide): much wider than the middle-sized piece"""
    return len(F.pieces) >= 4 and F.shape(p)["half"] > BODY_WIDTH * median_half(F)
''','''    """the torso (or a head as wide): much wider than the middle-sized piece, and one of the large pieces (BFA #7394 - a big glove on a thin arm is wide too)"""
    if len(F.pieces) < 4 or F.shape(p)["half"] <= BODY_WIDTH * median_half(F):
        return False
    return F.shape(p)["area"] >= BODY_AREA * max(F.shape(q)["area"] for q in F.pieces)
''')
r('''SMALL = 0.015 ''','''BODY_AREA = 0.15           # ... and at least this share of the largest piece's area
SMALL = 0.015 ''')
open(p,'w',newline='').write(s)
