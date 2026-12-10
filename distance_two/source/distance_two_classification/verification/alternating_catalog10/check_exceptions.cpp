#include "all_points.hpp"
#include <array>
#include <iostream>

int main() {
    using namespace bcf10::inv;
    U64 id, lo, hi;
    while (std::cin >> id >> lo >> hi) {
        Form form{lo, hi};
        Graph graph;
        DiagWork work;
        if (reduce_to_natural(form)!=10) return 2;
        build_graph(graph,form,10);
        if (diag_hash<4>(graph,work)!=TWINS_M4) return 3;
        std::vector<U16> low;
        U16 basis[10]{};
        int rank=0;
        for (int i=0;i<1023;++i) {
            if (gf2_rank_k(graph.B[i].data(),10,10)!=4) continue;
            low.push_back(i+1);
            if (add_to_basis(i+1,basis)) ++rank;
        }
        if (low.size()!=31 || rank!=5) return 4;
        std::cout << id;
        for (int point=1;point<=31;++point)
            std::cout << ' ' << twins_hash(graph,point);
        std::cout << '\n';
    }
}
