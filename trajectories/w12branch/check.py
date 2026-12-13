import re
from pathlib import Path
from tools.replay_w12 import TRUE,bits
from tools.audit_slanted_strip import verify
from collections import Counter
import subprocess,sys
base=Path('/tmp/w12branch')
def pair(x):
 t,r=divmod(x,12)
 if r in (4,5):return 12*((t-1)%3)+r+2
 if r in (6,7):return 12*((t+1)%3)+r-2
log=Path('/tmp/w12_cyc3/cyc3_mt64.log').read_text()
D={}
for a,w,b,v in re.findall(r'\[r=(\d+) w0=(\d+)\] b2=(\d+) WHITE\(w2=(\d+)\)',log):
 a,w,b,v=map(int,(a,w,b,v))
 if a in [4,5] and pair(b)!=None:
  D[a,b]=[w,v]
print('second',sorted(D.items()))
for a in (4,5):
 print(a,Counter(int(v)%12 for u,v in re.findall(r'\[r='+str(a)+r' w0=\d+\] b2=(\d+) WHITE\(w2=(\d+)\)',log)))
cases={}
for (a,b),(w,v) in sorted(D.items()):
 p=pair(b)
 if v==p:continue
 key=f'b{a}_{b}'
 es=[e&~(1<<a|1<<b) for e in TRUE if not e&(1<<w|1<<p)]
 cases[key]=es
def check(k,n):
 data=''
 for key,es in cases.items():
  if (base/key).exists(): continue
  data+=f'{key} -1 -1 {k} {n} 64 1 {len(es)}\n'+''.join(str(e.bit_count())+' '+' '.join(map(str,bits(e)))+'\n' for e in es)
 r=subprocess.run([base/'solver'],input=data,text=True,capture_output=True)
 for s in re.split('(?=^b[45]_)',r.stdout,flags=re.M):
  if not s:continue
  hdr,*lines=s.splitlines();key=hdr.split()[0];print(hdr,flush=True)
  if ' BLACK ' in hdr:
   rows=[list(map(int,line.split()[1:])) for line in lines]
   print(verify(cases[key],rows));(base/key).write_text(s)
 if r.stderr:print(r.stderr)
for k,n in [(3,250000),(5,500000),(0,10000000)]:check(k,n)
