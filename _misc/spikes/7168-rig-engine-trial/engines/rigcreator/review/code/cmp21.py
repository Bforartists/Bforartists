import json,sys
a=json.load(open("audit_asset_off.json"))["armatures"]; s=json.load(open("audit_split_off.json"))["armatures"]["RC RIG BIPED Light"]
r=a["Rig_Reference_Human"]
print("asset==split:", sorted(r["driven_missing"])==sorted(s["driven_missing"]))
for p in sorted(s["driven_missing"]): print(" ",p)
print(json.dumps(s["missing_detail"],indent=0)[:3000])
print("asset stored group:", r["stored_group"]); print("split stored group:", s["stored_group"])
print("asset cons:", json.dumps(r["constraint_state"])); print("split cons:", json.dumps(s["constraint_state"]))
