import json,glob,sys
for lb in sys.argv[1:]:
    for f in sorted(glob.glob((__import__("os").environ.get("PUPPET_WORK", ".") + '/kit/v6_1/results/%s/r_*.json')%lb)):
        d=json.load(open(f))
        for r in d.get('fade',[]):
            print(lb,f.split('r_')[-1][:8],r['where'][:3],r['joint'],r['kind'],r['variant'],'release_jump',r.get('release_jump_mm'),'maxframe',r['max_frame_mm'],'miss',r.get('miss_release'))
