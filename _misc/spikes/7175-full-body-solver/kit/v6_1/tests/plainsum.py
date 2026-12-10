import json,glob,sys
for lb in sys.argv[1:]:
    for f in glob.glob((__import__("os").environ.get("PUPPET_WORK", ".") + '/kit/v6_1/results/%s/r_plain*.json')%lb):
        d=json.load(open(f)); out=[]
        for t in d.get('tasks',[]):
            for dr in t['drags']: out.append((t['task'].split()[0]+t['route'],dr['drag'],dr['miss_release_mm'],dr['pops_in_reach']))
        print(lb,'tasks',[(a,b,round(c,1),e) for a,b,c,e in out if a[:3] in('T16','T03')])
        print(lb,'carry',[(c['case'].split()[0],c['miss'],c['pops_in_reach'],c['slip_max']) for c in d.get('carry',[])])
