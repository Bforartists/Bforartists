import sys, os, json
HERE = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_4/tests/p64"); sys.path.insert(0, HERE); sys.path.insert(0, HERE + "/../p61")
import bpy, rv
G = rv.init("steps", sys.argv[sys.argv.index("--") + 1]); C = G["C"]; PW = G["PW"]
jn = "mixamorig:LeftFoot"
def cl(): C.contacts._cl_key = None; return sorted((c["jn"].split(":")[-1], c["kind"], c["a"], c["b"]) for c in C.contacts.read() if c["kind"] in ("loc", "rot"))
for what in ("PIN_LOC", "PIN_ROT", "LOCK_STOP", "END_CONTACT"):
    rv.at(4); rv.autokey(False); bpy.ops.ed.undo_push(message="base"); s0 = (cl(), json.dumps(sorted(C.pins))); 
    bpy.ops.puppet.pie_action(what=what, joint=jn); s1 = (cl(), json.dumps(sorted(C.pins)))
    seq = []
    for i in range(3):
        try: bpy.ops.ed.undo()
        except Exception as ex: seq.append('NOUNDO'); break
        PW._after_undo(); s = (cl(), json.dumps(sorted(C.pins))); seq.append(s == s0)
    print("UND", what, "changed", s1 != s0, "after undo 1,2,3 equals base:", seq, "contacts now", cl()[:1])
    for i in range(3): 
        try: bpy.ops.ed.redo()
        except Exception as e: pass
