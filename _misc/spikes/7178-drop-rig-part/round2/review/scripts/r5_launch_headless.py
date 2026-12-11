"""R5: code/launch_user.py run headless, unchanged except two things: the window timer is replaced by a direct call of setup() after
the file is ready, and the GPU backend query is replaced by a fixed string (no GPU headless). The source is read and executed in
memory; the file itself is not changed.  -- <subject> <with_rig 0|1> <logs folder> <result name>"""
import bpy, sys, os, json
RV = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src_path = os.path.join(os.path.dirname(RV), "code", "launch_user.py")
src = open(src_path).read()
n_timer = src.count("bpy.app.timers.register(setup, first_interval=1.0)")
n_gpu = src.count("import gpu\n") + src.count("gpu.platform.backend_type_get()")
src = src.replace("bpy.app.timers.register(setup, first_interval=1.0)", "_SETUP_RESULT = setup()")
src = src.replace("    import gpu\n", "")
src = src.replace("gpu.platform.backend_type_get()", "'(headless, not queried)'")
argv = sys.argv[sys.argv.index("--") + 1:]
g = {"__file__": src_path, "__name__": "__launch__"}
exec(compile(src, src_path, "exec"), g)
scene_objs = [o.name for o in bpy.context.scene.objects]
part = bpy.data.objects.get("Part Arm")
wm = bpy.context.window_manager
area = next((a for a in wm.windows[0].screen.areas if a.type == 'VIEW_3D'), None)
res = dict(subject=argv[0], with_rig=argv[1], replaced=dict(timer=n_timer, gpu=n_gpu), setup_returned=g.get("_SETUP_RESULT"),
           scene_objects=scene_objs, part_in_data=part is not None, part_users_collection=len(part.users_collection) if part else None,
           part_in_scene="Part Arm" in scene_objs, part_is_asset=bool(part and part.asset_data), part_fake_user=bool(part and part.use_fake_user),
           active=bpy.context.view_layer.objects.active.name if bpy.context.view_layer.objects.active else None,
           shelf_shown=area.spaces.active.show_region_asset_shelf if area else None, sidebar_shown=area.spaces.active.show_region_ui if area else None,
           max_radius=round(wm.bfa_rig_max_radius, 3), libraries=[(l.name, os.path.basename(l.path)) for l in bpy.context.preferences.filepaths.asset_libraries],
           operators=[hasattr(bpy.ops.bfa_rig, n) for n in ("drop_part", "build_state", "remove_last")],
           shelf_class=hasattr(bpy.types, "VIEW3D_AST_bfa_rig_parts"))
log = os.path.join(argv[2], "launch_user_%s.log" % argv[0])
res["log_tail"] = open(log).read().splitlines()[-3:] if os.path.exists(log) else None
json.dump(res, open(os.path.join(RV, "results", argv[3]), "w"), indent=1)
print("R5", json.dumps(res)[:1500])
