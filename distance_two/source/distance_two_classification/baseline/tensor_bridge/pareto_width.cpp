// Input is one output class at one physical length, ordered by increasing full footprint.
#include "reverse.hpp"
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

int main() {
    try {
        int n,k,r,previous_n=0,previous_rows=0;
        unsigned task,ordinal;
        unsigned long long index=0;
        int best=std::numeric_limits<int>::max();
        gt_width::reverse::Limits limits;
        limits.max_hyperplanes=std::numeric_limits<gt_width::Word>::max();
        limits.max_states=16*1024*1024;
        while (std::cin>>task>>ordinal>>n>>k>>r) {
            const int N=k+r, lower=k+1;
            if (k<1 || r<1 || n>54 || N>n/2 || N<previous_rows || (previous_n && previous_n!=n))
                throw std::runtime_error("Unexpected class order or matrix dimensions");
            previous_rows=N; previous_n=n;
            std::vector<std::string> rows;
            for(int i=0;i<N;++i) {
                gt_width::Word word;
                if (!(std::cin>>word) || !word || word>>n) throw std::runtime_error("Invalid physical row");
                std::string bits(n,'0');
                for(int j=0;j<n;++j) if(word>>j&1) bits[j]='1';
                rows.push_back(bits);
            }
            ++index;
            if (lower>=best) continue;
            gt_width::Matrix matrix(rows,k);
            gt_width::reverse::CheckProfile checks(matrix);
            const int cap=std::min(N,best-1);
            auto decision=[&](int w) {
                auto result=gt_width::reverse::decide(matrix,checks,w,limits);
                if(result.result.status==gt_width::Status::unknown) throw std::runtime_error("Incomplete width decision");
                return result.result;
            };
            auto answer=decision(cap);
            if(answer.status==gt_width::Status::no) {
                if(cap==N) throw std::runtime_error("Uncompressed schedule failed");
                std::cout<<"[\"no\","<<task<<","<<ordinal<<","<<cap<<"]\n";
                continue;
            }
            int optimum=answer.width_of_order;
            for(int w=lower;w<optimum;++w) {
                auto trial=decision(w);
                if(trial.status==gt_width::Status::yes) {answer=std::move(trial);optimum=answer.width_of_order;break;}
            }
            if(optimum<lower || optimum>=best) throw std::runtime_error("Bad width envelope");
            best=optimum;
            std::cout<<"[\"yes\","<<task<<","<<ordinal<<","<<optimum<<",[";
            for(std::size_t j=0;j<answer.order.size();++j) std::cout<<(j?",":"")<<answer.order[j]+1;
            std::cout<<"]]\n";
        }
        if(!std::cin.eof()) throw std::runtime_error("Truncated matrix stream");
        std::cout<<"[\"complete\","<<index<<"]\n";
    } catch(const std::exception& e) {std::cerr<<e.what()<<"\n";return 1;}
}
