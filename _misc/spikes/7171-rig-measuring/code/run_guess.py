"""Run guess.py (earlier spike, name based, NO overrides) on a rig and save its skeleton + controls: results/guess_<key>.json"""
import bpy, sys, os, json, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.path.insert(0, "C:/3D_Stuff/bfa_spikes/7175-full-body-solver/p2")     # read only: guess.py is imported, nothing is written there
sys.dont_write_bytecode = True
import rigload, guess as G
key = rigload.args()[0]
rigload.open_rig(key); rig = rigload.find_armature(rigload.RIGS[key].get("arm"))
t = time.perf_counter(); gu, info = G.guess(rig); dt = time.perf_counter() - t
out = dict(key=key, seconds=dt, skeleton=gu["skeleton"], controls={j: dict(control=c["control"], path=c["path"], kind=c["kind"]) for j, c in gu["controls"].items()},
           height=None, heads={b.name: [float(x) for x in (rig.matrix_world @ b.head_local)] for b in rig.data.bones}, deform={b.name: bool(b.use_deform) for b in rig.data.bones}, switches=gu["switches"], root=gu["root"], notes=gu["notes"])
json.dump(out, open("D:/bfa_spikes_work/7171-measure/results/guess_%s.json" % key, "w"), indent=1, default=str)
print("guess", key, len(gu["skeleton"]), "of 22")
