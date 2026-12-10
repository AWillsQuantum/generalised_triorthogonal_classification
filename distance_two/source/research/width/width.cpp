#include "width.hpp"

#include <charconv>
#include <iomanip>
#include <iostream>
#include <string_view>

namespace {
constexpr std::string_view usage =
    "Usage: gt-width --outputs K --threshold W [--max-states COUNT] [--seconds CPU_SECONDS]\n"
    "Read binary matrix rows from stdin, with output rows first. Columns and rows: at most 54.\n"
    "Write one JSON decision. Orders in this CLI are one-based.\n";

template<typename Int>
Int parse_integer(std::string_view s) {
    Int value{};
    const auto result = std::from_chars(s.data(), s.data() + s.size(), value);
    if (result.ec != std::errc{} || result.ptr != s.data() + s.size() || value < Int{})
        throw std::invalid_argument("invalid nonnegative integer: " + std::string(s));
    return value;
}

double parse_seconds(const std::string& s) {
    std::size_t consumed = 0;
    const auto seconds = std::stod(s, &consumed);
    if (consumed != s.size() || !std::isfinite(seconds) || seconds < 0)
        throw std::invalid_argument("invalid CPU time limit");
    return seconds;
}
}  // namespace

int main(int argc, char** argv) {
    try {
        if (argc == 2 && std::string_view(argv[1]) == "--help") {
            std::cout << usage;
            return 0;
        }
        gt_width::Limits limits;
        int k = -1, width = -1;
        for (int i = 1; i < argc; ++i) {
            const std::string_view flag(argv[i]);
            if (i + 1 >= argc) throw std::invalid_argument("missing value for " + std::string(flag));
            const std::string value(argv[++i]);
            if (flag == "--outputs") k = parse_integer<int>(value);
            else if (flag == "--threshold") width = parse_integer<int>(value);
            else if (flag == "--max-states") limits.max_states = parse_integer<std::size_t>(value);
            else if (flag == "--seconds") limits.cpu_seconds = parse_seconds(value);
            else throw std::invalid_argument("unknown option: " + std::string(flag));
        }
        if (k < 0 || width < 0) throw std::invalid_argument("--outputs and --threshold are required");
        std::vector<std::string> rows;
        std::string line;
        while (std::getline(std::cin, line)) {
            if (!line.empty() && line.back() == '\r') line.pop_back();
            if (line.empty()) continue;
            if (rows.size() == gt_width::max_columns || line.size() > gt_width::max_columns)
                throw std::invalid_argument("matrix exceeds 54 rows or 54 columns");
            rows.push_back(line);
        }
        if (std::cin.bad()) throw std::runtime_error("could not read input matrix");
        const gt_width::Matrix matrix(rows, k);
        const auto result = gt_width::decide(matrix, width, limits);
        std::string_view status = "UNKNOWN";
        if (result.status == gt_width::Status::yes) status = "YES";
        if (result.status == gt_width::Status::no) status = "NO";
        std::cout << "{\"status\":\"" << status << "\",\"threshold\":" << width
                  << ",\"visited_states\":" << result.visited_states
                  << ",\"cpu_seconds\":" << std::setprecision(8) << result.cpu_seconds;
        if (!result.limit.empty()) std::cout << ",\"limit\":\"" << result.limit << "\"";
        if (result.status == gt_width::Status::yes) {
            std::cout << ",\"width_of_order\":" << result.width_of_order << ",\"order_1based\":[";
            for (std::size_t i = 0; i < result.order.size(); ++i) {
                if (i) std::cout << ',';
                std::cout << result.order[i] + 1;
            }
            std::cout << ']';
        }
        std::cout << "}\n";
        return 0;
    } catch (const std::invalid_argument& error) {
        std::cerr << error.what() << '\n' << usage;
        return 2;
    } catch (const std::out_of_range& error) {
        std::cerr << error.what() << '\n' << usage;
        return 2;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
