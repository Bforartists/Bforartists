"""R4: socket snap data path with the sibling's arm rig (appended into this scratch session; the source file is never saved).
1. Where the sibling's bones sit relative to the light biped (bone heads, spine_3 against the shoulder joint).
2. The prototype's test set-up reproduced with own views: armature moved so spine_3's head sits on the left shoulder; drop
   rays 3 cm and 8 cm from the socket, plus a radius sweep.
3. The natural set-up: the rig aligned with the body (no move): does a drop on the shoulder snap, and where does a drop on
   spine_3's own head put the arm?
4. Depth: a socket hidden behind the body still snaps.
args: <out json>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *
sys.path.insert(0, CODE)
import placement
import bfa_rig_drop as rd

out_path = argv()[0]
R = {}
body = bpy.data.objects["BIPED Light"]
MW = body.matrix_world
ref = rig_joints(os.path.join(RIGS, "rigify__biped_light.blend"), "RIG BIPED Light", "RGF BIPED Light")
JL = {k: ref["mesh_from_arm"] @ v for k, v in ref["J"]["L"].items()}
J = {k: MW @ v for k, v in JL.items()}
sib = os.path.join(os.path.dirname(WORK), "7179_arm_noscript", "blend", "arm_noscript.blend")
with bpy.data.libraries.load(sib, link=False) as (src, dst):
    dst.objects = [n for n in src.objects if n == "Arm"]
ao = dst.objects[0]
bpy.context.scene.collection.objects.link(ao)
R["armature_data_props"] = {k: ao.data[k] for k in ao.data.keys() if k.startswith("bfa_rig_") and isinstance(ao.data[k], (int, float, str))}
R["armature_basis_translation"] = ao.matrix_basis.translation
R["bones"] = {b.name: dict(head_local=Vector(b.head_local), parent=b.parent.name if b.parent else None,
                           props=[k for k in b.keys()]) for b in ao.data.bones}
# the sibling stands like the rig copies (+8 m in Y): put it on the body without changing its local frame
ao.matrix_world = MW.copy()
bpy.context.view_layer.update()
sb = ao.data.bones["spine_3"]
head_world = ao.matrix_world @ Vector(sb.head_local)
R["spine_3_head_to_left_shoulder_mm"] = (head_world - J["shoulder"]).length * 1000
near = sorted(((ao.matrix_world @ Vector(b.head_local) - J["shoulder"]).length * 1000, b.name) for b in ao.data.bones)[:3]
R["bones_nearest_left_shoulder_mm"] = near
dg = bpy.context.evaluated_depsgraph_get()
with bpy.data.libraries.load(os.path.join(WORK, "assets", "rig_parts.blend"), link=False) as (src, dst2):
    dst2.objects = ["Part Arm"]
defn = rd.definition_from_object(dst2.objects[0]); tpl = rd.template_from(defn)
bpy.data.objects.remove(dst2.objects[0])
R["sockets_before_property"] = len(rd.find_sockets(bpy.context.scene))
sb["bfa_rig_socket"] = "limb_root"
target = MW @ Vector((0, 0, 1.2))

# 3. natural set-up: the rig aligned with the body
socks = rd.find_sockets(bpy.context.scene)
nat = {}
for vname in ("front", "q_front_charleft", "top"):
    cd, up = view_set()[vname]
    v = PixView(target, cd, up, persp=True)
    r = placement.place_part(dg, v, v.project(J["shoulder"]), tpl, sockets=socks)
    nat[vname + "|drop_on_shoulder"] = dict(snapped=r["socket"] is not None, root_err_mm=(r["markers"]["shoulder"]["pos"] - J["shoulder"]).length * 1000)
    r = placement.place_part(dg, v, v.project(head_world), tpl, sockets=socks)
    nat[vname + "|drop_on_spine_3_head"] = dict(snapped=r["socket"] is not None, state=r["state"],
                                                 root_err_mm=(r["markers"]["shoulder"]["pos"] - J["shoulder"]).length * 1000,
                                                 elbow_err_mm=(r["markers"]["elbow"]["pos"] - J["elbow"]).length * 1000)
R["natural"] = nat

# 2. the prototype's set-up: move the armature so spine_3's head sits on the left shoulder
ao.location += J["shoulder"] - head_world
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
socks = rd.find_sockets(bpy.context.scene)
S = socks[0][1]
R["moved_socket_to_shoulder_mm"] = (S - J["shoulder"]).length * 1000
sweep = {}
for mname, mk in (("ortho", dict(persp=False)), ("persp5m", dict(persp=True))):
    for vname in ("front", "q_front_charleft", "top", "low_front_20up"):
        cd, up = view_set()[vname]
        v = PixView(target, cd, up, **mk)
        mpp = v.metres_per_pixel(S)
        x0, y0 = v.project(S)
        for off_cm in (1, 3, 4.5, 5.5, 8):
            r = placement.place_part(dg, v, (x0, y0 + off_cm / 100.0 / mpp), tpl, sockets=socks)
            o, d = v.ray_at((x0, y0 + off_cm / 100.0 / mpp))
            sweep["%s|%s|%.1fcm" % (mname, vname, off_cm)] = dict(
                snapped=r["socket"] is not None, ray_to_socket_mm=placement.find_socket(o, d, socks, 10.0)[2] * 1000,
                root_to_socket_mm=(r["markers"]["shoulder"]["pos"] - S).length * 1000 if r["socket"] else None, state=r["state"])
R["sweep"] = sweep
g = None
v = PixView(target, (0, -1, 0), (0, 0, 1), persp=False)
r = placement.place_part(dg, v, v.project(S), tpl, sockets=socks)
g = rd.preview_geometry(dict(kind=r["state"], result=r, names=defn["names"]))
R["preview_roles_on_snap"] = [(p["role"], list(p["colour"])) for p in g["polylines"]]

# 4. depth: from the character's right side the left shoulder (with the socket) is behind the torso and the right arm
cd, up = view_set()["side_from_right"]
v = PixView(target, cd, up, persp=False)
xy = v.project(MW @ Vector((-0.195, 0.0, 1.415)))         # the user aims at the RIGHT shoulder, which is in front
r = placement.place_part(dg, v, xy, tpl, sockets=socks)
first = placement.all_hits(dg, *v.ray_at(xy), 20.0)[0]["location"]
R["hidden_socket"] = dict(snapped=r["socket"] is not None, socket_depth_behind_first_surface_m=(S - first).length if r["socket"] else None,
                          side=r.get("side"))
dump(out_path, R)
print("R4", json.dumps({k: R[k] for k in ("spine_3_head_to_left_shoulder_mm", "bones_nearest_left_shoulder_mm", "natural", "hidden_socket", "armature_data_props")}, default=str))
for k, s in sweep.items():
    print("  %-32s snapped %-5s ray-socket %.1f mm root-socket %s" % (k, s["snapped"], s["ray_to_socket_mm"], s["root_to_socket_mm"]))
print("  preview roles", R["preview_roles_on_snap"])
