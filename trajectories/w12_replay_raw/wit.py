from reduce import *
counts=Counter(); ex={};both=Counter();witness=[]
def walk(i,b=0,w=0,path=(),choices=()):
 x,*kids=rows[i]
 b|=1<<x;path+= (x,)
 if kids[0]<0:
  j=-kids[0]-1
  if j not in longs:return
  d=any(t&b==t for t in T)
  h=any(e&b==e for a,e in enumerate(E) if a%13==1)
  u=any(e&b==e for a,e in enumerate(E) if a%13==4)
  if not d:both[h,u]+=1
  threats=set(t&~b for t in T if not t&w and (t&~b).bit_count()==1)
  locked=all(e&w for e in longs[j])
  tp='real' if d else 'fork' if len(threats)>=2 else 'must reply' if threats else 'quiet'
  counts[tp,locked]+=1
  key=(tp,locked,j%13)
  if key not in ex or (max(choices),len(path)) < (max(ex[key][1]),len(ex[key][0])):ex[key]=(path,choices,j)
  return
 # unique first-compatible continuation for each white move; find canonical response
 opts=full&~b&~w
 for k in kids:
  valid=opts&~F[k]
  if not valid: print('inconsistent');raise ValueError()
  y=next(bits(valid))
  walk(k,b,w|1<<y,path+(y,),choices+(sum(not (F[z]>>y&1) for z in kids),))
  opts&=F[k]
 assert not opts
walk(len(rows)-1)
print(counts,both,ex)
