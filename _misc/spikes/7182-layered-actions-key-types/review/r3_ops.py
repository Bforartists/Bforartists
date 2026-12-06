# Review: do the key-type operators exist, and can they run in background with a Dope Sheet temp_override?
import bpy
print("hasattr is not a test: hasattr(bpy.ops.action,'no_such_op') =", hasattr(bpy.ops.action, "no_such_op"))
for mod, names in (("action", ("keyframe_type", "select_by_type", "select_grouped", "select_key_type")),
                   ("graph", ("keyframe_type", "select_by_type"))):
    m = getattr(bpy.ops, mod)
    for n in names:
        print(f"bpy.ops.{mod}.{n} registered:", n in dir(m))

# keep the factory window/screen (use_empty only empties the scene)
o = bpy.data.objects.new("O", None); bpy.context.scene.collection.objects.link(o)
bpy.context.view_layer.objects.active = o; o.select_set(True)
types = ['KEYFRAME', 'BREAKDOWN', 'MOVING_HOLD', 'EXTREME', 'JITTER', 'GENERATED']
for i, t in enumerate(types):
    o.keyframe_insert("location", index=0, frame=1 + i * 10, keytype=t)
act = o.animation_data.action
fc = act.layers[0].strips[0].channelbag(o.animation_data.action_slot).fcurves.find("location", index=0)
def state():
    return [(k.type[:3], k.select_control_point) for k in fc.keyframe_points]

wm = bpy.context.window_manager
print("windows:", len(wm.windows))
win = wm.windows[0]
area = max(win.screen.areas, key=lambda a: a.width * a.height)
print("using area", area.type, "->", end=" ")
area.type = 'DOPESHEET_EDITOR'
print("(space mode", area.spaces.active.mode, ")", end=" ")
region = next(r for r in area.regions if r.type == 'WINDOW')
print(area.type)
with bpy.context.temp_override(window=win, area=area, region=region):
    print("poll select_by_type:", bpy.ops.action.select_by_type.poll(), "poll keyframe_type:", bpy.ops.action.keyframe_type.poll())
    bpy.ops.action.select_all(action='DESELECT')
    print("select_by_type GENERATED extend=False ->", bpy.ops.action.select_by_type(type='GENERATED', extend=False), state())
    print("select_by_type EXTREME extend=True ->", bpy.ops.action.select_by_type(type='EXTREME', extend=True), state())
    print("keyframe_type BREAKDOWN on selection ->", bpy.ops.action.keyframe_type(type='BREAKDOWN'), state())
    try:
        print("select_grouped ->", bpy.ops.action.select_grouped())
    except Exception as e:
        print("select_grouped FAIL", repr(str(e))[:120])

# Graph Editor: select_by_type poll accepts it too
area.type = 'GRAPH_EDITOR'
region = next(r for r in area.regions if r.type == 'WINDOW')
with bpy.context.temp_override(window=win, area=area, region=region):
    print("graph editor poll select_by_type:", bpy.ops.action.select_by_type.poll())

# operator keying with tool setting
ts = bpy.context.scene.tool_settings
ts.keyframe_type = 'EXTREME'
area.type = 'VIEW_3D'
region = next(r for r in area.regions if r.type == 'WINDOW')
bpy.context.scene.frame_set(100)
o.location = (3, 3, 3)
with bpy.context.temp_override(window=win, area=area, region=region):
    print("anim.keyframe_insert (operator) ->", bpy.ops.anim.keyframe_insert())
cb = act.layers[0].strips[0].channelbag(o.animation_data.action_slot)
print("operator key at 100 type:", [(k.co.x, k.type) for f in cb.fcurves for k in f.keyframe_points if k.co.x == 100])
o.location = (4, 4, 4)
o.keyframe_insert("location", frame=110)
print("python keyframe_insert at 110 (ts=EXTREME):", sorted({k.type for f in cb.fcurves for k in f.keyframe_points if k.co.x == 110}))
fcn = cb.fcurves.find("location", index=1)
print("keyframe_points.insert default with ts=EXTREME:", fcn.keyframe_points.insert(120, 1.0).type)
print("DopeSheet props:", [p.identifier for p in bpy.types.DopeSheet.bl_rna.properties])
