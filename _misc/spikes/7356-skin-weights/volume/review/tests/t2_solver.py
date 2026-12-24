# What it is: the method's system rebuilt from scratch out of the solid cubes, for a direct solve outside (#7356 review).
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *
characters.SUBJECT=ARGS[0]
meshes,arm=characters.load(); r,d=solve(meshes,arm,keep="field",resolution=int(ARGS[1]))
np.savez(os.path.join(HERE,"..","tmp","sys.npz"),solid=d["solid"],field=d["field"],src=np.concatenate(d["sources"]),n=[len(s) for s in d["sources"]],w=d["weights"],raw=d["raw"])
print(r["message"],r["cube_sum_error_max"],r["cube_value_range"],"iterations",r["iterations_max"],"shared",r["cubes_shared_by_bones"],"weights sum error",abs(d["weights"].sum(1)-1).max(),d["weights"].min(),d["weights"].max(),"stage",r["stage_seconds"])
