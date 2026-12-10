// A successful search returns two bases producing identical tensors.
#include "kernel14.hpp"
#include <chrono>

struct Labeling {
    std::vector<unsigned> id;
    std::vector<std::vector<unsigned>> points;
    explicit Labeling(const Classes& classes) : id(1U << 14), points(1) {
        for (const auto& [signature, vectors] : classes) {
            unsigned label = points.size();
            for (unsigned v : vectors) id[v] = label;
            points.push_back(vectors);
        }
    }
};

struct Search {
    const Tensor &a, &b;
    const Labeling &left, &right;
    std::chrono::steady_clock::time_point deadline;
    std::vector<unsigned> ab, bb, as{0}, bs{0};
    unsigned long long nodes = 0;
    bool timed_out = false;

    bool compatible(unsigned x, unsigned y) const {
        for (size_t i=0; i<as.size(); ++i)
            if (left.id[x^as[i]] != right.id[y^bs[i]]) return false;
        for (size_t i=0; i<ab.size(); ++i) for (size_t j=i; j<ab.size(); ++j) {
            auto u = a.product(ab[i], ab[j]) & x;
            auto v = b.product(bb[i], bb[j]) & y;
            if ((std::popcount(u)^std::popcount(v)) & 1U) return false;
        }
        Form domain{}, images{}, image_span{};
        auto add = [&](unsigned u, unsigned v) {
            while (u) {
                unsigned pivot = std::bit_width(u)-1;
                if (!domain[pivot]) {
                    if (!insert(image_span, v)) return false;
                    domain[pivot] = u; images[pivot] = v;
                    return true;
                }
                u ^= domain[pivot]; v ^= images[pivot];
            }
            return v == 0;
        };
        for (size_t i=0; i<ab.size(); ++i) {
            for (size_t j=0; j<i; ++j)
                if (!add(a.product(ab[i],ab[j]), b.product(bb[i],bb[j]))) return false;
            if (!add(a.product(ab[i],x), b.product(bb[i],y))) return false;
        }
        return true;
    }

    // Prefer a source vector that exposes new contraction relations.
    unsigned choose() const {
        Form span{}, dual{};
        for (size_t i=0; i<ab.size(); ++i) {
            insert(span, ab[i]);
            for (size_t j=0; j<i; ++j) insert(dual, a.product(ab[i],ab[j]));
        }
        unsigned choice=0;
        std::array<unsigned,3> lowest{~0U,~0U,~0U};
        for (unsigned x=1; x<a.size; ++x) {
            Form s = span;
            if (!insert(s,x)) continue;
            Form contraction = dual;
            unsigned added=0;
            for (unsigned y : ab) added += insert(contraction, a.product(x,y));
            unsigned population=right.points[left.id[x]].size();
            std::array<unsigned,3> score{a.q-added,population,a.q-a.ranks[x]};
            if (ab.size()==1) score = {a.q-a.ranks[x],population,0};
            if (score < lowest) { lowest=score; choice=x; }
        }
        if (!choice) throw std::logic_error("No extension of the source basis");
        return choice;
    }

    bool visit() {
        if (ab.size()==a.q) return true;
        if (std::chrono::steady_clock::now()>=deadline) { timed_out=true; return false; }
        unsigned x = choose();
        for (auto y : right.points[left.id[x]]) {
            if ((++nodes%512)==0 && std::chrono::steady_clock::now()>=deadline) {
                timed_out=true; return false;
            }
            if (!compatible(x,y)) continue;
            size_t n = as.size();
            ab.push_back(x); bb.push_back(y);
            for (size_t j=0; j<n; ++j) { as.push_back(as[j]^x); bs.push_back(bs[j]^y); }
            if (visit()) return true;
            ab.pop_back(); bb.pop_back(); as.resize(n); bs.resize(n);
            if (timed_out) return false;
        }
        return false;
    }
};

int main(int argc, char** argv) {
    try {
        if (argc!=2) throw std::runtime_error("Specify search seconds per pair");
        unsigned seconds=std::stoul(argv[1]);
        std::string x,y;
        while (std::getline(std::cin,x)) {
            if (!std::getline(std::cin,y)) throw std::runtime_error("Missing target tensor");
            auto a=read_tensor(x), b=read_tensor(y);
            auto ac=kernel_partition(a,false), bc=kernel_partition(b,false);
            if (ac.size()!=bc.size()) throw std::runtime_error("Mismatched kernel partitions");
            auto ai=ac.begin(), bi=bc.begin();
            for (; ai!=ac.end(); ++ai,++bi)
                if (ai->first!=bi->first || ai->second.size()!=bi->second.size())
                    throw std::runtime_error("Mismatched kernel colors");
            Labeling left(ac),right(bc);
            Search search{a,b,left,right,std::chrono::steady_clock::now()+std::chrono::seconds(seconds)};
            bool ok=search.visit();
            std::cout << "{\"found\":" << (ok?"true":"false") << ",\"nodes\":" << search.nodes
                      << ",\"timed_out\":" << (search.timed_out?"true":"false");
            if (ok) {
                auto words=a.coefficients(search.ab);
                if (words!=b.coefficients(search.bb)) throw std::logic_error("Tensor replay failed");
                std::cout << ",\"source_basis\":"; array_json(search.ab);
                std::cout << ",\"target_basis\":"; array_json(search.bb);
                std::cout << ",\"common_words\":"; array_json(words);
            }
            std::cout << "}\n";
        }
    } catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
}
