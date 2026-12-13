from tools.audit_w12_pairs import *
for p in Path('/tmp/w12branch').glob('proof*.out'):
 for item in re.split(r'(?m)(?=^\d+ \d+ (?:BLACK|WHITE))',p.read_text())[1:]:
  header,*lines=item.splitlines()
  b,w,label,*_=header.split()
  if label!='BLACK':continue
  rows=[list(map(int,line.split()[1:])) for line in lines]
  es=[0 if e&int(w) else e&~int(b) for e in TRUE]
  plan=verify(es,rows)
  print(header,len(rows),plan.depth)
  (BASE/f'pair-{b}.json.gz').write_bytes(gzip.compress(json.dumps(rows,separators=(',',':')).encode(),mtime=0))
