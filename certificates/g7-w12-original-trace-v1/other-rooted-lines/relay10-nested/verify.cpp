// Exact local Maker--Breaker checker. A cache collision only evicts a result.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
using U = std::uint64_t;
constexpr int N = 40, T = 40;
constexpr U one = 1;
inline U first(U x) { return x & -x; }
inline int index(U x) { return __builtin_ctzll(x); }
inline int size(U x) { return __builtin_popcountll(x); }
U goal[T]{}, through[N]{};
struct Entry { U live=0, black=0; bool value=false; };
constexpr unsigned cap = 1 << 21;
Entry cache[cap];
U visited=0, black_branches=0, shortcuts=0;

// Between Black moves: live goals are exactly those not already hit by White.
// All vertices in these goals not in Black are still free.
bool defend(U live,U black) {
    if (!live) return true;
    U cells=0;
    for (U a=live;a;a&=a-1) cells |= goal[index(a)];
    black &= cells;
    U h = live*0x9e3779b97f4a7c15ULL + black*0xa0761d6478bd642fULL;
    Entry& e=cache[(h^(h>>32))&(cap-1)];
    if (e.live==live && e.black==black) return e.value;
    auto save=[&](bool answer) { e={live,black,answer};return answer; };
    ++visited;

    std::array<int,N> score{};
    int total=0;
    for (U a=live;a;a&=a-1) {
        U free=goal[index(a)]&~black;
        if (size(free)<2) return save(false);
        int w=128>>size(free); // all sets have size at most seven
        total+=w;
        for (U z=free;z;z&=z-1) score[index(z)]+=w;
    }
    U free=cells&~black;
    for (U xs=free;xs;xs&=xs-1) {
        int x=index(xs);
        ++black_branches;
        if (total+score[x]<128) {++shortcuts;continue;}
        U next=black|first(xs);
        U must=0;
        auto order=score;
        for (U a=live&through[x];a;a&=a-1) {
            U r=goal[index(a)]&~next;
            if (size(r)==1) must|=r;
            int delta=128>>(size(r)+1);
            for (U z=r;z;z&=z-1) order[index(z)]+=delta;
        }
        if (size(must)>1) return save(false);
        U choices=must?must:(free&~next);
        bool ok=false;
        while (choices) {
            int y=index(choices);
            for (U z=choices;z;z&=z-1)
                if (order[index(z)]>order[y]) y=index(z);
            if (defend(live & ~through[y],next)) {ok=true;break;}
            choices^=one<<y;
        }
        if (!ok) return save(false);
    }
    return save(true);
}
int main() {
    U s; int t=0;
    while (std::cin>>s) {
        if (!s || s>>N || size(s)>7 || t>=T) return 2;
        goal[t]=s;
        for (U v=s;v;v&=v-1) through[index(v)] |= one<<t;
        ++t;
    }
    if (!std::cin.eof() || !t) return 2;
    bool result=defend((one<<t)-1,0);
    std::cout<<(result?"WHITE":"BLACK")<<" evaluated "<<visited
        <<" Black choices "<<black_branches<<" potential exits "<<shortcuts<<std::endl;
    return result?0:1;
}
