"""REVIEW v6.1, check C(5): do exports / renders see the Live holds without a bake? -- <out> <what>
what: bvh | fbx | abc | gltf | render. Counts the live handler's calls and solves during the export and, for BVH, reads the tip joint back from the file
(world position of the contact joint at a held frame vs the plant)."""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, addon_utils
A = sys.argv[sys.argv.index("--") + 1:]; OUT, WHAT = A[0], A[1]
G = rv.init("tentacle", OUT); C, R, S, PW = G["C"], G["R"], G["S"], G["PW"]
import puppet_v61_live as LIVE
rv.leave(); PW.tool_sync(); sc = bpy.context.scene; res = dict(what=WHAT)
c0 = dict(calls=LIVE.S["calls"], solved=LIVE.S["solved"]); t0 = time.perf_counter(); err = None
path = os.path.join(OUT, "exp." + {"bvh": "bvh", "fbx": "fbx", "abc": "abc", "gltf": "glb", "render": "png"}[WHAT])
try:
    if WHAT == "bvh":
        addon_utils.enable("io_anim_bvh", default_set=False)
        for o in bpy.context.view_layer.objects: o.select_set(o == G["arm"])
        bpy.context.view_layer.objects.active = G["arm"]
        if G["arm"].mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.export_anim.bvh(filepath=path, frame_start=14, frame_end=20, global_scale=1.0, root_transform_only=False)
    elif WHAT == "fbx":
        addon_utils.enable("io_scene_fbx", default_set=False)
        bpy.ops.export_scene.fbx(filepath=path, bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False, use_selection=False)
    elif WHAT == "gltf":
        addon_utils.enable("io_scene_gltf2", default_set=False)
        bpy.ops.export_scene.gltf(filepath=path, export_animations=True)
    elif WHAT == "abc":
        bpy.ops.wm.alembic_export(filepath=path, start=14, end=20, as_background_job=False)
    elif WHAT == "render":
        cd_ = bpy.data.cameras.new('rvcam'); co_ = bpy.data.objects.new('rvcam', cd_); sc.collection.objects.link(co_); co_.location = (0, -6, 1); co_.rotation_euler = (1.5708, 0, 0); sc.camera = co_
        sc.render.engine = 'CYCLES'; sc.cycles.samples = 1; sc.cycles.device = 'CPU'; sc.render.resolution_x = 32; sc.render.resolution_y = 32; sc.frame_start = 20; sc.frame_end = 21; sc.render.filepath = os.path.join(OUT, "r_")
        bpy.ops.render.render(animation=True)
except Exception as e: err = repr(e)
res.update(error=err, seconds=round(time.perf_counter() - t0, 2), handler_calls=LIVE.S["calls"] - c0["calls"], solves=LIVE.S["solved"] - c0["solved"], file=os.path.exists(path) and os.path.getsize(path))
if WHAT == "bvh" and os.path.exists(path):
    # import it back into the same file and measure the tip of the imported armature at a held frame against the plant (the rig's tip at frame 15, live)
    rv.at(15); plant = rv.Pw()[S.N - 1].copy()
    bpy.ops.import_anim.bvh(filepath=path, global_scale=1.0, frame_start=14, use_fps_scale=False, update_scene_fps=False, update_scene_duration=False)
    imp = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o != G["arm"]][-1]
    out = {}
    for f in (15, 17, 20):
        LIVE.S["on"] = False; sc.frame_set(f); bpy.context.view_layer.update()
        tipb = sorted(imp.pose.bones, key=lambda b: len(b.parent_recursive))[-1]
        tip = np.array(imp.matrix_world @ tipb.tail)
        out[f] = round(float(np.linalg.norm(tip - plant) * 1e3), 2)
    LIVE.S["on"] = True
    LIVE.S["on"] = False; rv.at(17); raw17 = rv.Pw()[S.N - 1].copy(); LIVE.S["on"] = True
    res["bvh_tip_vs_plant_mm"] = out; res["raw_tip_vs_plant_at_17_mm"] = round(float(np.linalg.norm(raw17 - plant) * 1e3), 2)
rv.log("EXPORT", json.dumps(res, default=str)); rv.dumpj("export_%s.json" % WHAT, res)
