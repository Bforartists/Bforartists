# What it is: direct sparse solve of the same balance, assembled independently (#7356 review). System Python with scipy.
import numpy as np, scipy.sparse as sp, os
from scipy.sparse.linalg import splu
from scipy.sparse.csgraph import connected_components
d=np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","tmp","sys.npz")); S=d["solid"]; N=int(S.sum()); ix=-np.ones(S.shape,int); ix[S]=np.arange(N)
I,J=[],[]
for a in range(3):
    A=np.moveaxis(ix,a,0); p,q=A[:-1].ravel(),A[1:].ravel(); k=(p>=0)&(q>=0); I.append(p[k]);J.append(q[k])
I,J=np.concatenate(I),np.concatenate(J); W=sp.csr_matrix((np.ones(2*len(I)),(np.r_[I,J],np.r_[J,I])),(N,N)); L=sp.diags(np.asarray(W.sum(1)).ravel())-W
n=d["n"]; V=np.zeros((N,len(n))); V[d["src"],np.repeat(np.arange(len(n)),n)]=1; fx=V.any(1); V[fx]/=V[fx].sum(1,keepdims=True)
c,l=connected_components(W); hot=np.isin(l,np.unique(l[fx])); F=hot&~fx; L=L.tocsr()
X=V.copy(); X[F]=splu(L[F][:,F].tocsc()).solve(-(L[F][:,fx]@V[fx])); e=np.abs(X-d["field"])[hot]
print("unknowns",F.sum(),"components",c,"unheated",(~hot).sum(),"direct: sum error %.1e range %.1e..%.6f"%(abs(X[hot].sum(1)-1).max(),X.min(),X.max()),"| method against direct: max %.5f mean %.6f"%(e.max(),e.mean()))
