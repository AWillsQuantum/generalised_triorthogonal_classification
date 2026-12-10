// Isolated experiment: expose one complete augmentation level without editing
// either audited production translation unit.
#include "../marked_layers/marked_code_canonical.cpp"
#include "label_space.hpp"
#include <chrono>
#include <map>
#include <cstdlib>

using Clock = std::chrono::steady_clock;

struct SavedChild {
    std::vector<Mask> rows;
    std::vector<Mask> key;
    d2_exact::ExactCount order;
    std::uint64_t parent = 0, extension = 0;
};

double seconds(Clock::time_point begin) {
    return std::chrono::duration<double>(Clock::now()-begin).count();
}

void emit_node(const SavedChild& node, std::uint64_t id,
               const d2_exact::ExactCount& support_order) {
    if (node.order == 0 || support_order % node.order != 0)
        throw std::runtime_error("Inexact child orbit size");
    std::cout << "{\"kind\":\"orbit\",\"id\":" << id
              << ",\"parent_id\":" << node.parent << ",\"extension_id\":" << node.extension;
    std::cout << ",\"rows\":"; list(node.rows);
    std::cout << ",\"key\":"; list(node.key);
    std::cout << ",\"automorphism_order\":" << node.order
              << ",\"orbit_size\":" << support_order/node.order << "}\n";
}

void header(const utsp::LabelSpace& space, unsigned n, unsigned q,
            const std::vector<Mask>& checks, const d2_exact::ExactCount& order,
            std::uint64_t count, const char* kind) {
    std::cout << "{\"kind\":\"" << kind << "\",\"schema\":\"d2-full-orbit-ledger-v1\",\"n\":" << n
              << ",\"q\":" << q << ",\"r\":" << checks.size()
              << ",\"quotient_dimension\":" << space.quotient_dimension()
              << ",\"support_order\":" << order << ",\"orbit_count\":" << count << ",\"checks\":";
    list(checks); std::cout << "}\n";
}

std::vector<Mask> read_parent(unsigned q, std::uint64_t expected) {
    std::uint64_t id;
    if (!(std::cin >> id) || id != expected) throw std::runtime_error("Missing or reordered global parent ID");
    std::vector<Mask> rows(q);
    for (auto& row : rows) if (!(std::cin >> row)) throw std::runtime_error("Truncated parent row");
    return rows;
}

void validate_parent(const utsp::LabelSpace& space, const std::vector<Mask>& rows) {
    if (utsp::rref_basis(rows) != rows) throw std::runtime_error("Parent rows must be independent RREF");
    for (auto row : rows) if (row >> space.quotient_dimension()) throw std::runtime_error("Parent exceeds quotient mask");
    for (auto a : rows) for (auto b : rows) for (const auto& form : space.bilinear_form_rows)
        if (std::popcount(a & utsp::linear_combination(b, form)) & 1)
            throw std::runtime_error("Parent is not isotropic");
}

void materialize(const utsp::LabelSpace& space, unsigned n, unsigned q,
                 const std::vector<Mask>& checks, std::uint64_t count,
                 const d2_exact::ExactCount& support_order) {
    d2_exact::ExactCount weighted=0, weighted_projective=0, weighted_nonzero=0;
    std::uint64_t projective=0, nonzero=0;
    for (std::uint64_t id=0; id<count; ++id) {
        auto rows=read_parent(q,id);validate_parent(space,rows);
        auto canonical=d2_layers::canonicalize_marked_code(space,rows);
        if (canonical.automorphism_group_order==0 || support_order%canonical.automorphism_group_order!=0)
            throw std::runtime_error("Bad orbit denominator");
        const d2_exact::ExactCount orbit_size=support_order/canonical.automorphism_group_order;
        weighted+=orbit_size;
        std::vector<Mask> labels;
        for (auto row:rows) labels.push_back(utsp::linear_combination(row,space.quotient_basis));
        std::set<Mask> columns;
        std::vector<Mask> logical_columns;
        for (unsigned j=0;j<n;++j) {
            Mask logical=0;
            for (unsigned i=0;i<labels.size();++i) logical|=((labels[i]>>j)&1)<<i;
            logical_columns.push_back(logical);
            columns.insert(logical | (Mask(space.points[j])<<q));
        }
        if (columns.size()!=n) continue;
        ++projective;weighted_projective+=orbit_size;
        unsigned coefficient=0;
        for (unsigned i=0;i<n;++i) for (unsigned j=i+1;j<n;++j)
            coefficient+=space.points[i]==space.points[j] && logical_columns[i]!=logical_columns[j];
        if (!coefficient) continue;
        const auto tensor=utsp::cubic_tensor_words(labels);
        if (std::all_of(tensor.begin(),tensor.end(),[](Mask x){return x==0;})) continue;
        ++nonzero;weighted_nonzero+=orbit_size;
        auto complement=utsp::tensor_radical_basis(labels);
        std::vector<Mask> intrinsic;
        for (unsigned i=0;i<q;++i) {
            auto extended=complement;extended.push_back(Mask(1)<<i);
            if (utsp::gf2_rank(complement)==utsp::gf2_rank(extended)) continue;
            complement=extended;intrinsic.push_back(labels[i]);
        }
        if (intrinsic.empty()) throw std::runtime_error("Nonzero tensor with zero intrinsic rank");
        std::cout << "{\"kind\":\"raw_candidate\",\"n\":" << n << ",\"k\":" << q << ",\"r\":" << checks.size()
                  << ",\"intrinsic_k\":" << intrinsic.size() << ",\"d_Z\":2,\"error_coefficient\":" << coefficient
                  << ",\"orbit_size\":" << orbit_size << ",\"logical_rows\":";
        list(labels);std::cout << ",\"check_rows\":";list(checks);std::cout << "}\n";
    }
    std::cout << "{\"kind\":\"census\",\"mode\":\"orbits\",\"n\":" << n << ",\"k\":" << q
              << ",\"r\":" << checks.size() << ",\"quotient_dimension\":" << space.quotient_dimension()
              << ",\"representatives\":" << count << ",\"weighted_subspaces\":" << weighted
              << ",\"weighted_projective\":" << weighted_projective << ",\"weighted_nonzero\":" << weighted_nonzero
              << ",\"projective_representatives\":" << projective << ",\"nonzero_representatives\":" << nonzero << "}\n";
}

int main(int argc,char** argv) {
    try {
        if (argc<5) throw std::runtime_error("Usage: worker export|shard|materialize n q ... checks");
        const std::string mode=argv[1];
        unsigned n=std::stoul(argv[2]),q=std::stoul(argv[3]);
        if (n<1 || n>29 || q>13) throw std::runtime_error("Unsupported mask/dimension");
        int first=4;std::uint64_t start=0,stop=0,count=0;bool filter=true;
        if (mode=="shard") {
            if(argc<9 || q==0)throw std::runtime_error("shard needs n child_q parent_count start stop filter checks");
            count=std::stoull(argv[4]);start=std::stoull(argv[5]);stop=std::stoull(argv[6]);
            const std::string setting=argv[7];if(setting!="on"&&setting!="off")throw std::runtime_error("Bad filter");
            filter=setting=="on";first=8;if(start>stop||stop>count)throw std::runtime_error("Bad range");
        } else if(mode=="materialize") {count=std::stoull(argv[4]);first=5;}
        else if(mode!="export") throw std::runtime_error("Bad command");
        std::vector<Mask> checks;
        for(int i=first;i<argc;++i){auto h=std::stoull(argv[i]);if(h>>n)throw std::runtime_error("Bad physical mask");checks.push_back(h);}
        const auto space=label_space(n,checks);
        const auto root=d2_layers::canonicalize_marked_code(space,{});
        if(mode=="materialize"){materialize(space,n,q,checks,count,root.automorphism_group_order);return 0;}
        if(mode=="export") {
            if(q==0){header(space,n,0,checks,root.automorphism_group_order,1,"ledger");emit_node({{},root.key_words,root.automorphism_group_order},0,root.automorphism_group_order);return 0;}
            unsigned threads=1;
            if(const char* value=std::getenv("D2_UNIT_EXPORT_THREADS"))threads=std::stoul(value);
            if(threads<1 || threads>128)throw std::runtime_error("Invalid export threads");
            auto level=d2_layers::enumerate_isotropic_subspace_orbits(space,q,threads);
            header(space,n,q,checks,root.automorphism_group_order,level.representatives.size(),"ledger");
            for(std::uint64_t i=0;i<level.representatives.size();++i)
                emit_node({level.representatives[i],level.canonical_keys[i],root.automorphism_group_order/level.orbit_sizes[i]},i,root.automorphism_group_order);
            return 0;
        }
        std::map<std::vector<Mask>,SavedChild> children;
        std::uint64_t extensions=0,rejections=0,duplicates=0;
        double parent_seconds=0,filter_seconds=0,canonical_seconds=0;
        auto begin=Clock::now();
        for(auto parent_id=start;parent_id<stop;++parent_id){
            auto rows=read_parent(q-1,parent_id);validate_parent(space,rows);
            auto t=Clock::now();auto parent=d2_layers::canonicalize_marked_code(space,rows);parent_seconds+=seconds(t);
            std::vector<Mask> invariant;
            if(filter) invariant=d2_layers::marked_code_invariant(space,rows);
            auto extension=d2_layers::build_extension_quotient(space,rows,parent.quotient_automorphism_generators);
            auto representatives=d2_layers::vector_orbit_representatives(extension.lifts.size(),extension.generator_images);
            extensions+=representatives.size();
            for(std::uint64_t extension_id=0;extension_id<representatives.size();++extension_id){
                auto child=rows;child.push_back(utsp::linear_combination(representatives[extension_id],extension.lifts));
                t=Clock::now();const bool rejected=filter&&d2_layers::has_smaller_hyperplane_invariant(space,child,invariant,false);filter_seconds+=seconds(t);
                if(rejected){++rejections;continue;}
                child=utsp::rref_basis(child);t=Clock::now();auto canonical=d2_layers::canonicalize_marked_code(space,child);canonical_seconds+=seconds(t);
                SavedChild saved{child,canonical.key_words,canonical.automorphism_group_order,parent_id,extension_id};
                auto [entry,inserted]=children.emplace(saved.key,saved);
                if(!inserted){++duplicates;if(entry->second.order!=saved.order)throw std::runtime_error("Key/order disagreement");
                    if(std::tie(saved.parent,saved.extension)<std::tie(entry->second.parent,entry->second.extension))entry->second=std::move(saved);}
            }
        }
        header(space,n,q,checks,root.automorphism_group_order,children.size(),"shard");
        std::uint64_t id=0;for(const auto& [key,node]:children)emit_node(node,id++,root.automorphism_group_order);
        std::cout << "{\"kind\":\"statistics\",\"parent_count\":" << count << ",\"start\":" << start << ",\"stop\":" << stop
                  << ",\"filter\":\"" << (filter?"on":"off") << "\",\"extensions\":" << extensions << ",\"rejections\":" << rejections
                  << ",\"local_duplicates\":" << duplicates << ",\"parent_seconds\":" << parent_seconds << ",\"filter_seconds\":" << filter_seconds
                  << ",\"canonical_seconds\":" << canonical_seconds << ",\"elapsed_seconds\":" << seconds(begin) << "}\n";
    }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
