import bpy
o = bpy.data.objects["own2r biped prod"]
pb = o.pose.bones
print("DRV", [(fc.data_path, fc.driver.expression if fc.driver else None) for fc in o.animation_data.drivers][:6])
print("PROPS", {p.name: [k for k in p.keys()] for p in pb if len(p.keys())})
print("FINGERS", [p.name for p in pb if "finger" in p.name.lower() or "index" in p.name.lower()][:8])
print("IKFK", [(p.name, [c.name for c in p.constraints if "IKFK" in c.name]) for p in pb if p.name.startswith("DEF-thigh.L")])
