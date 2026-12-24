# SPDX-License-Identifier: GPL-2.0-or-later
"""W1..W7 (live, #7382): the wizard on one test rig, by mouse only (the name is typed), then Test Drop on another model. -- <backend> <tag> <rig> [redo]
Every step: the proposal is compared with where the rig's joint belongs; a wrong one is corrected by a click on the right place. `redo` makes a deliberate wrong click on the
second joint first (to prove that a click moves the joint). Counted: every mouse click, proposals right, joints changed."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_e as E
import live_ui as U
import bpy
from mathutils import Vector
from bfa_rigging import wizard as Z, partedit as P, drop, adjust as A, contract as C

NAME = L.ARGS[2]
REDO = "redo" in L.ARGS[3:]
PROPOSE = "propose" in L.ARGS[3:]
INFO = json.load(open(os.path.join(L.W, "blend", "wz_%s.json" % NAME)))
CLICKS = []


def click(p, what, settle=0.8, **kw):
    CLICKS.append(what)
    yield from E.click(p, settle=settle, **kw)
    L.send('MOUSEMOVE', 'NOTHING', 600, 300)          # off the buttons: no hover colour in the next screenshot
    yield L.sleep(0.2)


def button(name, what):
    p = U.find(name)
    L.check("button %r found (%s)" % (name, what), p is not None)
    if p is None:
        raise RuntimeError("no button " + name)
    yield from click(p, what)


def win_of(p):
    """a place in the armature's space -> window coordinates"""
    return L.view_to_window(Z.rig_of().matrix_world @ p)


def test():
    yield L.sleep(3.0)          # the cut Rigify leg loads and draws slowly: the Esc for the splash must come after it
    yield from E.escape_splash()
    rig = bpy.data.objects[INFO["rig"]]
    truth = [Vector(t) for t in INFO["truth"]]
    tpl = INFO["template"]
    card = "propose" if PROPOSE else tpl
    before = {b.name: (tuple(b.head_local), tuple(b.tail_local)) for b in rig.data.bones}
    L.set_selected([rig])
    axis = 'FRONT'
    spread = [max(t[i] for t in truth) - min(t[i] for t in truth) for i in range(3)]
    if spread[1] > spread[0]:
        axis = 'RIGHT'
    if spread[2] < 0.02 * max(spread):
        axis = 'TOP' if spread[1] > 0.02 * max(spread) else 'FRONT'
    yield from L.frame_on([rig], axis, height_px=260, centre_px=(470, 450))
    # --- the wizard is opened from the mode dropdown
    yield from click((63, 733), "mode button")
    L.screenshot("0_mode_list")
    yield from click((100, 660), "Asset Edit Mode", settle=1.2)
    L.check("an armature that is no asset yet: the wizard opens", Z.active() and not P.active())
    if not Z.active():
        L.screenshot("0_not_open")
        return
    L.screenshot("1_what")
    # --- step 1: the picture card
    with L.override():
        cards = Z.cards(bpy.context.area, bpy.context.region)
        ox, oy = bpy.context.region.x, bpy.context.region.y
    x, y, w, h = next((x, y, w, h) for t, x, y, w, h in cards if t == card)
    yield from click((int(ox + x + w / 2), int(oy + y + h / 2)), "picture: " + card)
    L.check("the picture answers What is it", Z.active() and (Z.WZ.get("template") == tpl or card == "propose") and Z.step() == "bend", step=Z.step() if Z.active() else None)
    # --- how many bends
    guard = 0
    while len(Z.WZ["joints"]) != len(truth) and guard < 10:
        guard += 1
        d = 1 if len(truth) > len(Z.WZ["joints"]) else -1
        if d > 0:
            yield from button("plus", "one bend more")
        else:
            break          # fewer bends than the template proposes does not occur on these rigs
        yield L.sleep(0.5)
    L.check("as many joints as the rig has", len(Z.WZ["joints"]) == len(truth), joints=len(Z.WZ["joints"]), want=len(truth))
    tol = Z.WZ["tol"]
    right, changed = 0, 0
    # --- step 2/3: one step per joint
    for i, t in enumerate(truth):
        L.check("step for joint %d (%s)" % (i + 1, Z.WZ["names"][i]), Z.step() == "bend" and Z.bend_index() == i, step=Z.step(), index=Z.bend_index())
        j = Z.WZ["joints"][i]
        ok = j is not None and (Z.place_pos(j) - t).length < tol
        right += int(ok)
        if REDO and i == 1:
            other = win_of(truth[min(i + 1, len(truth) - 1)])
            yield from click((int(other[0]), int(other[1])), "a wrong place on purpose")
            L.check("a click moves the joint", (Z.place_pos(Z.WZ["joints"][i]) - truth[min(i + 1, len(truth) - 1)]).length < tol)
            ok = False
        if not ok:
            q = win_of(t)
            yield from click((int(q[0]), int(q[1])), "click the joint")
            changed += 1
            L.check("joint %d is where it belongs after the click" % (i + 1), (Z.place_pos(Z.WZ["joints"][i]) - t).length < tol)
        if i in (0, 1):
            L.screenshot("2_bend_%d" % (i + 1))
        yield from button("next", "Next")
    # --- step 4: try it
    L.check("after the last joint: Try it", Z.step() == "try", step=Z.step())
    mid = len(truth) // 2
    q = win_of(truth[mid])
    L.send('MOUSEMOVE', 'NOTHING', int(q[0]), int(q[1])); yield L.sleep(0.2)
    L.send('LEFTMOUSE', 'PRESS', int(q[0]), int(q[1])); yield L.sleep(0.2)
    CLICKS.append("drag a joint")
    frames = []
    for k in range(1, 11):
        L.send('MOUSEMOVE', 'NOTHING', int(q[0]) + 4 * k, int(q[1]) + 7 * k)
        yield L.sleep(0.06)
    yield L.sleep(0.4)
    drag = Z.WZ.get("drag")
    moved = 0
    if drag:
        now = Z.preview_bones()
        moved = sum(1 for n, (a, b) in now.items() if (a - Vector(before[n][0])).length > 1e-3 or (b - Vector(before[n][1])).length > 1e-3)
        import time
        t0 = time.perf_counter()
        for _ in range(100):
            Z.preview_bones()
        L.OUT["preview_ms"] = round((time.perf_counter() - t0) * 10, 3)
    L.screenshot("4_dragging")
    L.check("the drag stretches the rig (preview)", drag is not None and moved > 0, moved_bones=moved, preview_ms=L.OUT.get("preview_ms"))
    L.send('LEFTMOUSE', 'RELEASE', int(q[0]) + 40, int(q[1]) + 70); yield L.sleep(0.6)
    rig = bpy.data.objects[INFO["rig"]]
    L.check("release puts it back and the armature was never changed", Z.WZ.get("drag") is None and all(tuple(b.head_local) == before[b.name][0] and tuple(b.tail_local) == before[b.name][1] for b in rig.data.bones))
    yield from button("next", "Next")
    # --- step 5
    L.check("Where does it attach", Z.step() == "attach", step=Z.step())
    L.screenshot("5_attach")
    L.OUT["attach_before"] = dict(plug=Z.WZ["plug"], sockets=dict(Z.WZ["sock"]), accepts=Z.WZ["accepts"])
    yield from button("next", "Next")
    # --- step 6
    L.check("the name step", Z.step() == "name", step=Z.step())
    p = U.find("save")
    L.check("Save button found", p is not None)
    title = "%s test" % NAME.capitalize()
    yield from click((p[0] - 160, p[1]), "name field", settle=0.6)
    for ch in title:
        key = 'SPACE' if ch == ' ' else ch.upper()
        L.send(key, 'PRESS', p[0] - 160, p[1], unicode=ch)
        L.send(key, 'RELEASE', p[0] - 160, p[1])
        yield L.sleep(0.04)
    yield L.sleep(0.3)
    yield from E.key('RET', p[0] - 160, p[1])
    L.check("the name is typed", Z.active() and Z.WZ.get("name") == title, typed=Z.WZ.get("name") if Z.active() else None, step=Z.step() if Z.active() else None)
    L.screenshot("6_name")
    yield from button("save", "Save Armature Asset")
    yield L.sleep(1.0)
    rig = next((o for o in bpy.data.objects if o.type == 'ARMATURE' and o.asset_data is not None), None)
    L.check("saved: an armature asset with the answers, Asset Edit Mode on", rig is not None and P.active() and C.read(rig) is not None and rig.name == title,
            saved_name=rig.name if rig else None, pe=P.active())
    if rig is None:
        return
    c = C.read(rig)
    v = c["variants"][0]
    got = [(Vector(rig.data.bones[j["bone"]].head_local if j["end"] == "head" else rig.data.bones[j["bone"]].tail_local), t) for j, t in zip(v["joints"], truth)]
    L.check("the saved joints are the rig's joints", len(v["joints"]) == len(truth) and all((a - b).length < tol for a, b in got), joints=[(j["id"], j["bone"], j["end"]) for j in v["joints"]])
    L.OUT["contract"] = dict(kind=c["kind"], plug=c["plug"], sockets=[(s["kind"], s["joint"]) for s in v["sockets"]])
    L.screenshot("7_saved")
    wizard_clicks = len(CLICKS)
    # --- Test Drop on another model
    with bpy.data.libraries.load(os.path.join(L.W, "blend", "mesh__biped_light.blend"), link=False) as (src, dst):
        dst.objects = ["BIPED Light"]
    body = dst.objects[0]
    bpy.context.scene.collection.objects.link(body)
    body.location = (3.0, 0.0, 0.0)
    ref = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    yield L.sleep(0.5)
    yield from L.frame_on([body], 'FRONT', height_px=360, centre_px=(470, 430))
    yield from button("test", "Test")
    yield L.sleep(0.6)
    aim_key = dict(leg=("hip", "knee"), spine=("hip", "shoulder")).get(tpl, ("elbow", "wrist"))
    aim = L.view_to_window(body.matrix_world @ ((Vector(ref["L"][aim_key[0]]) + Vector(ref["L"][aim_key[1]])) / 2))
    L.send('MOUSEMOVE', 'NOTHING', int(aim[0]) - 20, int(aim[1])); yield L.sleep(0.3)
    L.send('MOUSEMOVE', 'NOTHING', int(aim[0]), int(aim[1])); yield L.sleep(1.2)
    st = L.state()
    L.screenshot("8_test_drop_hover")
    n_arm = len([o for o in bpy.data.objects if o.type == 'ARMATURE'])
    yield from click((int(aim[0]), int(aim[1])), "drop on the other model", settle=2.0)
    CLICKS.pop()
    L.OUT["drop_state"] = dict(kind=st.get("kind"), guess=(st.get("guess") or {}).get("kind"), needs_adjust=st.get("needs_adjust"), reason=st.get("reason"))
    if A.active():
        L.screenshot("9_adjust")
        L.OUT["drop_opened_adjust"] = True
        yield from E.key('RET', int(aim[0]), int(aim[1]))
        yield L.sleep(2.0)
    built = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.data.get("bfa_rigging_kit")]
    L.check("Test Drop builds the asset on another model", bool(built), armatures=[(o.name, len(o.data.bones)) for o in built], drop=L.OUT["drop_state"], adjust=L.OUT.get("drop_opened_adjust", False))
    L.screenshot("10_test_built")
    L.OUT["counts"] = dict(rig=NAME, clicks=wizard_clicks, proposals_right=right, joints=len(truth), changed=changed, click_list=CLICKS[:wizard_clicks])
    L.log("COUNTS", L.OUT["counts"])

L.run(test, limit=170.0)
