"""contact sheets of the screenshots (plain image arrays, headless)"""
import bpy, sys, os, numpy as np
H=os.path.dirname(os.path.abspath(__file__)); a=sys.argv[sys.argv.index("--")+1:]
D=os.path.join(os.path.dirname(H),"screens",a[0]); names=a[3:]; cols=int(a[2]); cells=[]
crop=None
for n in names:
    im=bpy.data.images.load(os.path.join(D,n+".png")); w,h=im.size; x=np.array(im.pixels[:],np.float32).reshape(h,w,4); cells.append(x[:, int(w*.12):int(w*.88)]); bpy.data.images.remove(im)
h,w=min(c.shape[0] for c in cells),min(c.shape[1] for c in cells); cells=[c[:h,:w] for c in cells]
rows=-(-len(cells)//cols); S=np.zeros((rows*h,cols*w,4),np.float32); S[...,3]=1
for i,c in enumerate(cells):
    r,k=divmod(i,cols); S[(rows-1-r)*h:(rows-r)*h,k*w:(k+1)*w]=c
f=2; S=S[:S.shape[0]//f*f,:S.shape[1]//f*f].reshape(S.shape[0]//f,f,S.shape[1]//f,f,4).mean((1,3))
o=bpy.data.images.new("s",S.shape[1],S.shape[0]); o.pixels.foreach_set(S.ravel().astype(np.float32)); o.filepath_raw=os.path.join(D,a[1]+".png"); o.file_format='PNG'; o.save(); print(S.shape)
