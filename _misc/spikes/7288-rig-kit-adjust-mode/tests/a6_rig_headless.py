# SPDX-License-Identifier: GPL-2.0-or-later
"""A6 headless: Adjust Rig on a five-part character (spine, two arms, two legs built by dropping parts as in round 4). Move the shared shoulder socket and a knee, Apply: only those parts are
rebuilt, same bone names and ids, a keyed pose still plays, the edge stretch is not worse. -- <subject light|female> <skin on|off>"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
from bfa_rigging import adjust as A, adjust_ui
subject, skin = args()[0], args()[1] == "on"
S = SUBJECTS[subject]
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", S["blend"]))
drop.register(); ops.register(); adjust_ui.register()
body = bpy.data.objects[S["obj"]]
RF = {"light": "biped_light", "female": "body_female_stylized"}[subject]
RR = json.load(open(os.path.join(W, "results", "ref_rigify_%s.json" % RF)))
OFF = Vector(RR["DEF-upper_arm.L"]["head"]) - refs(subject, body)["L"]["shoulder"]
g = lambda n, k="head": Vector(RR[n][k]) - OFF
pel, neck = g("DEF-spine"), g("DEF-spine.004")
view = HV.MatView("front", body.matrix_world @ Vector((0, 0, 0.9)), True)
D = {n: drop.read_definition_from_file(os.path.join(W, "bfa_rigging", "parts.blend"), n) for n in ("Part Spine", "Part Arm", "Part Leg")}
res = dict(subject=subject, skin_on_apply=skin)


def drop_at(part, variant, point):
    dg = bpy.context.evaluated_depsgraph_get()
    o, d = view.ray_at(view.project(point))
    st = drop.make_state(dg, bpy.context.scene, D[part], variant, o, d)
    assert st["kind"] == "ok", (variant, st["reason"])
    return drop.build_from_state(bpy.context, st, D[part]), st


rep_s, st_s = drop_at("Part Spine", "spine", pel * 0.35 + neck * 0.65)
rig = bpy.data.objects[body.name + " Rig"]
socks = {s["bone"]: s for s in drop.find_sockets(bpy.context.scene, "limb_root,leg_root,head_root")}
res["guess_kinds"] = {}
for side in "LR":
    r_, st_ = drop_at("Part Arm", "arm", socks["SOCK-shoulder." + side]["pos"]); res["guess_kinds"]["arm." + side] = (st_.get("guess") or {}).get("kind")
for side in "LR":
    r_, st_ = drop_at("Part Leg", "leg", socks["SOCK-hip." + side]["pos"]); res["guess_kinds"]["leg." + side] = (st_.get("guess") or {}).get("kind")
parts = sorted(c.name for c in rig.data.collections_all if "bfa_rigging_anchors" in c)
res["parts"] = parts
bpy.context.view_layer.update()
suf = ".L"
# a keyed pose on the left arm
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
pb = rig.pose.bones
pb["ik_hand.L"]["ik"] = 0.0
pb["fk_forearm.L"].rotation_mode = 'XYZ'
pb["fk_forearm.L"].rotation_euler = (0.4, 0, 0); pb["fk_forearm.L"].keyframe_insert("rotation_euler", frame=1)
pb["fk_forearm.L"].rotation_euler = (0.9, 0, 0); pb["fk_forearm.L"].keyframe_insert("rotation_euler", frame=20)
bpy.ops.object.mode_set(mode='OBJECT')
POSES = [("elbow L 0.7", {"fk_forearm.L": (0.7, 0, 0)}), ("shoulder L 0.5", {"fk_upper_arm.L": (0.0, 0.0, 0.5)}), ("spine turn", {"spine_chest": (0.0, 0.0, 0.3)}),
         ("hips turn", {"spine_hips": (0.0, 0.0, 0.25)}), ("knee L", {"fk_thigh.L": (0.6, 0, 0), "fk_shin.L": (0.5, 0, 0)}), ("knee R", {"fk_thigh.R": (0.6, 0, 0), "fk_shin.R": (0.5, 0, 0)})]
# the legs/arms are FK-driven only when the switch says FK
bpy.ops.object.mode_set(mode='POSE')
for side in "LR":
    for bn in ("ik_foot." + side, "ik_hand." + side):
        if bn in rig.pose.bones:
            rig.pose.bones[bn]["ik"] = 0.0
bpy.ops.object.mode_set(mode='OBJECT')
tear0 = [tear_probe([body], rig, lab, rot) for lab, rot in POSES]
bones0 = {b.name: (tuple(round(c, 6) for c in b.head_local), tuple(round(c, 6) for c in b.tail_local), b.get("bfa_rig_id")) for b in rig.data.bones}
W0 = None
# --- Adjust Rig
parts_ = A.begin_rig(bpy.context, rig)
res["session"] = dict(parts=[p["label"] for p in parts_], anchors=len(A.ADJ["flat"]), links=len(A.ADJ["links"]))
by = {p["label"]: i for i, p in enumerate(parts_)}
sh = ("sock_shoulder_L")
A.move_anchor(by["Spine"], sh, parts_[by["Spine"]]["pos"][sh] + Vector((0.0, 0.0, 0.05)))             # the shared shoulder socket up 5 cm
changed_by_link = [p["label"] for p in parts_ if A.moved_anchors(p)]
kn = parts_[by["Leg.L"]]["pos"]["knee"]
A.move_anchor(by["Leg.L"], "knee", kn + Vector((0.0, -0.03, 0.0)))                                       # a knee 3 cm forward
res["changed_parts_before_apply"] = [p["label"] for p in parts_ if A.moved_anchors(p)]
bpy.context.window_manager.bfa_rig_adj_skin = skin
bpy.context.window_manager.bfa_rig_adj_parent = False
t0 = time.perf_counter()
text = A.apply_session(bpy.context)
res["apply_ms"] = round((time.perf_counter() - t0) * 1000, 1)
res["apply_text"] = text
res["reskin"] = [r.get("reskin") for r in A.ADJ["last_reports"]]
A.end_session(bpy.context)
bones1 = {b.name: (tuple(round(c, 6) for c in b.head_local), tuple(round(c, 6) for c in b.tail_local), b.get("bfa_rig_id")) for b in rig.data.bones}
res["same_bone_names"] = sorted(bones0) == sorted(bones1)
res["same_ids"] = all(bones0[n][2] == bones1[n][2] for n in bones0)
moved_b = sorted(n for n in bones0 if bones0[n][:2] != bones1[n][:2])
res["bones_moved"] = len(moved_b); res["moved_names"] = moved_b
own = {}
for c in rig.data.collections_all:
    if "bfa_rigging_bones" in c:
        for bn in json.loads(c["bfa_rigging_bones"]):
            own[bn] = c.name
def part_of(bn):
    return own.get(bn, "shared")
res["bones_moved_by_part"] = {}
for n in moved_b:
    res["bones_moved_by_part"][part_of(n)] = res["bones_moved_by_part"].get(part_of(n), 0) + 1
res["parts_untouched"] = sorted(set(parts) - set(res["bones_moved_by_part"]))
# the keyed pose
bpy.context.scene.frame_set(10)
v = rig.pose.bones["fk_forearm.L"].rotation_euler[0]
bpy.context.scene.frame_set(1)
res["keyed_frame10"] = round(v, 3)
act = rig.animation_data.action
fcs = fcurves_of(act)
res["fcurves"] = len(fcs)
res["fcurves_resolve"] = all(bool(rig.path_resolve(fc.data_path, False) is not None) for fc in fcs)
tear1 = [tear_probe([body], rig, lab, rot) for lab, rot in POSES]
res["tears_before"], res["tears_after"] = tear0, tear1
res["tears_summary"] = dict(before=dict(over2x=sum(t["edges_over_2x"] for t in tear0), over4x=sum(t["edges_over_4x"] for t in tear0), max=max(t["max_stretch"] for t in tear0)),
                            after=dict(over2x=sum(t["edges_over_2x"] for t in tear1), over4x=sum(t["edges_over_4x"] for t in tear1), max=max(t["max_stretch"] for t in tear1)))
print(json.dumps({k: res[k] for k in res if not k.startswith("tears_b") and not k.startswith("tears_a")}, indent=1, default=str))
write_json("a6_rig_%s_%s.json" % (subject, "skin" if skin else "noskin"), res)
