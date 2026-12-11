import json, os
O = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_1/review/reg/out")
names = "arp mixamo cloudrig rigcreator quadruped tube wall steps cloudrig2 tube2 steps2 wall2".split()
for n in names:
    for c in ("v61", "patch"):
        p = f"{O}/var_{c}_{n}/res.json"
        if not os.path.exists(p): print(n, c, "NO RES"); continue
        r = json.load(open(p)); s = r["steps"]; e = s.get("e_live_contact", {}); b = s.get("b_joint_drag_50mm", {}); k = s.get("c_skin_drag", {}); d = s.get("d_pie_pin", {}); f = s.get("f_bake", {}); g = s.get("g_remove_bake", {})
        print(f"{n:10s} {c:5s} prep={r.get('prepare_s')} J={r.get('joints')} err={len(r['errors'])} | b mv={b.get('moved_mm')} | c hit={k.get('hit')} {k.get('hit_joint')} mv={k.get('max_joint_move_mm')} | d pin={d.get('pin_set')} clr={d.get('cleared')} | e {e.get('joint')} cons={e.get('contacts')} hold={e.get('hold_err_mm')}@{e.get('worst_frame')} solved={e.get('solved')} ms={e.get('ms_per_frame_mean')}/{e.get('ms_per_frame_max')} | f s={f.get('seconds')} st={f.get('state')} hold={f.get('hold_err_baked_mm')} track={(f.get('layer') or {}).get('track')} | g gone={g.get('layer_track_gone')} blend={g.get('blend_before')}->{g.get('blend_after')} rows={g.get('adiff_rows')} st={g.get('state')}")
        for en, tb in r["errors"]: print("   ERR", en, tb.strip().splitlines()[-1][:150])
