// Trace the reviewed physical code automorphisms in the input's own logical basis.
#define main reviewed_descent_program
#include "../../baseline/selfdual_descent/worker.cpp"
#undef main
#include "parent_normal_orbits.hpp"
#include "fourword_selector.hpp"
#include <fstream>

int main(int argc,char** argv) {
    try {
        if (argc!=2 && argc!=3) throw std::runtime_error("expected physical length");
        const unsigned n=std::stoul(argv[1]);
        if (n<26 || n>30 || n%2) throw std::runtime_error("unexpected length");
        const Mask unit=(Mask{1}<<n)-1;
        const auto space=label_space(n,{unit});
        Basis ambient=space.stabilizer_basis;
        ambient.insert(ambient.end(),space.quotient_basis.begin(),space.quotient_basis.end());
        std::string line;
        while (std::getline(std::cin,line)) {
            std::istringstream in(line);
            Basis physical(11),ordered;
            std::array<std::uint32_t,11> raw{};
            for (unsigned i=0;i<11;++i) {
                if (!(in>>physical[i]) || physical[i]>unit) throw std::runtime_error("invalid row");
                raw[i]=physical[i];
                auto v=d2_layers::coordinates_in_basis(physical[i],ambient);
                if (!v) throw std::runtime_error("outside ambient");
                ordered.push_back(*v>>1);
            }
            const auto canonical=d2_layers::canonicalize_marked_code(space,utsp::rref_basis(ordered));
            const auto dual=pullbacks(ordered,canonical);
            auto representatives=d2_layers::vector_orbit_representatives(11,dual);
            const ParentNormalOrbits subgroup(raw,n);
            unsigned local_reps=0;
            for (unsigned i=1;i<2048;++i) local_reps+=subgroup.represents(i);
            if (argc==3) {
                if (std::string(argv[2])!="compare") throw std::runtime_error("unknown output mode");
                std::array<unsigned,32> columns{};
                std::array<bool,2048> forbidden{};
                for (unsigned j=0;j<n;++j) {
                    for (unsigned i=0;i<11;++i) columns[j]|=((raw[i]>>j)&1U)<<i;
                    for (unsigned k=0;k<j;++k) forbidden[columns[j]^columns[k]]=true;
                }
                unsigned lower=0,full=0;
                if (!subgroup.reject_parent()) {
                    FourWordSelector weight(raw,n);
                    for (unsigned a=1;a<2048;++a)
                        if (!forbidden[a] && subgroup.represents(a) && weight.accept(a)) ++lower;
                    for (auto a:representatives)
                        if (a && !forbidden[a] && weight.accept(a)) ++full;
                }
                if (lower<full || (lower>0)!=(full>0)) throw std::runtime_error("inconsistent subgroup counts");
                std::cout<<canonical.automorphism_group_order<<' '<<local_reps<<' '<<representatives.size()<<' '
                         <<lower<<' '<<full<<'\n';
                continue;
            }
            std::cout<<canonical.automorphism_group_order<<' '<<local_reps<<' '<<representatives.size()<<' '<<dual.size();
            for (const auto& g:dual)
                for (Mask value:g) std::cout<<' '<<value;
            std::cout<<'\n';
        }
        return std::cin.eof()?0:1;
    } catch (const std::exception& error) {
        std::cerr<<error.what()<<'\n';
        return 1;
    }
}
