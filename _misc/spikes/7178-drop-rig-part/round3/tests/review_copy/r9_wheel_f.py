# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live test R9 (light biped, bare mesh): wheel and F during a live drag, release after F (what does a flipped arm build?),
then Esc. -- <backend> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rlive as L
import bpy
from mathutils import Vector


def test():
    L.boot()
    drop = L.drop_mod()
    wm = bpy.context.window_manager
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]
    L.send('MOUSEMOVE', 'NOTHING', 950, 200); yield L.sleep(0.2)
    L.send('LEFTMOUSE', 'PRESS', 950, 200); yield L.sleep(0.1); L.send('LEFTMOUSE', 'RELEASE', 950, 200); yield L.sleep(0.4)
    wm.bfa_rig_kit = True
    yield L.sleep(1.5)
    Rj = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in Rj["L"].items() if v}
    L.view('FRONT', [body], dist_scale=1.05); yield L.sleep(0.8)
    T = L.to_px(J["shoulder"].lerp(J["elbow"], 0.5)); p0 = L.tile()
    yield from L.press_drag(p0, L.small_then(p0, T, 12))
    s0 = drop._preview["state"]; t0 = s0.get("tube") or {}
    r = dict(started=s0.get("kind"), root0=[round(x, 3) for x in t0["joints"][0][1]] if t0.get("joints") else None, variant0=wm.bfa_rig_variant)
    L.shot("01_arm")
    L.send('WHEELUPMOUSE', 'PRESS', *T); yield L.sleep(0.5)
    s1 = drop._preview["state"]; t1 = s1.get("tube") or {}
    r.update(variant1=wm.bfa_rig_variant, joints1=len(t1.get("joints", [])))
    L.shot("02_wheel")
    L.send('WHEELDOWNMOUSE', 'PRESS', *T); yield L.sleep(0.4)
    L.send('F', 'PRESS', *T); yield L.sleep(0.05); L.send('F', 'RELEASE', *T); yield L.sleep(0.5)
    s2 = drop._preview["state"]; t2 = s2.get("tube") or {}
    r.update(flip=wm.bfa_rig_flip_root, root_end2=t2.get("root_end"), root2=[round(x, 3) for x in t2["joints"][0][1]] if t2.get("joints") else None)
    L.shot("03_flipped")
    L.send('LEFTMOUSE', 'RELEASE', *T); yield L.sleep(1.5)
    rig = bpy.data.objects.get("BIPED Light Rig")
    if rig is not None:
        P = {n: rig.matrix_world @ rig.data.bones[n].head_local for n in rig.data.bones.keys() if n.startswith("DEF-") and "twist" not in n}
        r["built_after_flip"] = {n: [round(x, 3) for x in p] for n, p in P.items()}
        r["flip_root_vs_wrist_ref_mm"] = round((P[[n for n in P if n.startswith("DEF-upper_arm")][0]] - J["wrist"]).length * 1000, 1)
    L.shot("04_built_flipped")
    r["flip_property_after_drop"] = wm.bfa_rig_flip_root
    L.note("wheel_f", r)


L.run(test)
