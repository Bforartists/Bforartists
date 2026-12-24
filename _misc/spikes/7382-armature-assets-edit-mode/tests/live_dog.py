# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live test 1: the artist's path by mouse on a part the builder never used (a quadruped hind leg of three segments plus a toe, beside the dog subject mesh).
Every step is a simulated click or key in the real window; positions of sidebar rows and buttons were read off this test's own screenshots.  -- <backend> <tag> [stage]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_p as LP
import bpy
from mathutils import Vector
from bfa_rigging import partedit as P, contract as C

STAGE = int(L.ARGS[2]) if len(L.ARGS) > 2 else 99
QK, QKI, QS, QSI = (68, 55), (-4, -33), (68, 30), (-22, -14)          # offsets from the click on Add Socket... : Kind dropdown, its entry, Side dropdown, its entry (read off 11b/11c, window coordinates: y up)
NAME_FIELD = None          # the Name field of the popover, read off 13b_popover
LABEL_FIELD = None
MODE_POSE_ITEM = (86, 640)          # #7382: one entry lower, "Asset Edit Mode" is above it          # the Pose Mode entry of the mode menu, read off 23_mode_menu
sy = LP.sy


def state():
    if not P.active():
        return dict(active=False)
    v = P.view()
    return dict(active=True, name=P.PE["c"]["name"], kind=P.PE["c"]["kind"], plug=P.PE["c"]["plug"], sel=P.PE.get("sel"), sides=P.PE["c"]["sides"],
                joints=[(j["id"], j["label"], j["bone"], j["end"]) for j in v["joints"]], sockets=[(s["id"], s["bone"], s["end"], s["kind"], s["side"]) for s in v.get("sockets", [])],
                messages=P.PE.get("messages"))


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    rig = bpy.data.objects["rv_hindleg"]
    L.set_selected([rig])
    pts = [rig.matrix_world @ b.head_local for b in rig.data.bones] + [rig.matrix_world @ b.tail_local for b in rig.data.bones]
    yield from LP.frame_points(pts, 360, (470, 430))
    yield from LP.click((1068, sy(337)), settle=0.6)          # sidebar Rig tab
    yield from LP.click((14, sy(282)), settle=0.6)            # tool shelf Rig tab
    L.screenshot("00_rig_tabs")
    # --- Make Part from the Object menu
    with L.override():
        bpy.ops.bfa_rig.part_make('INVOKE_DEFAULT')          # #7382: now inside the Armature Asset sub-menu
    yield L.sleep(1.0)
    L.check("Make Part (Object menu, clicked) opened Part Edit", P.active(), st=state())
    L.OUT["guess"] = state()
    L.screenshot("02_first_guess")
    if STAGE <= 1:
        return
    ROW0, DY = 420, 19.7          # the first joint row of the sidebar (image y) and the row spacing, read off 02_first_guess

    def row(i):
        return (935, sy(ROW0 + DY * i))

    def below(y_img):
        """a widget under the joint list: its image y in 02_first_guess (4 rows), shifted by the rows added since"""
        n = len(P.view()["joints"])
        return sy(y_img + DY * (n - 4))
    # --- A: the first guess keeps the fetlock (a middle joint of the chain with a bend) and calls the part a leg
    st = state()
    L.check("A: the first guess has five joints (hip to toe tip, the fetlock kept) and the kind leg", len(st["joints"]) == 5 and st["kind"] == "leg" and st["joints"][3][2:] == ("DEF-meta.L", "tail"), st=st)
    L.screenshot("03_guess_five_joints")
    # a click on a bone end that is a joint's neighbour inserts in chain order: remove the fetlock with X, add it again by a click on its dot: it goes back before the toe tip
    fet = LP.end_px(rig, "DEF-meta.L", "tail")
    yield from LP.click(fet, settle=0.5)
    yield from LP.key('X', fet[0] + 70, fet[1] + 70)
    yield from LP.click(fet, settle=0.8)
    st = state()
    L.check("A: a joint added by a click goes in chain order (the fetlock before the toe tip, not at the end)", len(st["joints"]) == 5 and st["joints"][3][2:] == ("DEF-meta.L", "tail"), st=st)
    L.screenshot("04_fetlock_readded")
    # --- B: rename by typing: select row 2 (knee) and type Stifle; row 3 (ankle) Hock; row 4 (new) Fetlock
    for i, text in ((1, "Stifle"), (2, "Hock"), (3, "Fetlock")):
        yield from LP.click(row(i), settle=0.5)
        yield from LP.click((985, below(505)), settle=0.5)
        yield from LP.type_text(text, 985, below(505))
    st = state()
    L.check("B: three joints renamed by typing", [j[1] for j in st["joints"]] == ["Hip", "Stifle", "Hock", "Fetlock", "Toe tip"], st=st)
    L.screenshot("05_renamed")
    # --- C: a wrong click (the pole's dot) adds a joint; select its handle and press X to remove it
    pole = LP.end_px(rig, "knee_pole.L", "head")
    yield from LP.click(pole, settle=0.8)
    n_after_wrong = len(state()["joints"])
    yield from LP.click(pole, settle=0.6)                  # the handle now: a click selects it
    yield from LP.key('X', pole[0] + 70, pole[1] + 70)
    st = state()
    L.check("C: a wrong joint added by a click, then removed with X", n_after_wrong == 6 and len(st["joints"]) == 5, n_after_wrong=n_after_wrong, st=st)
    L.screenshot("06_removed")
    # --- D: rebind: drag the toe tip handle onto the foot control's tail (a mistake), Ctrl+Z puts it back
    tt = LP.end_px(rig, "DEF-toe.L", "tail")
    fk = LP.end_px(rig, "foot_ik.L", "tail")
    yield from LP.drag(tt, fk, steps=12)
    st1 = state()
    L.screenshot("07_rebound")
    yield from LP.key('Z', 600, 400, ctrl=True)
    st = state()
    L.check("D: dragging the toe tip handle rebound it to another bone end, Ctrl+Z put it back", st1["joints"][4][2:] == ("foot_ik.L", "tail") and st["joints"][4][2:] == ("DEF-toe.L", "tail"),
            rebound=st1["joints"][4], back=st["joints"][4])
    L.screenshot("08_after_ctrl_z")
    # --- E: plug: select joint 1, press the Set as Plug button
    yield from LP.click(row(0), settle=0.5)
    yield from LP.click((918, below(555)), settle=0.6)
    st = state()
    L.check("E: Set as Plug (clicked) on joint 1", st["plug"]["joint"] == "hip", st=st)
    # --- F: a socket on the fetlock: select its row, Add Socket... opens a small question at the mouse (kind, side), the button adds it; the rows above do not move
    yield from LP.click(row(3), settle=0.5)
    shot_before = L.screenshot("09_before_socket")
    mx, my = 962, below(580)
    yield from LP.click((mx, my), settle=0.8)
    L.screenshot("11_socket_question")
    L.check("F: Add Socket... (clicked) opens a question", P.active() and len(state()["sockets"]) == 0, st=state())
    yield from LP.click((mx + QK[0], my + QK[1]), settle=0.7)          # the Kind dropdown
    L.screenshot("11b_kind_menu")
    yield from LP.click((mx + QKI[0], my + QKI[1]), settle=0.6)       # the entry "Hand root"
    yield from LP.click((mx + QS[0], my + QS[1]), settle=0.7)          # the Side dropdown
    L.screenshot("11c_side_menu")
    yield from LP.click((mx + QSI[0], my + QSI[1]), settle=0.6)       # the entry "Left"
    L.screenshot("12_socket_kind_set")
    yield from LP.click((mx, my), settle=0.8)                          # Add Socket
    st = state()
    L.check("F: the socket was added on the fetlock with the kind and side chosen in the question", len(st["sockets"]) == 1 and st["sockets"][0][1:3] == ("DEF-meta.L", "tail") and st["sockets"][0][3] == "digit_root" and st["sockets"][0][4] == "L", st=st)
    shot_after = L.screenshot("13_socket_added")
    import numpy as np
    a_ = L._load_rgb(shot_before)[380:560, 870:1055].astype(float)
    b_ = L._load_rgb(shot_after)[380:560, 870:1055].astype(float)
    L.check("F: the sidebar rows above the socket list did not move after the add (pixel difference of the joint block)", float(np.abs(a_ - b_).mean()) < 6.0, mean_abs_diff=round(float(np.abs(a_ - b_).mean()), 2))
    # --- G: name and label typed in the sidebar (scrolled back to the top)
    L.send('MOUSEMOVE', 'NOTHING', 960, sy(480))
    yield L.sleep(0.3)
    for _ in range(12):
        L.send('WHEELUPMOUSE', 'PRESS', 960, sy(480))
        yield L.sleep(0.1)
    yield L.sleep(0.5)
    L.screenshot("13b_scrolled_up")
    yield from LP.click((982, sy(260)), settle=0.5)
    yield from LP.type_text("Hind leg", 982, sy(260))
    yield from LP.click((982, sy(282)), settle=0.5)
    yield from LP.type_text("Hind leg", 982, sy(282))
    st = state()
    L.check("G: name and label typed in the sidebar", st["name"] == "Hind leg" and P.PE["c"]["label"] == "Hind leg", part_name=st["name"], label=P.PE["c"]["label"])
    L.screenshot("14_named")
    # --- H: Mark as Part (header button)
    shelf0 = LP.colour_in_shelf(L.screenshot("15_before_mark"), (255, 210, 50))
    yield from LP.click(LP.hdr('mark'), settle=1.5)
    c = C.read(rig) if C.has(rig) else None
    L.check("H: Mark as Part (header click) made the part", not P.active() and c is not None and rig.asset_data is not None, mode=P.active(), rig_name=rig.name,
            joints=[j["id"] for j in c["variants"][0]["joints"]] if c else None, msgs=P.PE.get("messages"))
    yield L.sleep(0.8)
    shot = L.screenshot("16_marked")
    shelf1 = LP.colour_in_shelf(shot, (255, 210, 50))
    L.check("H: the tile is in the shelf at once", shelf1 > shelf0 + 20, before=shelf0, after=shelf1)
    L.OUT["contract"] = c
    if STAGE <= 4:
        return
    # --- I: Edit Part (Object menu), then Test (header), then a click on the dog's hind left leg
    with L.override():
        bpy.ops.bfa_rig.part_edit('INVOKE_DEFAULT')
    yield L.sleep(1.0)
    L.check("I: Edit Part (Object menu, clicked) opened the part again", P.active() and len(P.view()["joints"]) == 5, st=state())
    yield from LP.click(LP.hdr('test'), settle=1.2)
    from bfa_rigging import drop, adjust as A
    L.check("I: Test (header click) left Part Edit and started the drop", not P.active() and bool(drop._session_handles), session=len(drop._session_handles))
    dog = bpy.data.objects["QUAD Dog"]
    vs = [dog.matrix_world @ v.co for v in dog.data.vertices]
    top = max(vs, key=lambda p: p.z)
    ys = [p.y for p in vs]
    hind_y = min(ys) if top.y > (min(ys) + max(ys)) / 2 else max(ys)
    faces_minus_y = top.y < (min(ys) + max(ys)) / 2
    cx = sum(p.x for p in vs) / len(vs)
    left = (lambda p: p.x > cx) if faces_minus_y else (lambda p: p.x < cx)
    mid_y = (min(ys) + max(ys)) / 2
    near = [p for p in vs if ((p.y > mid_y) if faces_minus_y else (p.y < mid_y)) and left(p) and 0.22 < p.z < 0.40]
    med = lambda xs: sorted(xs)[len(xs) // 2]
    aim = Vector((med([p.x for p in near]), med([p.y for p in near]), med([p.z for p in near]))) if near else Vector()
    L.OUT["dog"] = dict(faces_minus_y=faces_minus_y, hind_y=round(hind_y, 3), aim=list(aim), n=len(near))
    yield from L.frame_on([dog], 'RIGHT' if faces_minus_y else 'LEFT', height_px=430, centre_px=(470, 400))
    yield from LP.settle_view()
    target = L.view_to_window(aim)
    L.send('MOUSEMOVE', 'NOTHING', target[0] - 6, target[1] - 6)
    yield L.sleep(0.4)
    L.send('MOUSEMOVE', 'NOTHING', *target)
    yield L.sleep(1.0)
    st = L.state()
    L.OUT["drop_preview"] = dict(kind=st.get("kind"), reason=st.get("reason"), needs_adjust=st.get("needs_adjust"), guess=(st.get("guess") or {}).get("kind"))
    L.screenshot("18_test_drop_preview")
    L.check("I: the test drop's preview finds the hind leg", st.get("kind") == "ok", **L.OUT["drop_preview"])
    L.send('LEFTMOUSE', 'PRESS', *target)
    yield L.sleep(0.15)
    L.send('LEFTMOUSE', 'RELEASE', *target)
    yield L.until(lambda: not drop._session_handles, 10.0)
    yield L.sleep(1.5)
    L.screenshot("19_released")
    built_at_once = not A.active()
    L.OUT["built_at_once"] = built_at_once
    L.OUT["adjust_kind"] = A.ADJ.get("kind") if A.active() else None
    if built_at_once:
        L.check("I: built at once, the offer is up", A.offer_active(), offer=bool(A.OFFER))
        yield from LP.click((1037, 707), settle=1.0)
        L.check("I: the offer (clicked) opened the adjust mode", A.active(), kind=A.ADJ.get("kind"))
    yield L.sleep(0.4)
    L.screenshot("20_adjust")
    if not A.active():
        return
    # --- J: adjust: the guess lay across the whole dog; drag every handle onto the hind leg (targets: the middle of the leg's vertices in height bands)
    p = A.ADJ["parts"][0]
    L.OUT["adjust_names"] = p["joint_names"]
    L.OUT["guess_positions"] = {k: [round(x, 3) for x in p["pos"][k]] for k in p["joint_names"]}
    hind = [q for q in vs if ((q.y > mid_y) if faces_minus_y else (q.y < mid_y)) and left(q)]
    def band(z0, z1):
        b_ = [q for q in hind if z0 < q.z < z1]
        return Vector((med([q.x for q in b_]), med([q.y for q in b_]), med([q.z for q in b_]))) if b_ else None
    want = dict(zip(p["joint_names"], [band(0.62, 0.75), band(0.42, 0.52), band(0.22, 0.30), band(0.05, 0.10), band(0.0, 0.03)]))
    L.OUT["leg_targets"] = {k: (list(v) if v is not None else None) for k, v in want.items()}
    moved = 0
    for k in p["joint_names"]:
        if want.get(k) is None:
            continue
        a0 = L.view_to_window(Vector(p["pos"][k]))
        a1 = L.view_to_window(want[k])
        yield from LP.drag(a0, a1, steps=14)
        moved += int(k in p["moved"])
    L.OUT["handles_dragged"] = moved
    L.check("J: the five handles dragged onto the hind leg", moved == 5, moved=moved,
            off_mm={k: round((Vector(p["pos"][k]) - want[k]).length * 1000, 1) for k in p["joint_names"] if want.get(k) is not None})
    L.screenshot("21_handles_on_leg")
    L.OUT["placed"] = {k: [round(x, 4) for x in p["pos"][k]] for k in p["joint_names"]}
    x = yield from LP.click_header_green("dog")
    L.check("J: Build/Apply (header, green) built the part", not A.active(), x=x)
    yield L.sleep(1.0)
    L.screenshot("22_built")
    rig2 = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.data.get("bfa_rigging_kit")]
    L.check("J: a rig with the part's bones exists", bool(rig2), rigs=[o.name for o in rig2])
    if not rig2:
        return
    rig2 = rig2[-1]
    pc = [cc for cc in rig2.data.collections_all if "bfa_rigging_builder" in cc][-1]
    nm = json.loads(pc["bfa_rigging_namemap"])
    L.OUT["built"] = dict(rig=rig2.name, coll=pc.name, bones=len(rig2.data.bones), namemap_sample=dict(list(nm.items())[:4]),
                          sockets=[b.name for b in rig2.data.bones if "bfa_rig_socket" in b], fits=None)
    # the rest pose: deform bones against their rest (IK at rest)
    bpy.context.view_layer.update()
    worst = max(max((rig2.pose.bones[n].head - rig2.data.bones[n].head_local).length, (rig2.pose.bones[n].tail - rig2.data.bones[n].tail_local).length)
                for n in rig2.data.bones.keys() if rig2.data.bones[n].use_deform)
    L.check("J: the built part sits at rest (deform bones vs rest)", worst < 0.001, worst_mm=round(worst * 1000, 3))
    # which side of the hip-hock line the stifle and the pole are on, in the part and in the built rig (+1: the side the stifle bends to)
    def side_of(H, K_, Hk, pole):
        u = (Hk - H).normalized()
        bend = (K_ - H) - u * (K_ - H).dot(u)
        return round(bend.length * 1000, 1), (1 if (pole - K_).dot(bend) > 0 else -1)
    srcp = bpy.data.objects["Hind leg"]
    sb = srcp.data.bones
    s_ = side_of(sb["DEF-thigh.L"].head_local, sb["DEF-thigh.L"].tail_local, sb["DEF-shin.L"].tail_local, sb["knee_pole.L"].head_local)
    bb = rig2.data.bones
    b_ = side_of(bb[nm["DEF-thigh.L"]].head_local, bb[nm["DEF-thigh.L"]].tail_local, bb[nm["DEF-shin.L"]].tail_local, bb[nm["knee_pole.L"]].head_local)
    fwd = Vector((0, -1, 0)) if faces_minus_y else Vector((0, 1, 0))
    H_, K2, Hk2 = (rig2.matrix_world @ bb[nm[n]].head_local for n in ("DEF-thigh.L", "DEF-shin.L", "DEF-meta.L"))
    u = (Hk2 - H_).normalized()
    bend_w = (K2 - H_) - u * (K2 - H_).dot(u)
    L.OUT["bend"] = dict(part_stifle_off_line_mm=s_[0], part_pole_on_bend_side=s_[1], built_stifle_off_line_mm=b_[0], built_pole_on_bend_side=b_[1],
                         built_stifle_bends_forward=bool(bend_w.dot(fwd) > 0), pole_world=list(rig2.matrix_world @ bb[nm["knee_pole.L"]].head_local))
    L.log("BEND", json.dumps(L.OUT["bend"]))
    pole_w = rig2.matrix_world @ bb[nm["knee_pole.L"]].head_local
    hip_w = rig2.matrix_world @ bb[nm["DEF-thigh.L"]].head_local
    L.check("J: the hind leg built nearly straight on the wrong side keeps its own bend side: the pole is in front of the leg (the dog faces -Y)", (pole_w.y < hip_w.y) if faces_minus_y else (pole_w.y > hip_w.y),
            pole_y=round(pole_w.y, 3), hip_y=round(hip_w.y, 3))
    chain_len = sum((Vector(L.OUT["guess_positions"][a]) - Vector(L.OUT["guess_positions"][b])).length for a, b in zip(list(L.OUT["guess_positions"]), list(L.OUT["guess_positions"])[1:]))
    L.check("J: the default shape of the made part at the drop was the part's own size (chain length under 1 m, not the dog's 4.5 m)", chain_len < 1.0, chain_len_m=round(chain_len, 3))
    # --- K: pose by mouse: Pose Mode from the mode menu, then drag the foot IK control with the tweak tool
    L.set_selected([rig2])
    bpy.context.view_layer.objects.active = rig2
    yield from LP.click((82, sy(67)), settle=0.8)
    L.screenshot("23_mode_menu")
    if MODE_POSE_ITEM is None:
        L.send('ESC', 'PRESS', 82, sy(67))
        yield L.sleep(0.4)
        return
    yield from LP.click(MODE_POSE_ITEM, settle=1.0)
    L.check("K: Pose Mode from the mode menu", rig2.mode == 'POSE', mode=rig2.mode)
    foot = nm.get("foot_ik.L")
    toe = nm.get("DEF-toe.L")
    t0 = rig2.matrix_world @ rig2.pose.bones[toe].tail
    pf = L.view_to_window(rig2.matrix_world @ (rig2.pose.bones[foot].head.lerp(rig2.pose.bones[foot].tail, 0.6)))
    yield from LP.drag(pf, (pf[0] - 40, pf[1] + 60), steps=14)
    bpy.context.view_layer.update()
    t1 = rig2.matrix_world @ rig2.pose.bones[toe].tail
    L.check("K: dragging the foot IK control (tweak) moved the toe", (t1 - t0).length > 0.03, moved_mm=round((t1 - t0).length * 1000, 1))
    L.screenshot("24_posed")
    mesh_mod = any(m.type == 'ARMATURE' and m.object == rig2 for m in dog.modifiers)
    L.OUT["dog_armature_modifier"] = mesh_mod
    yield from LP.key('Z', 600, 400, ctrl=True)
    yield L.sleep(0.6)
    L.screenshot("25_after_ctrl_z")


L.run(test, limit=230.0)



