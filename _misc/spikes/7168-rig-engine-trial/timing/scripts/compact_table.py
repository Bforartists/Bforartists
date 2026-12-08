import json, sys
sys.argv=["x"]
exec(open("scripts/analyze.py").read().split("def main():")[0])
R = json.load(open("results.json"))["rows"]
L=["| Row | Bones / cns / drv | Hops | Steps | IK frame ms [min-max] | x plain | IK drag ms [min-max] | x plain | FK frame ms | x plain | FK drag ms | x plain | Arms |","|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
def c(v,k,fmt="%.3f"):
    s=v[k]; return fmt%s["median"]+" [%s-%s]"%(fmt%s["min"],fmt%s["max"])
def x(v,k):
    s=v[k]; return "%.2f"%s["median"]
for rid in ORDER:
    r=R[rid]; f=F[rid]; i=r["variants"]["ik"]; k=r["variants"]["fk"]
    L.append("| %s | %d / %d / %d | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |"%(f["label"],f["bones"],f["cns"],f["drv"],f["hops"],f["dg"] if f["dg"] is not None else "n/a",
      c(i,"frame_step_all_bones_keyed_ms"),x(i,"ratio_to_plain_chain_same_bones_frame_step"),c(i,"full_reevaluation_ms"),x(i,"ratio_to_plain_chain_same_bones_full_reevaluation"),
      "%.3f"%k["frame_step_all_bones_keyed_ms"]["median"],x(k,"ratio_to_plain_chain_same_bones_frame_step"),"%.3f"%k["full_reevaluation_ms"]["median"],x(k,"ratio_to_plain_chain_same_bones_full_reevaluation"),f.get("arms","-")))
open("results_compact.md","w").write("\n".join(L)); print("\n".join(L))
