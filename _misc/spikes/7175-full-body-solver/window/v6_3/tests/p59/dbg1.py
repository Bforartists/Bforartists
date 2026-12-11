import sys; sys.path.insert(0,(__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/tests/p59")); sys.path.insert(0,(__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/scenes"))
import h59, numpy as np, bpy
import tentacle_wall as TW
G=h59.init("tube","x"); E=G["E"]
b=G["R"].bones['t02']; print([a for a in dir(b) if 'select' in a], [a for a in dir(G["R"].pb['t02']) if 'select' in a])
steps=TW.build(G)
c=E.list(); print(c)
sc_=E.scan(); print("clean",sc_["clean"], sorted(sc_["D"])[:5], len(sc_["D"]))
E.refresh_now(force_all=True)
print(h59.counts(), E.last_report)
for f in (15,20,28,40,44):
    h59.at(f); print(f, h59.mm(h59.Pw()[h59.jidx("t12.tip")], E.plants[list(E.plants)[0]]["loc"]))
