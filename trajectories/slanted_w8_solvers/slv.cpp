#include <cassert>
#include <bits/stdc++.h>
using namespace std;
using M=uint64_t;
M bit(int i){return 1ull<<i;}
int idx(M m){return __builtin_ctzll(m);}
int pc(M m){return __builtin_popcountll(m);}
#define EACH(i,m) for(M i##_pool=(m),i; i##_pool && (i=i##_pool&-i##_pool); i##_pool-=i)
M edge[64],inc[64];
int n,L,cyc,k;
long long calls,nodes,hits;
struct Entry {M e,b;int8_t result;};
const int SIZE=1<<23;
Entry tab[SIZE];
int order(M a,M e,M b,M moves,int *list){
 int count=0;
 EACH(x,moves){
   int j=idx(x),s=0;
   EACH(z,inc[j]&e){
      M rem=edge[idx(z)]&~b;
      s+=(1<<(7-pc(rem)))*2;
      if(a&rem)s+=2;
   }
   int v=s*64+j, t=count++;
   while(t && list[t-1]<v){list[t]=list[t-1];--t;}
   list[t]=v;
 }
 return count;
}
bool win(M e,M b,int depth=0,int *choice=nullptr){
 calls++;
 if((calls&0xffffff)==0)cerr<<"calls "<<calls<<" nodes "<<nodes<<" hits "<<hits<<" sec "<<(double)clock()/CLOCKS_PER_SEC<<endl;
 M all,multi,pairs;
 for(;;){
    if(!e)return false;
    all=multi=pairs=0;
    EACH(z,e){
       M r=edge[idx(z)]&~b;
       int l=pc(r);
       if(l<=1){if(choice)*choice=idx(r);return true;}
       if(l==2){
          if(r&pairs){if(choice)*choice=idx(r&pairs);return true;}
          pairs|=r;
       }
       multi|=all&r;all|=r;
    }
    M leaves=all^multi;
    if(!leaves)break;
    M del=0;
    EACH(z,e){
       M r=edge[idx(z)]&~b;
       if(pc(r&leaves)>=2)del|=z;
       else if(pc(r)==2 && (r&leaves)){if(choice){*choice=idx(r&multi);return true;}b|=r&multi;del|=z;}
    }
    if(!del)break;
    e^=del;
 }
 M live=0;
 EACH(z,e)live|=edge[idx(z)];
 b&=live;
 M hash=e*0x9e3779b97f4a7c15ull+b*0xd1b54a32d192ed03ull;
 Entry &p=tab[hash>>(64-23)];
 if(p.e==e && p.b==b){hits++;if(choice)*choice=p.result;return p.result>=0;}
 nodes++;
 int bl[64],wl[64];
 int nb=order(0,e,b,multi,bl);
 for(int i=0;i<nb && (!k || i<k);i++){
    M x=bit(bl[i]%64);
    M b1=b|x;
    bool good=true;
    if(x&pairs){
      EACH(z,inc[idx(x)]&e){
        M r=edge[idx(z)]&~b1;
        if(pc(r)==1){good=win(e&~inc[idx(r)],b1,depth+1);break;}
      }
    }else{
      int nw=order(x,e,b1,all^x,wl);
      for(int j=0;j<nw;j++){
         if(!win(e&~inc[wl[j]%64],b1,depth+1)){good=false;break;}
      }
    }
    if(!depth)cerr<<"opener "<<idx(x)<<" win "<<good<<" nodes "<<nodes<<" sec "<<(double)clock()/CLOCKS_PER_SEC<<endl;
    if(good){if(choice)*choice=idx(x);p={e,b,(int8_t)idx(x)};return true;}
 }
 p={e,b,-1};return false;
}
struct Proof{M need,free; int id;};
map<pair<M,M>,Proof> proofs;
int countp;
ostream &out=cout;
Proof prove(M e,M b){
 M live=0;
 EACH(z,e)live|=edge[idx(z)];
 b&=live;
 if(proofs.count({e,b}))return proofs.at({e,b});
 int x=-1;assert(win(e,b,1,&x));
 M move=bit(x);
 EACH(z,inc[x]&e)if((edge[idx(z)]&~b)==move){
    out<<x<<" "<<-1-idx(z)<<"\n";
    return proofs[{e,b}]={edge[idx(z)]^move,move,countp++};
 }
 M b1=b|move,common=live&~b1,need=0,free=move;
 vector<int> next;
 while(common){
   int wl[64];order(move,e,b1,common,wl);
   int y=wl[0]%64;
   Proof child=prove(e&~inc[y],b1);
   assert(!(child.free&bit(y)));
   common&=child.free;
   need|=child.need&~move;
   free|=child.free;
   next.push_back(child.id);
 }
 assert(!(need&free)&&!(need&~b)&&next.size()>=2);
 out<<x;for(int a:next)out<<" "<<a;out<<"\n";
 return proofs[{e,b}]={need,free,countp++};
}

int main(int argc,char **argv){
 L=atoi(argv[1]);cyc=atoi(argv[2]);k=argc>3?atoi(argv[3]):0;assert(L<=8);

 int h=atoi(argv[4]),p=atoi(argv[5]),c=atoi(argv[6]),relax=atoi(argv[7]);
 for(int y=-8;y<L+8;y++)for(auto [r,d,dy,len]:vector<array<int,4>>{
    {0,1,0,h},{h-(relax==1),1,0,8-h+(relax==1)},
    {0,1,-1,p},{p-(relax==2),1,-1,8-p+(relax==2)},
    {0,2,-1,4},{1,2,-1,4},
    {c==2?2:c==4?1:0,3,-1,c==2||c>=3?2:3},
    {c==1?2:c==3?3:c==4?4:1,3,-1,c==0||c==2?3:2}}){
   M target=0;
   for(int j=0;j<len;j++){
      int a=r+j*d,t=y+j*dy+(cyc?a/2:0);
      if(t<0||t>=L){target=0;break;}
      target|=bit(a+8*t);
   }
   if(target){
     assert(n<64);
     edge[n]=target;
     EACH(x,target)inc[idx(x)]|=bit(n);
     n++;
   }
 }
 M e=n==64?~0ull:bit(n)-1;
 cerr<<"edges "<<n<<endl;
 if(win(e,0)){
   Proof root=prove(e,0);
   cerr<<root.id<<" "<<pc(root.free)<<" "<<nodes<<endl;
 }
}
