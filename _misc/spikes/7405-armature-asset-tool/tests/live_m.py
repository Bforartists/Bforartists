# SPDX-License-Identifier: GPL-2.0-or-later
"""By mouse on one character of local/subjects: Add > Armature Assets, drag Arm then Leg onto it, Build, what is bound and how long it took.
run_t.ps1 -Script live_m.py -Tag m_<id> -Blend local\\subjects\\<id>.blend"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "live_t.py")).read().split("def test():")[0])
import time

SID = os.path.splitext(os.path.basename(bpy.data.filepath))[0] if bpy.data.filepath else ""


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    S = next(s for s in json.load(open(os.path.join(L.W, "local", "subjects", "subjects.json"))) if s["id"] == SID)
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.visible_get()]
    names = [o.name for o in meshes]
    yield from L.frame_on(meshes, height_px=500, centre_px=(470, 420))
    bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)
    yield from E.add_armature_assets()
    yield L.sleep(1.5)
    meshes = [bpy.data.objects[n] for n in names]
    yield from L.frame_on(meshes, height_px=500, centre_px=(470, 420))
    L.screenshot("00_start")
    for part in ("arm", "leg"):
        t = S["truth"].get(part + ".L")
        if not t:
            continue
        at = rpos(Vector(t["root"]).lerp(Vector(t["mid"]), 0.6))
        t0 = time.perf_counter()
        yield from drop_tile(part, at)
        L.log("drop", part, "seconds with gestures", round(time.perf_counter() - t0, 1), "release op", drop.INVOKES[-1:])
        L.screenshot("01_%s" % part)
    for p in A.pending_new():
        pts = [p["pos"][n] for n in p["joint_names"]]
        ok = pts[0].z > pts[-1].z if p["variant"] == "leg" else abs(pts[-1].x) > abs(pts[0].x) - 1e-4
        L.check("%s the right way up" % p["label"], ok, root=[round(v, 2) for v in pts[0]], tip=[round(v, 2) for v in pts[-1]], guess=p.get("guess_kind"), skin=p.get("skin"),
                title=hint_now() and hint_now()["title"])
    L.screenshot("02_waiting")
    if not A.pending_new():
        L.check("something waits", False)
        return
    t0 = time.perf_counter()
    with L.override():
        bpy.ops.bfa_rig.adjust_apply('INVOKE_DEFAULT', parents='ASK')
    L.log("Build took", round(time.perf_counter() - t0, 2), "s")
    yield L.sleep(2.0)
    rig = bpy.context.edit_object
    bound = [o.name for o in bpy.context.scene.objects if o.type == 'MESH' and (any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers) or o.parent == rig)]
    L.check("built", rig is not None and len(A.asset_colls(rig)) > 0, colls=[c.name for c in A.asset_colls(rig)], bound=len(bound), of=len(names), build_s=round(time.perf_counter() - t0 - 2.0, 2))
    L.screenshot("03_built")
    from bfa_rigging import overlay, editor
    with L.override():
        for k, h in overlay.HINT.items():
            L.log("STRIP", h.get("spot"), [round(v) for v in h["rect"]], h.get("expanded"), h.get("lit"), h.get("region"), h.get("free"), editor.STATE.get("hover"), editor.busy())


L.run(test, limit=170.0)
