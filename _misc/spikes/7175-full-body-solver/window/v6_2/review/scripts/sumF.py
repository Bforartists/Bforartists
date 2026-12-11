"""REVIEW v6.2: summary of the final verification run (F_*) on the patch."""
import json, glob, os, re
O = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/review/out/"); L = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/review/logs/")
ed = [json.load(open(f)) for f in glob.glob(O + "G_ed_*/ed.json")]
held = [d for d in ed if "freearm" not in d["ctrl"] and "LeftArm" not in d["ctrl"]]
print("edit runs", len(ed), "| worst moved after key", max(d["after_key"]["moved_after_key"]["all"] for d in ed), "| worst ctrl diff", max(d["after_key"]["ctrl_value_diff"] for d in ed),
      "| repeat", max(d["repeat_mm"] for d in ed), "| rows changed", sum(d["animator_rows_changed"] for d in ed),
      "| break said on held-limb edits", sum(1 for d in held if "breaks" in d["after_key"]["line"] or d["after_key"]["contact_err_after"] < 1), "/", len(held),
      "| first ms", min(d["cost_ms"]["first_mean"] for d in ed), "-", max(d["cost_ms"]["first_mean"] for d in ed), "| second ms max", max(d["cost_ms"]["second_mean"] for d in ed))
worst_q = max(((d["pops"]["quarter"]["jerk_after"] - max(d["pops"]["quarter"]["jerk_raw_after_edit"], d["pops"]["quarter"]["jerk_before"])), d["ctrl"], d["deg"]) for d in ed)
worst_w = max(((d["pops"]["whole"]["jerk_after"] - max(d["pops"]["whole"]["jerk_raw_after_edit"], d["pops"]["whole"]["jerk_before"])), d["ctrl"], d["deg"]) for d in ed)
print("pops: worst excess over max(animator's own keys, before) quarter", worst_q, "whole", worst_w)
for f in sorted(glob.glob(L + "G_rt_*.log")):
    l = [x for x in open(f, errors="replace") if "RV RT61" in x]
    if l: d = json.loads(l[-1].split("RT61", 1)[1]); print("RT", os.path.basename(f)[5:-4], "rep", d["worst_repeat_mm"], "hold", d["worst_hold_mm"], "free", d["worst_free_vs_raw_mm"], "jump", d["worst_jump_after_key_mm"], "ctrl", d["worst_ctrl_value_diff"], "spring", d["worst_bone_tail_springback_mm"])
for f in sorted(glob.glob(O + "G_det_*/det.json")):
    d = json.load(open(f)); d.pop("code", None); [d.pop(k, None) for k in list(d) if "before" in k]; print("DET", json.dumps(d)[:300])
for f in sorted(glob.glob(O + "G_sav_*/sav.json")):
    d = json.load(open(f)); d.pop("code", None); d.pop("state_after_bake", None); print("SAV", json.dumps(d)[:330])
for f in sorted(glob.glob(L + "G_bt_*.log")):
    l = [x for x in open(f, errors="replace") if "SUMMARY" in x]; print("BT", os.path.basename(f), l[-1].strip()[12:] if l else "NO SUMMARY")
for f in sorted(glob.glob(O + "G_rnd_*/rnd.json")):
    print("RND", os.path.basename(os.path.dirname(f)), json.load(open(f))["res"])
for f in sorted(glob.glob(O + "G_idle_*/*.json")):
    d = json.load(open(f)); print("IDLE", os.path.basename(f), d.get("idle_50_ticks_normal"), d.get("handlers"), d.get("handlers_after_unregister"))
