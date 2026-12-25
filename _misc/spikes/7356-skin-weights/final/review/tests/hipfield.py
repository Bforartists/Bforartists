# What it is: hip ring, drag against full solve inside the body, not only at the skin (#7356 review). Must never: save files.
import os, sys
REV = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FINAL = os.path.dirname(REV)
sys.path.insert(0, os.path.join(FINAL, "methods")); import controls, volume_weights as VW
sys.path.insert(1, os.path.join(FINAL, "..", "bench")); sys.path.insert(2, os.path.join(FINAL, "tests"))
import numpy as np
from benchlib import cases as C
import worker_shim
arm, ms = worker_shim.scene(C.load("biped_light")); s = controls.Session(ms, arm, VW.DEFAULTS)
j = next(x for x in s.joints if x["name"] == "DEF-thigh.L"); J = s.joints.index(j); F0 = s.field.copy(); R0 = list(s.radii); p, c = j["parent"], j["child"]
near = np.linalg.norm(s.centres - j["centre"], axis=1) < 8 * j["body"]; k = s.h**3 / (np.pi * j["body"]**3)
def pair(f): a, b = f[near, p], f[near, c]; return float((4*a*b/np.maximum(a+b, 1e-9)).sum() * k)
print("bones", s.names[p], s.names[c], "natural pair", pair(F0), "start sum range", F0[s.heated].sum(1).min(), F0[s.heated].sum(1).max())
for f in (1.5, 3, .3):
    s.field, s.radii = F0.copy(), list(R0); s.radii[J] = f * j["body"]; s.resolve(warm=False); full = s.field.copy(); wf = s.weights()
    s.field, s.radii = F0.copy(), list(R0); s.resolve(); s.radii[J] = f * j["body"]; s.resolve(warm=True); warm = s.field.copy()
    s.field, s.radii = F0.copy(), list(R0); s.drag("DEF-thigh.L", f * j["body"]); loc = s.field.copy(); wl = s.weights()
    d = np.abs(loc - full).max(1); i = d.argmax()
    print("x%g pair: full %.3f warm %.3f drag %.3f | field differs: warm max %.3f, drag max %.3f, cubes over 0.05: %d of %d, there %.2f body radii from the joint | skin max %.4f" % (f, pair(full), pair(warm), pair(loc), np.abs(warm-full).max(), d.max(), (d > .05).sum(), len(d), np.linalg.norm(s.centres[i]-j["centre"])/j["body"], np.abs(wl-wf).max()))
    print("   full", {s.names[b]: round(float(full[i, b]), 3) for b in np.argsort(-full[i])[:4]}, "drag", {s.names[b]: round(float(loc[i, b]), 3) for b in np.argsort(-loc[i])[:4]})
