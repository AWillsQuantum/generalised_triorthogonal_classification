#define main check_domain_main
#include "check_domain.cpp"
#undef main
int main() {
    try {
        unsigned n,dimension;
        while(std::cin>>n>>dimension) {
            if(n<1||n>54||dimension>16)throw std::runtime_error("Unsupported code dimensions");
            Code rows(dimension);
            for(auto& row:rows)if(!(std::cin>>row))throw std::runtime_error("Truncated code");
            if(rref(rows).size()!=dimension)throw std::runtime_error("Dependent code");
            for(auto row:rows)if(row>>n)throw std::runtime_error("Row exceeds length");
            print(canonical(rows,n));std::cout<<'\n';
        }
        if(!std::cin.eof())throw std::runtime_error("Malformed input");
    }catch(const std::exception& error){std::cerr<<error.what()<<'\n';return 1;}
}
