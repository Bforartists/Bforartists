"""review v5.7 (Feature B): longest joint names of the maps (property name puppet_pin_<joint> must stay <= 63 chars) and names with characters that need escaping in a data path. Plain python."""
import json
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/puppet-round/")
fs = ["v6_4_window/code/maps/rigify__biped_light__readorg.json", "v6_4_window/code/maps/rigify__biped_light.json", "variety/quadruped/review/maps/dog_auto2_final.json", "variety/tube/review/maps/T12__tilt30.json",
      "variety/mixamo/maps/mixamo_puppet.json", "variety/cloudrig/maps/cloudrig__biped_light__LIKORch_tw.json", "variety/arp/maps/arp_light_fk_ankle80.json", "variety/rigcreator/maps/rc_read.json"]
m = json.load(open(W + fs[0])); print("keys", list(m.keys()))
for f in fs:
    m = json.load(open(W + f)); js = m.get("joints")
    if isinstance(js, dict): names = list(js)
    elif isinstance(js, list): names = [j["name"] if isinstance(j, dict) else j for j in js]
    else: names = []
    bad = [n for n in names if any(c in n for c in '"\\')]
    print(f.split("/")[-1], len(names), max(names, key=len) if names else None, max(map(len, names)) if names else 0, "prop len", 11 + (max(map(len, names)) if names else 0), "bad", bad)
m = json.load(open(W + fs[0])); print(json.dumps(m.get("limbs"), indent=0)[:2500])
