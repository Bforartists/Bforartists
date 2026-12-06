import bpy
def attempt(label, fn):
    try:
        r = fn(); print("PASS", label, "->", r); return r
    except Exception as e:
        print("REFUSED" if "may not" in str(e) else "FAIL", label, "|", repr(str(e)).strip())
act = bpy.data.actions.new("A")
print("is_action_legacy", act.is_action_legacy, "layers at start", len(act.layers))
l1 = attempt("layers.new L1", lambda: act.layers.new("L1"))
l2 = attempt("layers.new L2", lambda: act.layers.new("L2"))
print("layer count", len(act.layers))
s1 = attempt("strips.new KEYFRAME on L1", lambda: l1.strips.new(type='KEYFRAME'))
s2 = attempt("strips.new KEYFRAME 2nd on L1", lambda: l1.strips.new(type='KEYFRAME'))
print("strip type items:", [i.identifier for i in bpy.types.ActionStrips.bl_rna.functions['new'].parameters['type'].enum_items])
print("Layer props:", [p.identifier for p in bpy.types.ActionLayer.bl_rna.properties])
print("influence/mix_mode in RNA:", 'influence' in bpy.types.ActionLayer.bl_rna.properties, 'mix_mode' in bpy.types.ActionLayer.bl_rna.properties)
print("Strip props:", [p.identifier for p in bpy.types.ActionStrip.bl_rna.properties])
print("KeyframeStrip props:", [p.identifier for p in bpy.types.ActionKeyframeStrip.bl_rna.properties])
if l1:
    attempt("read l1.influence", lambda: l1.influence)
    attempt("set influence 0.5", lambda: setattr(l1, "influence", 0.5))
    attempt("set mix_mode ADD", lambda: setattr(l1, "mix_mode", 'ADD'))
# remove layer then add a new one: is the limit only a count?
attempt("layers.remove L1", lambda: act.layers.remove(l1))
print("layer count after remove", len(act.layers))
# Collection function lists
print("ActionLayers funcs:", [f.identifier for f in bpy.types.ActionLayers.bl_rna.functions])
print("ActionStrips funcs:", [f.identifier for f in bpy.types.ActionStrips.bl_rna.functions])
