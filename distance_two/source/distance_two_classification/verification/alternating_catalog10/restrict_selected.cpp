// Reuse the reviewed parent reader and hyperplane basis. The stand-alone
// exhaustive scanner remains available as an independent coverage control.
#define main exhaustive_restriction_main
#include "restrict_hyperplanes.cpp"
#undef main
#include "fourword_selector.hpp"

int main(int argc,char** argv) {
    try {
        if (argc!=8 || std::endian::native!=std::endian::little)
            throw std::runtime_error("usage: n parents-u32be start count targets hits observed-or-dash");
        const unsigned n=std::stoul(argv[1]);const U64 first=std::stoull(argv[3]),count=std::stoull(argv[4]);
        if (n<24 || n>32 || n%2 || !count) throw std::runtime_error("invalid bounds");
        std::ifstream parents(argv[2],std::ios::binary),targets(argv[5],std::ios::binary);
        std::ofstream hits(argv[6]);
        if (!parents || !targets || !hits || !parents.seekg(first*44)) throw std::runtime_error("file open or seek");
        std::unordered_map<U64,U32> wanted;U64 key;U32 index;
        while (targets.read(reinterpret_cast<char*>(&key),8)) {
            if (!targets.read(reinterpret_cast<char*>(&index),4) || !wanted.emplace(key,index).second)
                throw std::runtime_error("malformed target");
        }
        if (!targets.eof() || targets.gcount() || wanted.empty()) throw std::runtime_error("incomplete target");
        U64 projective=0,selected=0,full=0,found=0;
        const bool audit=std::string(argv[7])!="-";std::unordered_set<U64> observed;
        for (U64 i=0;i<count;++i) {
            Parent r=read_parent(parents);
            auto forbidden=collisions(r,n);FourWordSelector selector(r,n);
            for (unsigned f=1;f<normals;++f) {
                if (forbidden[f]) continue;
                ++projective;
                if (!selector.accept(f)) continue;
                ++selected;
                auto child=restrict_rows(r,f);auto form=cubic::from_rows(child);
                if (cubic::dimension(form)!=10) continue;
                ++full;
                U64 hash=bcf10::inv::hash(form[0],form[1]);
                if (audit) observed.insert(hash);
                auto hit=wanted.find(hash);
                if (hit==wanted.end()) continue;
                hits<<hit->second<<' '<<hash;
                for (auto v:child) hits<<' '<<v;
                hits<<'\n';wanted.erase(hit);++found;
            }
        }
        if (audit) {
            std::vector<U64> keys(observed.begin(),observed.end());std::sort(keys.begin(),keys.end());
            std::ofstream out(argv[7],std::ios::binary);
            out.write(reinterpret_cast<const char*>(keys.data()),keys.size()*sizeof(U64));out.close();
            if (!out) throw std::runtime_error("observation file");
        }
        hits.close();if (!hits) throw std::runtime_error("witness file");
        std::cout<<count<<' '<<count*(normals-1)<<' '<<projective<<' '<<selected<<' '<<full<<' '<<found<<'\n';
    } catch(const std::exception& error) {
        std::cerr<<error.what()<<'\n';return 1;
    }
    return 0;
}
