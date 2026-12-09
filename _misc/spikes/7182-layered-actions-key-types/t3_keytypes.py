import bpy, os
def attempt(label, fn):
    try:
        r = fn(); print("PASS", label, "->", r); return r
    except Exception as e:
        print("FAIL", label, "|", repr(str(e)).strip())
bpy.ops.wm.read_factory_settings(use_empty=True)
print("enum:", [i.identifier for i in bpy.types.Keyframe.bl_rna.properties['type'].enum_items])
o = bpy.data.objects.new("O", None); bpy.context.scene.collection.objects.link(o)
types = ['KEYFRAME','BREAKDOWN','MOVING_HOLD','EXTREME','JITTER','GENERATED']
for i,t in enumerate(types):
    attempt("keyframe_insert keytype=%s"%t, lambda: o.keyframe_insert("location", index=0, frame=1+i*10, keytype=t))
fc = o.animation_data.action.layers[0].strips[0].channelbag(o.animation_data.action_slot).fcurves.find("location", index=0)
print("read types:", [k.type for k in fc.keyframe_points])
# write
for k in fc.keyframe_points: k.type = 'KEYFRAME'
print("after write KEYFRAME:", [k.type for k in fc.keyframe_points])
for k,t in zip(fc.keyframe_points, types): k.type = t
print("after write each:", [k.type for k in fc.keyframe_points])
attempt("invalid type", lambda: setattr(fc.keyframe_points[0], "type", "BOGUS"))
# insert via keyframe_points.insert / add
fc2 = o.animation_data.action.layers[0].strips[0].channelbag(o.animation_data.action_slot).fcurves.new("location", index=1)
attempt("keyframe_points.insert keyframe_type=GENERATED", lambda: fc2.keyframe_points.insert(5, 1.0, keyframe_type='GENERATED').type)
attempt("keyframe_points.insert default", lambda: fc2.keyframe_points.insert(6, 2.0).type)
# tool setting
ts = bpy.context.scene.tool_settings
print("tool_settings.keyframe_type default:", ts.keyframe_type)
ts.keyframe_type = 'EXTREME'
o.location = (0,0,7)
attempt("insert with ts EXTREME, keytype default", lambda: (o.keyframe_insert("location", index=2, frame=3), [k.type for k in o.animation_data.action.layers[0].strips[0].channelbag(o.animation_data.action_slot).fcurves.find("location",index=2).keyframe_points]))
# anim_utils keytype helper
from bpy_extras import anim_utils
print("anim_utils.KeyframesCo/ keytype helper present:", hasattr(anim_utils, "BakeOptions"))
# save/reload
p = os.path.join(os.path.dirname(__file__), "t3_keytypes.blend")
bpy.ops.wm.save_as_mainfile(filepath=p)
bpy.ops.wm.open_mainfile(filepath=p)
o = bpy.data.objects["O"]; a = o.animation_data.action
fc = a.layers[0].strips[0].channelbag(o.animation_data.action_slot).fcurves.find("location", index=0)
print("after reload types:", [k.type for k in fc.keyframe_points])
print("reload matches:", [k.type for k in fc.keyframe_points] == types)
# operators
for opn in ("keyframe_type","select_by_type" ,"select_grouped","select_key_type"):
    print("ops.action has", opn, hasattr(bpy.ops.action, opn))
for opn in ("keyframe_type",):
    print("ops.graph has", opn, hasattr(bpy.ops.graph, opn))
t = bpy.ops.action.keyframe_type.get_rna_type()
print("action.keyframe_type props:", [(p.identifier,[e.identifier for e in p.enum_items] if p.type=='ENUM' else '') for p in t.properties if p.identifier!='rna_type'])
t = bpy.ops.action.select_by_type.get_rna_type() if hasattr(bpy.ops.action,'select_by_type') else None
if t: print("action.select_by_type props:", [p.identifier for p in t.properties if p.identifier!='rna_type'])
print("poll keyframe_type in bg:", bpy.ops.action.keyframe_type.poll())
print("poll select_by_type in bg:", bpy.ops.action.select_by_type.poll() if t else None)
# keyframes dope-sheet filter
print("dopesheet filter props:", [p.identifier for p in bpy.types.DopeSheet.bl_rna.properties if 'type' in p.identifier or 'key' in p.identifier])
# evaluation: values independent of type
act = o.animation_data.action
vals = {}
fc.keyframe_points[0].co[1]=0; fc.keyframe_points[1].co[1]=10; 
for i,k in enumerate(fc.keyframe_points): k.co[1]=i*10; k.handle_left_type='VECTOR'; k.handle_right_type='VECTOR'
fc.update()
def sample():
    return [round(fc.evaluate(f),4) for f in (1,5,11,15,21,31,41,51)]
a1 = sample()
for k in fc.keyframe_points: k.type='KEYFRAME'
fc.update()
a2 = sample()
for k in fc.keyframe_points: k.type='GENERATED'
fc.update()
a3 = sample()
print("eval all-mixed:", a1); print("eval all KEYFRAME:", a2); print("eval all GENERATED:", a3)
print("PASS eval independent of type" if a1==a2==a3 else "FAIL eval differs")
