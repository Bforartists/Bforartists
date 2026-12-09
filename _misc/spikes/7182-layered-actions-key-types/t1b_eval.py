# Evaluation with a second layer: not creatable via Python (see t1). Try anyway via legacy-free paths:
# copy a 1-layer action and see if any API can append a layer (expected: none).
import bpy
act = bpy.data.actions.new("A"); act.layers.new("L1")
print("has layers.new only via RNA:", [f.identifier for f in bpy.types.ActionLayers.bl_rna.functions])
try:
    act.layers.new("L2")
except Exception as e:
    print("REFUSED", str(e).strip())
# join/merge operators that might create layers
for name in dir(bpy.ops.action):
    if any(k in name for k in ("layer","merge","join","strip","append","push")):
        print("ops.action.", name)
for name in dir(bpy.ops.anim):
    if any(k in name for k in ("layer","merge","strip","slot")):
        print("ops.anim.", name)
