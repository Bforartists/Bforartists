import sys; sys.path.insert(0,'.')
import rank, lab, itertools
names=[k for t,k in lab.RIGS]
def ev(order):
    return [rank.score(t,k,rank.lex(order))[0] for t,k in lab.RIGS]
# add reversed features
for t,k in lab.RIGS: pass
base={"V2":rank.ORD_V2.split(","),"V0":rank.ORD_V0.split(",")}
res=[]
for bn,b in base.items():
    for feat in ("gate","onchain","ndef","vis"):
        for pos in range(len(b)+1):
            o=b[:pos]+[feat]+b[pos:]
            a=ev(",".join(o)); res.append((sum(a),a,bn,feat,pos))
res.sort(key=lambda x:-x[0])
print("rigs",names)
for r in res[:25]: print(r[0],r[1],r[2],r[3],"pos",r[4], "dev",sum(r[1][:3]),"held",sum(r[1][3:]),"rain",r[1][8])
print("... worst")
base_scores={bn:ev(",".join(b)) for bn,b in base.items()}
print(base_scores)
