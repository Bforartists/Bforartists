import json,sys
d=json.load(open(sys.argv[1]))
for w in d['writeback']:
    if w['with_mesh'] and w['mode']=='fk': print(w['drag'], w['err_mm']['worst_joint_vs_solver']['max'], w['per_joint_max_mm'])
print(d['score']['joints_guessed_without_help'], [ (c['joint'],c['what']) for c in d['score']['corrections']])
