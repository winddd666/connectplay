import os,subprocess as sp,sys,itertools,concurrent.futures,time
def variants():
 for relax in range(3):
  for h,p,c in itertools.product(range(2,7+(relax==1)),range(2,7+(relax==2)),range(5 if not relax else 3)):
   if c>=3 or relax or c<3:
    yield h,p,c,relax
def run(v):
 name='/tmp/svar/'+''.join(map(str,v))
 if os.path.exists(name):return
 for line in sys.argv[1:]:
  l,shift,k,t=map(int,line.split(','))
  try:
   cmd=[l,shift,k,*v]
   r=sp.run(['/tmp/slv',*map(str,cmd)],capture_output=True,timeout=t)
   if r.returncode: print('error',cmd,r.stderr[-300:]);continue
   if r.stdout:
    open(name,'wb').write((' '.join(map(str,cmd))+'\n').encode()+r.stdout)
    return
  except sp.TimeoutExpired:pass
 print('left',v,flush=True)
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(5) as pool:
  list(pool.map(run,variants()))
