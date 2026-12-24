import difflib,os,sys
a,b,o=sys.argv[1:4]; out=[]
for f in sorted(os.listdir(b)):
    if not f.endswith(".py"): continue
    x,y=(open(os.path.join(d,f),encoding="utf-8",newline="").read().splitlines(keepends=True) for d in (a,b))
    out+=list(difflib.unified_diff(x,y,"bfa_rigging/"+f,"bfa_rigging/"+f))
open(o,"w",encoding="utf-8",newline="").write("".join(l if l.endswith("\n") else l+"\n\\ No newline at end of file\n" for l in out))
