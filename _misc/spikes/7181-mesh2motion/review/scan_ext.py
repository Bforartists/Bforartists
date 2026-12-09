import struct,json,glob,collections,os,sys
os.chdir(sys.argv[1])
c=collections.Counter(); ex=collections.Counter()
for f in glob.glob('**/*.glb',recursive=True):
  f2=f.replace(os.sep,'/')
  b=open(f,'rb').read(); l=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+l])
  kind='anim' if '/animations/' in f2 else ('prop' if f2.startswith('props') else 'model/skel/var')
  m='EXT_meshopt_compression' in j.get('extensionsUsed',[])
  c[(kind,m)]+=1
  for e in j.get('extensionsUsed',[]): ex[(kind,e)]+=1
print(c); print(ex)
