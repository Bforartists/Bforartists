"""Add-on on/off on one pose + what the config motion does in world space.
bforartists -b -t 1 --factory-startup <file> --python s4_addon_config.py -- <tester config.json> <out.json>"""
import bpy, sys, os, json, addon_utils
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv_common as C

argv = sys.argv[sys.argv.index("--") + 1:]
cfg = json.load(open(argv[0])); OUT = argv[1]
R = bpy.data.objects[cfg["armature"]]
res = {"id": cfg["id"], "texts": {t.name: {"use_module": t.use_module, "lines": len(t.lines)} for t in bpy.data.texts},
       "autoexec_in_this_session": bpy.app.autoexec_fail is False and False}
res["rigify_registered_at_start"] = hasattr(bpy.types.PoseBone, "rigify_type")
res["variants"] = {}
for var in cfg["variants"]:
    for pb in R.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
    for s in var.get("set", []):
        C.set_path(R, s["path"], s["value"])
    C.update()
    heads0 = {sp["bone"]: (R.matrix_world @ R.pose.bones[sp["bone"]].head).copy() for sp in var["controls"]}
    def0 = C.deform_world(R)
    for sp in var["controls"]:
        C.apply_spec(R, sp, 1.0)
    C.update()
    a = C.deform_world(R)
    moves = {}
    for sp in var["controls"]:
        if sp.get("channel") == "location":
            d = (R.matrix_world @ R.pose.bones[sp["bone"]].head) - heads0[sp["bone"]]
            moves[sp["bone"] + " " + sp["axis"]] = [round(x * 1000, 1) for x in d]
    locked = [sp["bone"] + " " + sp.get("channel", "") + " " + str(sp.get("axis")) for sp in var["controls"]
              if (sp.get("channel") == "location" and R.pose.bones[sp["bone"]].lock_location["XYZ".index(sp["axis"])])
              or (sp.get("channel", "rotation") == "rotation" and R.pose.bones[sp["bone"]].lock_rotation["XYZ".index(sp["axis"])]
                  and R.pose.bones[sp["bone"]].rotation_mode != 'QUATERNION')]
    no_effect = []
    for sp in var["controls"]:
        b0 = C.deform_world(R)
        C.apply_spec(R, sp, 0.0); C.update()
        b1 = C.deform_world(R)
        C.apply_spec(R, sp, 1.0); C.update()
        if C.cmp_deform(b0, b1)["mm"] < 0.01 and C.cmp_deform(b0, b1)["deg"] < 0.01:
            no_effect.append(sp["bone"])
    addon_utils.enable("rigify", default_set=True, persistent=False)
    C.update()
    b = C.deform_world(R)
    addon_utils.disable("rigify", default_set=True)
    C.update()
    c = C.deform_world(R)
    res["variants"][var["name"]] = {"pose_vs_rest_mm": C.cmp_deform(def0, a)["mm"],
                                    "on_vs_off": C.cmp_deform(a, b), "off_again_vs_off": C.cmp_deform(a, c),
                                    "control_moves_world_mm": moves, "locked_channels_keyed": locked,
                                    "controls_without_effect": no_effect}
C.dump(res, OUT)
print("S4 DONE")
