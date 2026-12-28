# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405, polish, headless: numbered names for the same limb twice and the names of what is built from them; the mirror on a model 5 and 30 cm beside the armature, also
away from the world origin, and where no limb is read; the guide's words in a narrow and a wide view; the four tones of the bend arrow face on."""
import sys, os
HERE_ = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE_, "t_tool.py")).read().split("@section")[0])
import numpy as np
from bfa_rigging import overlay


def scene(dx=0.0, origin=(0, 0, 0), cut=False):
    open_blend(os.path.join(W, "blend", "body3d.blend"))
    body = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
    body.location = Vector(origin) + Vector((dx, 0, 0))
    bpy.context.view_layer.update()
    V = np.array([tuple(body.matrix_world @ v.co) for v in body.data.vertices])
    lo, hi = V.min(0), V.max(0)
    if cut:          # no right leg: nothing to read on the other side
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(body.data)
        cx, H = (lo[0] + hi[0]) / 2, hi[2] - lo[2]
        gone = [v for v in bm.verts if (body.matrix_world @ v.co).x < cx - 0.005 and (body.matrix_world @ v.co).z < lo[2] + 0.42 * H]
        bmesh.ops.delete(bm, geom=gone, context='VERTS')
        bm.to_mesh(body.data)
        bm.free()
        body.data.update()
    bpy.context.scene.cursor.location = origin
    A.end_session(quiet=True)
    rig = new_armature()
    tool.activate(bpy.context)
    tool.sync(force=True)
    return body, rig, lo, hi


def leg(rig, lo, hi, sgn=1):
    H = hi[2] - lo[2]
    d = defn("Part Leg")
    o = Vector(((lo[0] + hi[0]) / 2 + sgn * 0.06 * H, lo[1] - 20, lo[2] + 0.30 * H))
    st = state(d, "leg", o, Vector((0, 1, 0)), sockets=[])
    st["attach"] = None
    drop.prepare_build(bpy.context, st)
    return A.add_new(bpy.context, st, d)


@section
def names():
    body, rig, lo, hi = scene()
    rig.data.use_mirror_x = False
    a, _ = leg(rig, lo, hi)
    b, _ = leg(rig, lo, hi)
    c, _ = leg(rig, lo, hi)
    want = ["Leg.L", "Leg.L.001", "Leg.L.002"]
    check("the same limb three times: numbered as the program numbers data", [p["label"] for p in A.pending_new()] == want, labels=[p["label"] for p in A.pending_new()])
    A.ADJ["replace_parents"] = True
    A.apply(bpy.context)
    rig = bpy.context.edit_object
    colls = sorted(c.name for c in A.asset_colls(rig))
    check("what is built carries the same names", colls == want, colls=colls)


@section
def flips_without_tool_settings():
    body, rig, lo, hi = scene()
    leg(rig, lo, hi)
    seen = []

    class Layout:
        def operator(self, idname, **kw):
            seen.append(idname)
            return type("P", (), {})()

        def separator(self):
            pass
    from bfa_rigging import adjust_ui
    adjust_ui.draw_menu(Layout(), bpy.context)
    check("Flip Root and Flip Bend are in the Armature menu (the tool settings can be hidden)", {"bfa_rig.adjust_flip", "bfa_rig.adjust_flip_bend"} <= set(seen), entries=seen)


@section
def mirror_beside():
    for label, kw in (("5 cm beside", dict(dx=0.05)), ("30 cm beside", dict(dx=0.3)), ("30 cm beside, all away from the origin", dict(dx=0.3, origin=(4, 2, 1))),
                      ("centred, away from the origin", dict(origin=(4, 2, 1)))):
        for sgn in (1, -1):
            body, rig, lo, hi = scene(**kw)
            rig.data.use_mirror_x = True
            p, note = leg(rig, lo, hi, sgn)
            q = mirror.twin_of(p)
            mid = (rig.matrix_world.inverted() @ Vector(((lo[0] + hi[0]) / 2, 0, 0))).x
            off = max((mirror.reflect(rig, p["pos"][n], mid) - q["pos"][n]).length for n in p["joint_names"]) * 1000 if q else -1
            beside = "dx" in kw
            check("%s, drop on %sX: the other leg sits in the model's other leg" % (label, "+" if sgn > 0 else "-"),
                  q is not None and 0 <= off < 20 and (("fitted to its own limb" in note) == beside), off_mm=round(off, 1), note=note)


@section
def mirror_nothing_there():
    body, rig, lo, hi = scene(dx=0.05, cut=True)
    rig.data.use_mirror_x = True
    p, note = leg(rig, lo, hi)
    q = mirror.twin_of(p)
    off = max((mirror.reflect(rig, p["pos"][n]) - q["pos"][n]).length for n in p["joint_names"]) * 1000 if q else -1
    check("no limb to read on the other side: the plain mirror, and said", q is not None and off < 0.01 and "mirrored as it is" in note, off_mm=off, note=note)


@section
def words():
    c = dict(name="Rig 'Armature'", state="2 assets waiting", attach="Leg.L attached to Spine: hip L", next="Drag another asset, adjust handles, or Build",
             short="Drag more, adjust, or Build", alert="")
    buttons = [dict(text=t) for t in ("Build 2", "Cancel All", "Remove")]
    overlay.ui = lambda: 1.0
    wide = overlay.compose(c, buttons, 1000, 1980)
    check("wide view: one row with name, state, attachment and what comes next", wide[1] == "" and all(x in wide[0] for x in ("Armature", "waiting", "attached to", "adjust")), row=wide[0], width=wide[4])
    last = None
    seen = []
    for most in (1400, 800, 700, 620, 520, 420, 300, 240, 180, 120, 60):
        made = overlay.compose(c, buttons, most / 2, most)
        if made is None:
            seen.append((most, None))
            continue
        row, second, labelled, widths, w, _placed = made          # compose also says the width the guide is placed by
        ok = w <= most and (row.endswith("…") or all(x in [c[k] for k in ("name", "state", "attach", "next", "short")] for x in row.split("  ·  ")))
        if row.endswith(" …"):
            whole = (c["state"] + "  ·  " + c["attach"]).split(" ")
            ok = ok and row[:-2].split(" ") == whole[:len(row[:-2].split(" "))]          # cut between words only
        seen.append((most, row, second, labelled, w, ok))
    check("narrowing: never over the room, cut only between words", all(s[1] is None or s[-1] for s in seen), seen=seen)
    order = []
    for s in seen:
        if s[1] is None:
            continue
        order.append((bool(s[2]) or "Drag" in s[1], "Armature" in s[1], s[3]))
    check("narrowing gives up what comes next, then the rig's name, then the captions", order == sorted(order, reverse=True), order=order)


@section
def arrow():
    faces = overlay.arrow_faces(Vector((0, 0, 0)), Vector((0, 0, 1)), 0.004, Vector((1, 0, 0)))
    head = [f for f in faces if len(f) == 3]
    check("the head is a four-sided pyramid on a square shaft", len(head) == 4 and len(faces) == 13, head=len(head), faces=len(faces))
    tones = []
    for f in head:          # seen face on: the view's axes are the world's here
        n = (f[1] - f[0]).cross(f[2] - f[0]).normalized()
        tones.append(overlay.arrow_tone(n, Vector((0, 0, 1)))[0])
    apart = min(abs(a - b) for i, a in enumerate(tones) for b in tones[i + 1:])
    check("face on, the four faces have four tones", apart > 0.08, tones=[round(t, 3) for t in tones], closest=round(apart, 3))


dump("t_polish.json", CHECKS)
print("RES TOTAL", sum(c["ok"] for c in CHECKS), "of", len(CHECKS))
