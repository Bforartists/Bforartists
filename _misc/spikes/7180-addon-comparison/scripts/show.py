import json,sys
r=json.load(open(sys.argv[1]));r.pop('tracks',0);r.pop('tracks_saved_session',0)
print(json.dumps(r,indent=1)[:int(sys.argv[2]) if len(sys.argv)>2 else 6000])
