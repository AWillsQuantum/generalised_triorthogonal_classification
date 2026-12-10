// Exact Aut(D) action on D-perp/D in the caller's symplectic lift basis.
#include "../../marked_layers/marked_code_canonical.cpp"
#include "../../unit_shards/label_space.hpp"

using Basis = std::vector<Mask>;

unsigned dot(Mask a, Mask b) { return std::popcount(a & b) & 1U; }

void matrices(const std::vector<Basis>& value) {
    std::cout << '[';
    for (unsigned i=0; i<value.size(); ++i) {
        if(i) std::cout << ',';
        list(value[i]);
    }
    std::cout << ']';
}

void run(unsigned n, unsigned d, unsigned t, const Basis& rows, const Basis& quotient) {
    if(n<4 || n>22 || n%2 || t>4 || !d || d+t!=n/2 || rows.size()!=d || quotient.size()!=2*t)
        throw std::runtime_error("Unsupported block dimensions");
    const Mask unit=(Mask{1}<<n)-1;
    const auto D=utsp::rref_basis(rows);
    if(D.size()!=d || utsp::reduce_vector(unit,D)) throw std::runtime_error("D must be independent and contain unit");
    Basis total=rows; total.insert(total.end(),quotient.begin(),quotient.end());
    for(auto a:total) if(a>>n) throw std::runtime_error("Physical mask exceeds block length");
    for(auto a:D) for(auto b:total) if(dot(a,b)) throw std::runtime_error("Nonorthogonal D or quotient lift");
    if(utsp::gf2_rank(total)!=d+2*t) throw std::runtime_error("Quotient lifts dependent modulo D");
    for(unsigned i=0;i<2*t;++i) for(unsigned j=0;j<2*t;++j)
        if(dot(quotient[i],quotient[j])!=unsigned(i/2==j/2 && i!=j))
            throw std::runtime_error("Supplied quotient basis is not symplectic pair ordered");

    const auto space=label_space(n,{unit});
    Basis ambient{unit}; ambient.insert(ambient.end(),space.quotient_basis.begin(),space.quotient_basis.end());
    auto in_ambient=[&](Mask word) {
        auto value=d2_layers::coordinates_in_basis(word,ambient);
        if(!value) throw std::logic_error("Even physical vector absent from ambient basis");
        return *value>>1;
    };
    Basis flag;
    for(auto word:rows) flag.push_back(in_ambient(word));
    flag=utsp::rref_basis(flag);
    if(flag.size()!=d-1) throw std::logic_error("D/unit dimension mismatch");
    const auto canonical=d2_layers::canonicalize_marked_code(space,flag);
    std::set<Basis> induced_set;
    Basis identity; for(unsigned i=0;i<2*t;++i) identity.push_back(Mask{1}<<i);
    for(const auto& generator:canonical.quotient_automorphism_generators) {
        auto physical_image=[&](Mask word) {
            return utsp::linear_combination(utsp::linear_combination(in_ambient(word),generator),space.quotient_basis);
        };
        for(auto word:rows) if(utsp::reduce_vector(physical_image(word),D))
            throw std::logic_error("Ambient automorphism failed to preserve D");
        Basis induced;
        for(auto word:quotient) {
            auto value=d2_layers::coordinates_in_basis(physical_image(word),total);
            if(!value) throw std::logic_error("Automorphism failed to preserve D-perp");
            induced.push_back(*value>>d);
        }
        if(utsp::gf2_rank(induced)!=2*t) throw std::logic_error("Singular quotient action");
        for(unsigned i=0;i<2*t;++i) for(unsigned j=0;j<2*t;++j) {
            const auto a=utsp::linear_combination(induced[i],quotient);
            const auto b=utsp::linear_combination(induced[j],quotient);
            if(dot(a,b)!=unsigned(i/2==j/2 && i!=j)) throw std::logic_error("Quotient action not symplectic");
        }
        if(induced!=identity) induced_set.insert(std::move(induced));
    }

    // The separately colored complete cosets are fixed setwise precisely by
    // the kernel of Aut(D)->GL(D-perp/D). Each support determines its word
    // vertex uniquely. Coordinate permutations are therefore the whole group.
    bliss::Graph graph;
    for(unsigned i=0;i<n;++i) graph.add_vertex(0);
    auto add_word=[&](Mask word,unsigned color) {
        const auto vertex=graph.add_vertex(color);
        while(word) { const unsigned i=std::countr_zero(word); graph.add_edge(vertex,i); word&=word-1; }
    };
    Basis codewords{0};
    for(auto row:rows) { const auto size=codewords.size(); for(unsigned i=0;i<size;++i) codewords.push_back(codewords[i]^row); }
    for(auto word:codewords) if(word) add_word(word,1);
    for(unsigned i=0;i<quotient.size();++i) for(auto word:codewords) add_word(word^quotient[i],2+i);
    graph.set_splitting_heuristic(bliss::Graph::shs_fsm);
    bliss::Stats statistics;
    graph.find_automorphisms(statistics,[](unsigned,const unsigned*){});
    d2_exact::ExactCount kernel;
    statistics.get_group_size().get(kernel.raw());
    if(kernel==0 || canonical.automorphism_group_order%kernel!=0)
        throw std::logic_error("Kernel order does not divide full automorphism order");
    const auto image_order=canonical.automorphism_group_order/kernel;
    if((induced_set.empty())!=(image_order==1)) throw std::logic_error("Generators/image order disagree");
    std::vector<Basis> induced(induced_set.begin(),induced_set.end());
    std::cout << "{\"schema\":\"d2-block-quotient-action-v1\",\"n\":"<<n<<",\"t\":"<<t<<",\"rows\":";
    list(rows);std::cout<<",\"quotient_basis\":";list(quotient);
    std::cout<<",\"automorphism_order\":"<<canonical.automorphism_group_order
             <<",\"quotient_image_order\":"<<image_order<<",\"quotient_kernel_order\":"<<kernel
             <<",\"quotient_generators\":";matrices(induced);
    std::cout<<",\"ambient_unit\":"<<unit<<",\"ambient_basis\":";list(space.quotient_basis);
    std::cout<<",\"ambient_generators\":";matrices(canonical.quotient_automorphism_generators);
    std::cout<<",\"marked_key\":";list(canonical.key_words);
    std::cout<<",\"kernel_graph_vertices\":"<<graph.get_nof_vertices()<<",\"kernel_search_nodes\":"<<statistics.get_nof_nodes()<<"}\n";
}

int main(int argc,char** argv) {
    try {
        if(argc!=1 && argc<4) throw std::runtime_error("Usage: quotient [n d t D_rows... quotient_lifts...] or stdin lines in same format");
        auto parse=[](std::istream& in) {
            unsigned n,d,t;
            if(!(in>>n>>d>>t) || d>11 || t>4) throw std::runtime_error("Malformed dimensions");
            Basis rows(d),quotient(2*t);
            for(auto& value:rows) if(!(in>>value)) throw std::runtime_error("Missing D row");
            for(auto& value:quotient) if(!(in>>value)) throw std::runtime_error("Missing quotient lift");
            std::string extra; if(in>>extra) throw std::runtime_error("Trailing input");
            run(n,d,t,rows,quotient);
        };
        if(argc>1) { std::ostringstream text; for(int i=1;i<argc;++i) text<<argv[i]<<' '; std::istringstream in(text.str());parse(in); }
        else { std::string line; bool any=false; while(std::getline(std::cin,line)) {std::istringstream in(line);parse(in);any=true;} if(!any||!std::cin.eof())throw std::runtime_error("Empty or failed input"); }
    } catch(const std::exception& error) {std::cerr<<error.what()<<'\n';return 1;}
}
