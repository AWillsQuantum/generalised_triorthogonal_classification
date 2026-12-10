// A full flag is keyed and weighted by the reviewed marked-code implementation.
#include "../marked_layers/marked_code_canonical.cpp"
#include "../unit_shards/label_space.hpp"
#include <map>

using Basis = std::vector<Mask>;

Basis physical_rows(const utsp::LabelSpace& space, const Basis& quotient) {
    Basis rows;
    for (auto word : quotient) rows.push_back(utsp::linear_combination(word,space.quotient_basis));
    return rows;
}

Basis logical_quotient(const utsp::LabelSpace& space, const Basis& full, unsigned q) {
    Basis ambient=space.stabilizer_basis;
    ambient.insert(ambient.end(),space.quotient_basis.begin(),space.quotient_basis.end());
    if (utsp::gf2_rank(full)!=full.size()) throw std::runtime_error("Dependent supplied rows");
    auto physical=full;
    physical.insert(physical.end(),space.stabilizer_basis.begin(),space.stabilizer_basis.end());
    if (utsp::gf2_rank(physical)!=q+space.stabilizer_basis.size())
        throw std::runtime_error("Supplied flag has incorrect rank");
    Basis quotient;
    for (auto row:full) {
        auto coordinates=d2_layers::coordinates_in_basis(row,ambient);
        if (!coordinates) throw std::runtime_error("Input lies outside the mixed linear constraints");
        quotient.push_back(*coordinates >> space.stabilizer_basis.size());
    }
    quotient=utsp::rref_basis(quotient);
    if (quotient.size()!=q) throw std::runtime_error("Incorrect quotient dimension");
    for (auto h:space.stabilizer_basis)
        for (auto a:full) for (auto b:full)
            if (std::popcount(a&b&h)&1U) throw std::runtime_error("Nonisotropic input");
    return quotient;
}

// A hyperplane in U is a nonzero functional f. Pullback by a generator A
// sends f to f o A. Pullbacks generate exactly the orbits of hyperplanes.
std::vector<Basis> pullbacks(const Basis& rows, const d2_layers::MarkedCodeCanonicalForm& parent) {
    const unsigned k=rows.size();
    std::vector<Basis> result;
    for (const auto& generator:parent.quotient_automorphism_generators) {
        Basis dual(k);
        for (unsigned j=0;j<k;++j) {
            const Mask image=utsp::linear_combination(rows[j],generator);
            auto coeff=d2_layers::coordinates_in_basis(image,rows);
            if (!coeff) throw std::logic_error("Stabilizer failed to preserve U");
            for (unsigned i=0;i<k;++i) if ((*coeff>>i)&1U) dual[i]|=Mask{1}<<j;
        }
        if (utsp::gf2_rank(dual)!=k) throw std::logic_error("Noninvertible induced dual map");
        result.push_back(std::move(dual));
    }
    return result;
}

struct Entry {Basis rows; d2_exact::ExactCount automorphisms;};

int main(int argc,char** argv) {
    try {
        if (argc<5) throw std::runtime_error("Usage: worker seed|down n physical_k check_row...");
        const std::string mode=argv[1];
        const unsigned n=std::stoul(argv[2]), k=std::stoul(argv[3]);
        Basis checks;
        for(int i=4;i<argc;++i) checks.push_back(std::stoull(argv[i]));
        if ((mode!="seed" && mode!="down") || n<4 || n>32 || !k || k+checks.size()>n/2 ||
            (mode=="down" && k<2)) throw std::runtime_error("Unsupported range");
        for(auto h:checks) if(h>>n) throw std::runtime_error("Check exceeds length");
        const auto space=label_space(n,checks);
        const auto support=d2_layers::canonicalize_marked_code(space,{}).automorphism_group_order;
        if (support==0) throw std::logic_error("Invalid support order");
        std::map<Basis,Entry> distinct;
        auto add=[&](const Basis& rows, const d2_layers::MarkedCodeCanonicalForm& canon) {
            const auto& aut=canon.automorphism_group_order;
            if(aut==0 || support%aut!=0) throw std::runtime_error("Invalid orbit denominator");
            auto [it,inserted]=distinct.emplace(canon.key_words,Entry{rows,aut});
            if(!inserted && it->second.automorphisms!=aut) throw std::logic_error("Inconsistent key order");
        };
        unsigned long long input_count=0, visited=0;
        // Each line gives exactly k independent physical logical rows modulo H.
        std::string line;
        while(std::getline(std::cin,line)) {
            std::istringstream in(line); Basis physical(k);
            for (auto& word:physical)
                if (!(in>>word) || (word>>n)) throw std::runtime_error("Invalid physical row");
            std::string extra;if(in>>extra) throw std::runtime_error("Trailing row data");
            const auto rows=logical_quotient(space,physical,k);
            const auto canon=d2_layers::canonicalize_marked_code(space,rows);
            ++input_count;
            if(mode=="seed") {add(rows,canon);++visited;continue;}
            const auto forms=d2_layers::vector_orbit_representatives(k,pullbacks(rows,canon));
            for(const auto f:forms) {
                Basis child;
                for(const auto vector:utsp::nullspace_basis(Basis{f},k))
                    child.push_back(utsp::linear_combination(vector,rows));
                child=utsp::rref_basis(child);
                if(child.size()!=k-1) throw std::logic_error("Hyperplane rank disagrees");
                add(child,d2_layers::canonicalize_marked_code(space,child));++visited;
            }
        }
        if(!std::cin.eof() || !input_count) throw std::runtime_error("Missing inputs");
        for (const auto& [key,entry]:distinct) {
            const auto rows=physical_rows(space,entry.rows);
            std::cout<<"{\"key\":"; list(key);std::cout<<",\"logical_rows\":";list(rows);
            std::cout<<",\"automorphism_order\":"<<entry.automorphisms
                     <<",\"orbit_size\":"<<support/entry.automorphisms<<"}\n";
        }
        std::cout<<"{\"kind\":\"complete\",\"inputs\":"<<input_count<<",\"visited\":"<<visited
                 <<",\"distinct\":"<<distinct.size()<<",\"support_order\":"<<support<<"}\n";
    } catch(const std::exception& error) { std::cerr<<error.what()<<'\n';return 1; }
}
