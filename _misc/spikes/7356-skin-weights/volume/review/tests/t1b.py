# What it is: ring spread of a turned tube, by rule (#7356 review). Must never: save .blend files.
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_a=sys.argv
src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"t1_width.py")).read(); exec(src[:src.index('print("res rule')])
for rule in("touch","centre"):
    for a in(0,20):
        for q in (.0625,.03125):
            ob,arm,v=two(rot=rz(np.radians(a),np.radians(a/2))); L=max(np.ptp([p.co[:] for p in ob.data.vertices],0)); r,d=solve(ob,arm,resolution=L/q,solid_rule=rule)
            w,m,s=prof(d["raw"],v); print(rule,a,"cube %.3f"%q,"width/R %.2f ring spread %.3f"%(w/.25,s),"nearest",r["points_from_nearest_cube"],"unheated",r["cubes_unheated"],flush=True)
