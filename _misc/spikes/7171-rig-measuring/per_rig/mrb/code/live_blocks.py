import bpy
p = "D:/LIBRARY/RIGS/MrBHead-CC0.blend"
with bpy.data.libraries.load(p, link=False) as (src, dst):
    for a in ("actions", "scenes", "armatures", "objects", "collections", "texts", "node_groups", "meshes", "worlds", "workspaces", "screens", "libraries"):
        try: print("SRC", a, len(getattr(src, a)), list(getattr(src, a))[:6])
        except Exception as e: print("SRC", a, "err", e)
    dst.scenes = list(src.scenes); dst.actions = list(src.actions); dst.texts = list(src.texts)
for s in bpy.data.scenes: print("SCENE", s.name, s.unit_settings.system, s.unit_settings.scale_length, s.render.fps, s.frame_start, s.frame_end, s.frame_current, s.use_gravity)
for a in bpy.data.actions: print("ACTION", a.name, a.users)
for t in bpy.data.texts: print("TEXT", t.name, len(t.as_string()))
