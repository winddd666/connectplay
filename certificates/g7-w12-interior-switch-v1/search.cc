#include <bits/stdc++.h>
using namespace std;
using u64=uint64_t;
// BDD variables in boundary order 0..65; 6 slots per unfinished line
struct Node{int v,l,h;};
constexpr int CAP=1<<22;
static Node n[CAP];int nn=2;
static int table[CAP*2];
struct Entry{int x,y,z;};
template<int P>struct Cache{
 Entry c[1<<P];
 Entry &find(int a,int b){return c[(u64(a)*11913299131932312349ull+u64(b)*14591022598153791397ull)>>(64-P)];}
};
static Cache<20> memo[3];
int op(int v,int l,int h){
 if(l==h)return l;
 auto k=(u64(v)*9913299131932312349ull+u64(l)*11913299131932312349ull+u64(h)*14591022598153791397ull)>>(64-23);
 while(table[k]){
  int i=table[k];if(n[i].v==v&&n[i].l==l&&n[i].h==h)return i;
  k=(k+1)%size(table);
 }
 if(nn==CAP){cerr<<"OOM\n";exit(2);}
 table[k]=nn;n[nn]={v,l,h};return nn++;
}
int apply(int a,int b,int t){ // and,or,implication test
 if(t==2){
  if(!a||a==b||b==1)return 1;
  if(a==1||!b)return 0;
 }else{
  if(a>b)swap(a,b);
  if(a==b)return a;
  if(!a)return t?b:0;
  if(a==1)return t?1:b;
 }
 Entry &q=memo[t].find(a,b);if(q.x==a&&q.y==b)return q.z;
 int v=min(n[a].v,n[b].v);
 int l=apply(n[a].v==v?n[a].l:a,n[b].v==v?n[b].l:b,t);
 if(t==2&&!l)return 0;
 int h=apply(n[a].v==v?n[a].h:a,n[b].v==v?n[b].h:b,t);
 int z=t==2?h:op(v,l,h);
 q={a,b,z};return z;
}
int shifted[CAP];
int shift6(int r){
 if(r<=1)return r;
 if(shifted[r])return shifted[r];
 assert(n[r].v>=6);
 return shifted[r]=op(n[r].v-6,shift6(n[r].l),shift6(n[r].h));
}
int clause[64];
string letters[81];vector<int> patterns[81];
Cache<18> adv;
int step(int r,int f){
 Entry &q=adv.find(r,f);if(q.x==r&&q.y==f)return q.z;
 int dst=0;
 for(int m:patterns[f]){
  int v=r;
  while(v>1&&n[v].v<6)v=(m>>n[v].v&1)?n[v].h:n[v].l;
  if(v)dst=apply(dst,apply(shift6(v),clause[m>>6],0),1);
 }
 q={r,f,dst};return dst;
}
struct State{int i,r;string s;};
int main(){
 int N,M;cin>>N>>M;
 vector<vector<pair<int,int>>>g(N);
 for(auto &a:g){int z;cin>>z;while(z--){int b,f;cin>>b>>f;a.emplace_back(b,f);}}
 for(int j=0;j<M;j++){int t;cin>>letters[j]>>t;while(t--){int m;cin>>m;patterns[j].push_back(m);}}
 n[0]=n[1]={100,0,0};
 for(int m=0;m<64;m++){
  int p=1;for(int j=5;j>=0;j--)if(m>>j&1)p=op(11*j+5,p,0);clause[m]=p;
 }
 vector<vector<int>>seen(N);
 deque<State>Q;
 int marked=0,processed=0,attempt=0;
 auto insert=[&](int i,int r,const string&s){
  auto &A=seen[i];for(int q:A)if(apply(q,r,2))return;
  for(int j=0;j<A.size();)if(apply(r,A[j],2)){A[j]=A.back();A.pop_back();marked--;}else j++;
  A.push_back(r);marked++;
  Q.push_back({i,r,s});
 };
 insert(0,1,"");
 int prev=-1;
 while(!Q.empty()){
  auto [i,r,s]=Q.front();Q.pop_front();
  if(find(seen[i].begin(),seen[i].end(),r)==seen[i].end())continue;
  if(prev<int(s.size())){prev=s.size();cerr<<prev<<" q="<<Q.size()<<" active="<<marked<<" processed="<<processed<<" nn="<<nn<<" time="<<(double)clock()/CLOCKS_PER_SEC<<"\n";}
  processed++;
  for(auto[j,f]:g[i]){
   int p=step(r,f);string t=s+letters[f][3];attempt++;
   if(!p){cout<<"FAIL "<<t<<"\n";return 0;}
   insert(j,p,t);
  }
 }
 cerr<<"OK nodes="<<nn<<" active="<<marked<<" processed="<<processed<<" transitions="<<attempt<<"\n";
 int count=marked;
 struct Rec{int grammar,bdd;vector<int>succ,src;set<u64>reserve;};
 vector<Rec> records;
 vector<vector<int>> by(N);
 for(int i=0;i<N;i++)for(int r:seen[i]){
  by[i].push_back(records.size());records.push_back({i,r});
 }
 for(int i=0;i<count;i++){
  auto &s=records[i];
  for(auto [j,f]:g[s.grammar]){
   int t=step(s.bdd,f);int k=-1;
   for(auto node:by[j])if(apply(records[node].bdd,t,2)){k=node;break;}
   assert(k!=-1);s.succ.push_back(k);
   records[k].src.push_back(i*100+f);
  }
 }
 u64 LIVE=0;
 for(int j=0;j<=10;j++)for(int u=0;2*u+j<=10;u++)LIVE|=1ull<<(6*j+u);
 auto accept=[&](int r,u64 allowed){
  while(r>1)r=(allowed>>n[r].v&1)?n[r].l:n[r].h;
  return r==1;
 };
 auto trim=[&](int r,u64 p){
  assert(accept(r,p));
  for(int j=60;j>=0;j--)if(p>>j&1){
   u64 q=p^(1ull<<j);if(accept(r,q))p=q;
  }
  return p;
 };
 auto out=[](int m){u64 p=0;
  for(int j=6;j<12;j++)if(m>>j&1)p|=1ull<<(11*j-61);return p;
 };
 deque<pair<int,u64>>want;
 auto add=[&](int i,u64 p){
  if(records[i].reserve.insert(p).second)want.emplace_back(i,p);
 };
 for(int i=0;i<count;i++)add(i,trim(records[i].bdd,LIVE));
 int num=0,worst=0;
 while(!want.empty()){
  auto [j,y]=want.front();want.pop_front();
  num++;worst=max(worst,(int)records[j].reserve.size());
  for(int code:records[j].src){
   int i=code/100,f=code%100;auto &s=records[i];bool hit=false;
   for(int p:patterns[f]){
    if(out(p)&~y)continue;
    u64 x=LIVE&((y<<6)|(63&~p));
    if(!accept(s.bdd,x))continue;
    add(i,trim(s.bdd,x));hit=true;break;
   }
   assert(hit);
  }
 }
 cerr<<"SPARSE records="<<count<<" masks="<<num<<" largest="<<worst<<"\n";
 cout<<count<<"\n";
 for(auto &r:records){
  cout<<r.grammar;
  for(int i:r.succ)cout<<' '<<i;
  cout<<" :";
  for(u64 y:r.reserve)cout<<' '<<hex<<y<<dec;
  cout<<"\n";
 }
}
