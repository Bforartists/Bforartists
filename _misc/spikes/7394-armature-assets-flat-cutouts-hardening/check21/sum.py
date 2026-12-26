import json,collections,sys
R=json.load(open(sys.argv[1]))
g=collections.OrderedDict()
for r in R:
    k=(r['case'],r['kind'],r['on'][:-2] if r['case']!='lanky' else r['on'],r['result'],str(r.get('good')),str(r.get('slots'))[:200],str(sorted(r.get('missing',[]))),str(r.get('clicks'))[:90])
    g.setdefault(k,[]).append(r)
for k,v in g.items():
    if k[4]=='True': continue
    print(k[0],k[1],'on',k[2],len(v),k[3],k[5],'| err',v[0].get('err'),v[0].get('reason'),'| clicks',k[7],v[0].get('worst2'))
