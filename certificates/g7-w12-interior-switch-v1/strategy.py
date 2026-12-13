"""Produce actual infinite-tail pairings, and checked switch/attack trajectories.

Run: python3 -B strategy.py
Import: Pairing(word, x0), .reply((x,y)), .rule(i), .audit().
A word describes a *finite* central vertical-mate prefix; x0 is its first x.
"""
from model import ALPHABET, alert, occupied, vertical, mate, line_windows, point, r
from verify import records, lift, G
from attacks import T
from functools import lru_cache
from pathlib import Path
import json

@lru_cache(None)
def cert():return records()

def jump(rec,i,c):
    q,targets,_=rec[i]
    (j,)=tuple(t for (h,f),t in zip(G[q],targets,strict=True) if f[-1]==c)
    return j

def dot_cycle(rec,i):
    nodes=[];seen={}
    while i not in seen:
        seen[i]=len(nodes);nodes.append(i);i=jump(rec,i,'.')
    p=seen[i]
    return nodes[:p],nodes[p:]

def rewind(rec,nodes,w,y):
    rules=[]
    for i,c in zip(reversed(nodes),reversed(w),strict=True):
        y,pairs=lift(rec,i,c,y);rules.append(pairs)
    return y,tuple(reversed(rules))

def tail(rec,cycle,y):
    # Go backwards through the same all-dot cycle until a mask repeats.
    blocks=[];seen={}
    while y not in seen:
        seen[y]=len(blocks)
        y,p=rewind(rec,cycle,'.'*len(cycle),y)
        blocks.append(p)
    def join(v):return tuple(q for b in reversed(v) for q in b)
    return y,join(blocks[seen[y]:]),join(blocks[:seen[y]])

def prefix(word,x0=0):
    B={vertical(x0+j,c)for j,c in enumerate(word)if c!='.'}
    W={mate(q)for q in B}
    return B,W

class Pairing:
    def __init__(self,word,x0=0):
        if any(z not in ALPHABET for z in word):raise ValueError('alphabet: 01.')
        if alert(word):raise ValueError('Black alert; switch BEFORE the last vertical reply')
        self.B,self.W=prefix(word,x0)
        rec=cert()
        _,lc=dot_cycle(rec,0)
        i=lc[0];middle=[]
        for c in word:
            middle.append(i);i=jump(rec,i,c)
        pre,rc=dot_cycle(rec,i)
        middle+=pre
        y,self.right,_=tail(rec,rc,rec[rc[0]][2][0])
        y,p=rewind(rec,middle,word+'.'*len(pre),y)
        _,self.left,transient=tail(rec,lc,y)
        self.middle=transient+p
        self.i0=x0-3-len(transient)
        self.i1=self.i0+len(self.middle)
    def rule(self,i):
        if i<self.i0:return self.left[(i-self.i0)%len(self.left)]
        if i>=self.i1:return self.right[(i-self.i1)%len(self.right)]
        return self.middle[i-self.i0]
    def reply(self,p):
        x,y=p
        if not 0<=r(p)<12:return None
        partners=[]
        for i in [2*y+4,2*(x-y)-7]:
            for u,v in self.rule(i):
                a,b=point(i,u),point(i,v)
                if p==a:partners.append(b)
                if p==b:partners.append(a)
        assert len(partners)<=1
        return partners[0] if partners else None
    def audit(self):
        # Recheck every real window in the finite transition and two whole
        # periods of each tail. Each physical contact has offset <=11.
        n=0
        for i in range(self.i0-12-2*len(self.left),self.i1+12+2*len(self.right)):
            P=[{point(i,u),point(i,v)}for u,v in self.rule(i)]
            for pair in P:
                a,b=pair
                assert pair.isdisjoint(self.B|self.W)
                assert self.reply(a)==b and self.reply(b)==a
            assert all(w&self.W or any(p<=w for p in P) for w in line_windows(i))
            n+=6
        return n

def first_alarm(word):
    # Decompose a matched substring into the physical tiles in attacks.py.
    # L begins with the supplied 0, or with a dotted shared handoff.
    @lru_cache(None)
    def parse(x,phase,first):
        if x>=len(word):return None
        for ti,(a,b,s,_,_) in enumerate(T):
            if a!=phase or x+len(s)>len(word):continue
            z=s if first or a=='C' else '.'+s[1:]
            if not all(t=='?' or t==word[x+j] for j,t in enumerate(z)):continue
            xp=x+len(z)
            if b=='L' and xp<len(word) and word[xp]=='0':return ((x,ti),)
            v=parse(xp,b,False)
            if v:return ((x,ti),)+v
        return None
    for x,c in enumerate(word):
        if c=='0':
            t=parse(x,'L',True)
            if t:return t
    return None

def forced_trajectory(word,x0=0):
    tiles=first_alarm(word)
    assert bool(tiles)==alert(word)
    if not tiles:return []
    B,W=prefix(word,x0)
    rows=[];danger=set()
    def move(p):
        assert p not in B|W|danger
        B.add(p);rows.append({'black':p,'threats':[]})
    def add(a,role):
        i,t,s1,s2=role
        windows=line_windows(a+i)
        m=point(a+i,t)
        e1,e2=windows[s1],windows[s2]
        assert m in e1&e2 and not (e1|e2)&W
        q,=e1-B-{m};r0,=e2-B-{m}
        S={m,q,r0}
        assert len(S)==3 and not S&(B|W|danger)
        danger.update(S)
        rows[-1]['threats'].append({'relay':m,'wins':(q,r0)})
    for j,(x,ti) in enumerate(tiles):
        a=x0+x
        entry,exit,text,actions,last=T[ti]
        for (i,u),role in actions:
            move(point(a+i,u));add(a,role)
        if last is not None:
            if j+1<len(tiles):move(point(a+len(text),4))
            add(a,last)
    assert all(len(e['threats'])==1 for e in rows[:-1]) and len(rows[-1]['threats'])==2
    return rows

def experiments():
    examples=[];windows=0
    # All four missing-center choices and any of the eleven prior last moves.
    for c in range(4):
        word='0110.'+'0110'[:c]+'.'+'0110'[c+1:]+'.0110'
        for x0 in [-1,0]:
            for j,z in enumerate(word):
                if z=='.':continue
                prior=word[:j]+'.'+word[j+1:]
                plan=Pairing(prior,x0)
                windows+=plan.audit()
                q=vertical(x0+j,z);a=plan.reply(q)
                assert a is not None and a!=mate(q) and a not in plan.B|plan.W
                examples.append((word,x0,j,q,a))
    print('B11 switches (two parities):',len(examples),'real windows checked:',windows)
    # A family of unbounded minimum-alarm-factor length.
    for m in range(16):
        w='0110'+'.0.10'*m+'.0110'
        assert alert(w) and not alert(w[1:]) and not alert(w[:-1])
        assert len(forced_trajectory(w))==m+1
    # Actual B11 example in H0, D3, D8, missing r4. B11 is H0.r7.
    w='0110..110.0110';x0=-1
    prior=w[:8]+'.'+w[9:]
    P=Pairing(prior,x0)
    b=(7,0);a=P.reply(b)
    assert a and b in prefix(w,x0)[0]-P.B
    data={'word':w,'origin':x0,'prefix':[(q,mate(q))for q in sorted(P.B)],
          'lastBlack':b,'wrongVertical':mate(b),
          'attackIfVertical':forced_trajectory(w,x0),
          'correctSwitch':a,'afterSwitch':{
           'firstMiddleLine':P.i0,'endMiddleLineExclusive':P.i1,
           'leftPeriodic':P.left,'middle':P.middle,'rightPeriodic':P.right}}
    print('B11 example:',b,'vertical:',mate(b),'valid switch:',a)
    print('then B attacks:',data['attackIfVertical'])
    return data

if __name__=='__main__':
    if not __debug__: raise SystemExit('run without -O')
    data=experiments()
    path=Path(__file__).with_name('trajectory.json')
    if path.exists():assert json.loads(path.read_text())==json.loads(json.dumps(data))
    else:path.write_text(json.dumps(data,indent=2)+'\n')
