// Exhaustive perfect matching of the unused labels for each fixed safe core embedding.
#include <algorithm>
#include <array>
#include <bit>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>
using Bits = std::array<uint64_t,4>;
struct Search {
  unsigned size=0, core_size=0;
  std::vector<uint32_t> lines, targets;
  std::array<std::array<Bits,24>,24> pair_bits{};
  std::vector<std::pair<unsigned,unsigned>> pairs, best_pairs;
  uint64_t evaluations=0;
  int best=-1;
  bool expired=false;
  std::chrono::steady_clock::time_point deadline;
  static Bits join(Bits a,const Bits& b) { for(unsigned i=0;i<4;++i)a[i]|=b[i];return a; }
  static int count(const Bits& a) {int n=0;for(auto x:a)n+=std::popcount(x);return n;}
  void visit(uint32_t remaining, const Bits& covered) {
    if(expired)return;
    if(remaining==0) {
      ++evaluations;
      int value=count(covered);
      if(value>best){best=value;best_pairs=pairs;}
      if((evaluations&4095)==0 && std::chrono::steady_clock::now()>=deadline)expired=true;
      return;
    }
    unsigned a=std::countr_zero(remaining);
    uint32_t others=remaining & ~(uint32_t(1)<<a);
    for(uint32_t choices=others;choices;choices&=choices-1) {
      unsigned b=std::countr_zero(choices);
      pairs.emplace_back(a,b);
      visit(others & ~(uint32_t(1)<<b),join(covered,pair_bits[a][b]));
      pairs.pop_back();
      if(expired)return;
    }
  }
};
int main(int argc,char**argv) {
 try {
  if(argc!=2)throw std::runtime_error("SECONDS required");
  double seconds=std::stod(argv[1]); if(!(seconds>0 && seconds<=300))throw std::runtime_error("bounded seconds required");
  Search s;std::string schema;unsigned line_count,target_count,embedding_count;
  if(!(std::cin>>schema>>s.size>>line_count>>s.core_size>>target_count>>embedding_count) || schema!="CORE_MATCH_V1"
    || s.size>24 || s.size<2 || s.size%2 || s.core_size>s.size || s.core_size%2
    || line_count>256 || embedding_count==0 || embedding_count>10000)throw std::runtime_error("invalid header");
  uint32_t full=(uint32_t(1)<<s.size)-1;
  for(unsigned i=0;i<line_count;++i){uint32_t m;if(!(std::cin>>m)||m==0||(m&~full))throw std::runtime_error("bad real line");s.lines.push_back(m);}
  for(unsigned i=0;i<target_count;++i){uint32_t m;if(!(std::cin>>m)||m==0||(m>>s.core_size))throw std::runtime_error("bad core target");s.targets.push_back(m);}
  std::vector<std::vector<unsigned>> embeddings;
  for(unsigned i=0;i<embedding_count;++i){std::vector<unsigned> p;uint32_t seen=0;
   for(unsigned j=0;j<s.core_size;++j){unsigned x;if(!(std::cin>>x)||x>=s.size||(seen&(uint32_t(1)<<x)))throw std::runtime_error("bad embedding");seen|=uint32_t(1)<<x;p.push_back(x);}embeddings.push_back(p);}
  std::string trailing;if(std::cin>>trailing)throw std::runtime_error("trailing input");
  for(unsigned a=0;a<s.size;++a)for(unsigned b=a+1;b<s.size;++b) {
   uint32_t pair=(uint32_t(1)<<a)|(uint32_t(1)<<b);
   for(unsigned l=0;l<line_count;++l)if((s.lines[l]&pair)==pair)s.pair_bits[a][b][l/64]|=uint64_t(1)<<(l%64);
  }
  s.deadline=std::chrono::steady_clock::now()+std::chrono::duration_cast<std::chrono::steady_clock::duration>(std::chrono::duration<double>(seconds));
  uint64_t total=0;unsigned completed=0;int global_best=-1;unsigned best_embedding=0;
  for(unsigned e=0;e<embedding_count;++e) {
   if(std::chrono::steady_clock::now()>=s.deadline){s.expired=true;break;}
   const auto& mapping=embeddings[e];uint32_t used=0;for(auto x:mapping)used|=uint32_t(1)<<x;
   Bits core{};
   for(auto target:s.targets){uint32_t mapped=0;for(unsigned i=0;i<s.core_size;++i)if(target&(uint32_t(1)<<i))mapped|=uint32_t(1)<<mapping[i];
    for(unsigned l=0;l<line_count;++l)if((s.lines[l]&mapped)==mapped)core[l/64]|=uint64_t(1)<<(l%64);}
   s.best=-1;s.evaluations=0;s.best_pairs.clear();s.visit(full & ~used,core);total+=s.evaluations;
   if(s.best>global_best){global_best=s.best;best_embedding=e;}
   std::cout<<"{\"event\":\"embedding\",\"index\":"<<e<<",\"complete\":"<<(s.expired?"false":"true")<<",\"evaluations\":"<<s.evaluations<<",\"raw\":"<<s.best<<",\"pairs\":[";
   for(unsigned i=0;i<s.best_pairs.size();++i){if(i)std::cout<<',';std::cout<<'['<<s.best_pairs[i].first<<','<<s.best_pairs[i].second<<']';}
   std::cout<<"]}\n";
   if(s.expired)break;
   ++completed;
  }
  std::cout<<"{\"event\":\"finished\",\"complete\":"<<(!s.expired&&completed==embedding_count?"true":"false")<<",\"completed_embeddings\":"<<completed<<",\"evaluations\":"<<total<<",\"best_raw\":"<<global_best<<",\"best_embedding\":"<<best_embedding<<"}\n";
  return 0;
 }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 2;}
}
