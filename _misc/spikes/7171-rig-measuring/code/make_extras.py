"""Bones the EVALUATION needs tracked even if they are not weighted deform bones: truth bones (score A) and guess.py bones (score B). The measurer never reads this list for any decision."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truth as TR
W = "D:/bfa_spikes_work/7171-measure/"
for key in sys.argv[1:]:
    t, _ = TR.load(key); s = {v["bone"] for v in t.values() if v["bone"]}
    g = json.load(open(W + "results/guess_%s.json" % key)); s |= {v["bone"] for v in g["skeleton"].values()}
    json.dump(sorted(s), open(W + "tmp/extra_%s.json" % key, "w"))
    print(key, len(s))
