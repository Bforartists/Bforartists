# #7179: one summary table per engine and overall from results/. Writes results/summary.json.
import json, glob, os
here = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(here, "results")
truth = json.load(open(os.path.join(R, "truth.json")))
rows = []
for f in sorted(glob.glob(os.path.join(R, "guess_*.json"))):
    n = os.path.basename(f)[6:-5]; g = json.load(open(f)); eng, sub = n.split("__")
    sf = os.path.join(R, "snap_%s.json" % n); snap = json.load(open(sf))["limbs"]
    nf = os.path.join(R, "nostretch_%s.json" % n); ns = json.load(open(nf))["limbs"] if os.path.exists(nf) else []
    i = t = 0
    for l in g["limbs"]:
        if l["kind"].startswith("small"):
            continue
        row = {"engine": eng, "subject": sub, "limb": (l["side"] + " " + l["kind"]), "status": l["status"]}
        wrong = []
        if eng != "rigcreator" and l.get("ik_control") and l.get("fk_controls"):
            wrong = truth[n][t]["wrong"]; t += 1
        if l["status"] == "guessed":
            r = snap[i]
            worst = lambda rec, k: max(v["pct"] for v in rec[k].values())
            mm = lambda rec, k: max(v["mm"] for v in rec[k].values())
            row.update(f2i_pct=worst(r, "fk_to_ik"), f2i_mm=mm(r, "fk_to_ik"), i2f_pct=worst(r, "ik_to_fk"), i2f_mm=mm(r, "ik_to_fk"),
                       btn_mm=max(r["round_trip_button"]["to_fk"]["mm"], r["round_trip_button"]["back_to_ik"]["mm"]))
            if ns:
                row.update(ns_f2i=worst(ns[i], "fk_to_ik"), ns_i2f=worst(ns[i], "ik_to_fk"))
            i += 1
            top = max(row["f2i_pct"], row["i2f_pct"])
            row["class"] = "wrong guess" if wrong else "works" if top <= 0.5 else "off"
        else:
            row["class"] = "refused"
        row["wrong"] = wrong
        rows.append(row)
    if not [l for l in g["limbs"] if not l["kind"].startswith("small")]:
        rows.append({"engine": eng, "subject": sub, "limb": "(whole rig)", "status": "no IK", "class": "refused"})
json.dump(rows, open(os.path.join(R, "summary.json"), "w"), indent=1)
C = ("works", "off", "wrong guess", "refused")
for e in ("rigify", "arp", "cloudrig", "mixamo", "rigcreator", None):
    s = [r for r in rows if e in (None, r["engine"])]
    print(e or "ALL", len({(r["engine"], r["subject"]) for r in s}), "rigs", len(s), "rows", {c: sum(r["class"] == c for r in s) for c in C})
for r in rows:
    print(r["engine"], r["subject"], r["limb"], r["class"], r["status"], " ".join("%s=%.2f" % (k, r[k]) for k in ("f2i_pct", "f2i_mm", "i2f_pct", "i2f_mm", "btn_mm", "ns_f2i", "ns_i2f") if k in r))
