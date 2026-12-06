import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
rig, ch = load_size("M")
sc=bpy.context.scene; pc=time.perf_counter
for rep in range(3):
    for f in (30,25,15,10,5,20):
        a=pc(); sc.frame_set(f); b=pc()
        print("frame_set", f, round((b-a)*1e3,2), end=" | ")
    print()
for rep in range(2):
    for f in (30,25,15,10,5,20):
        a=pc(); sc.frame_set(f); b=pc(); co,_=read_world_mesh(ch.evaluated_get(bpy.context.evaluated_depsgraph_get())); c=pc()
        print("fs+read", f, round((b-a)*1e3,2), round((c-b)*1e3,2), end=" | ")
    print()
for rep in range(2):
    for f in (30,25,15,10,5,20):
        a=pc(); sc.frame_set(f); b=pc()
        print("frame_set", f, round((b-a)*1e3,2), end=" | ")
    print()
