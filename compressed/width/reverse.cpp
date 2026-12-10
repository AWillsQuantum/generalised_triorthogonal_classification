#include "reverse.hpp"

#include <charconv>
#include <iomanip>
#include <iostream>
#include <optional>
#include <sstream>
#include <string_view>

namespace {
constexpr std::string_view usage =
    "Usage: gt-width-reverse --outputs K --threshold W [budget options]\n"
    "       gt-width-reverse --batch [budget options]\n"
    "Options: --max-states COUNT --max-hyperplanes COUNT --seconds CPU_SECONDS\n"
    "Single matrix: one binary row per line, output rows first.\n"
    "Batch: introduce each matrix by a line '@ K W', then supply its rows.\n";

template<typename Int>
Int number(const std::string& s) {
    Int v{};
    auto parsed=std::from_chars(s.data(),s.data()+s.size(),v);
    if (parsed.ec != std::errc{} || parsed.ptr != s.data()+s.size() || v < Int{})
        throw std::invalid_argument("invalid nonnegative integer: " + s);
    return v;
}

void emit(const gt_width::Matrix& matrix, int width, const gt_width::reverse::Decision& outcome) {
    const auto& r = outcome.result;
    const char* status="UNKNOWN";
    if (r.status == gt_width::Status::yes) status="YES";
    if (r.status == gt_width::Status::no) status="NO";
    std::cout << "{\"algorithm\":\"reverse-flats-v1\",\"status\":\"" << status
              << "\",\"n\":" << matrix.n() << ",\"N\":" << matrix.rows()
              << ",\"k\":" << matrix.outputs() << ",\"threshold\":" << width
              << ",\"visited_states\":" << r.visited_states
              << ",\"hyperplanes_examined\":" << outcome.hyperplanes_examined
              << ",\"trace64\":\"" << std::hex << std::setw(16) << std::setfill('0') << outcome.trace
              << std::dec << "\",\"cpu_seconds\":" << std::setprecision(8) << r.cpu_seconds;
    if (!r.limit.empty()) std::cout << ",\"limit\":\"" << r.limit << "\"";
    if (r.status == gt_width::Status::yes) {
        std::cout << ",\"width_of_order\":" << r.width_of_order << ",\"order_1based\":[";
        for (std::size_t i=0; i<r.order.size(); ++i) {
            if (i) std::cout << ',';
            std::cout << r.order[i]+1;
        }
        std::cout << ']';
    }
    std::cout << "}\n";
}
}  // namespace

int main(int argc, char** argv) {
    try {
        if (argc == 2 && std::string_view(argv[1]) == "--help") {
            std::cout << usage; return 0;
        }
        bool batch=false;
        int k=-1, width=-1;
        gt_width::reverse::Limits limits;
        for (int i=1;i<argc;++i) {
            const std::string flag(argv[i]);
            if (flag == "--batch") { batch=true; continue; }
            if (i+1 >= argc) throw std::invalid_argument("missing value for " + flag);
            const std::string value(argv[++i]);
            if (flag == "--threshold") width=number<int>(value);
            else if (flag == "--outputs") k=number<int>(value);
            else if (flag == "--max-states") limits.max_states=number<std::size_t>(value);
            else if (flag == "--max-hyperplanes") limits.max_hyperplanes=number<gt_width::Word>(value);
            else if (flag == "--seconds") {
                std::size_t used=0;
                limits.cpu_seconds=std::stod(value,&used);
                if (used != value.size()) throw std::invalid_argument("invalid time limit");
            } else throw std::invalid_argument("unknown option: " + flag);
        }
        if (!batch && (k < 0 || width < 0)) throw std::invalid_argument("missing --outputs or --threshold");
        if (batch && (k >= 0 || width >= 0)) throw std::invalid_argument("batch headers supply K and W");
        std::optional<gt_width::reverse::CheckProfile> checks;
        std::vector<std::string> rows;
        auto run = [&]() {
            const gt_width::Matrix m(rows,k);
            if (!checks || !checks->matches(m)) checks.emplace(m);
            emit(m,width,gt_width::reverse::decide(m,*checks,width,limits));
            rows.clear();
        };
        std::string line;
        while (std::getline(std::cin,line)) {
            if (!line.empty() && line.back()=='\r') line.pop_back();
            if (line.empty()) continue;
            if (batch && line[0]=='@') {
                if (k >= 0) run();
                std::istringstream header(line.substr(1));
                std::string a,b,trailing;
                if (!(header >> a >> b) || (header >> trailing)) throw std::invalid_argument("expected @ K W");
                k=number<int>(a); width=number<int>(b);
            } else {
                if (k < 0) throw std::invalid_argument("batch matrix needs an @ K W header");
                if (rows.size()==gt_width::max_columns || line.size()>gt_width::max_columns)
                    throw std::invalid_argument("matrix exceeds dimension limit");
                rows.push_back(line);
            }
        }
        if (std::cin.bad()) throw std::runtime_error("could not read input");
        if (k >= 0) run();
        return 0;
    } catch (const std::invalid_argument& e) {
        std::cerr << e.what() << '\n' << usage; return 2;
    } catch (const std::out_of_range& e) {
        std::cerr << e.what() << '\n' << usage; return 2;
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n'; return 1;
    }
}
