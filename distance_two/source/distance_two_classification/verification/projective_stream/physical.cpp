#include <algorithm>
#include <bit>
#include <cstdint>
#include <iostream>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

using Wide = unsigned __int128;

template<class Word> unsigned low_rank(std::vector<Word> rows, unsigned width) {
  unsigned rank = 0;
  for (unsigned bit = 0; bit < width; ++bit) {
    auto pivot = rank;
    while (pivot < rows.size() && !(rows[pivot] & (Word(1) << bit))) ++pivot;
    if (pivot == rows.size()) continue;
    std::swap(rows[rank], rows[pivot]);
    for (unsigned i = rank + 1; i < rows.size(); ++i)
      if (rows[i] & (Word(1) << bit)) rows[i] ^= rows[rank];
    ++rank;
  }
  return rank;
}

int main(int argc, char** argv) {
  try {
    if (argc != 3) throw std::runtime_error("expected n and k");
    unsigned n = std::stoul(argv[1]), k = std::stoul(argv[2]);
    if (n < 4 || n > 32 || (n % 2) || k < 1 || k > 15 || k >= n/2)
      throw std::runtime_error("unsupported physical domain");
    uint64_t unit = (uint64_t(1) << n) - 1;
    std::string line;
    while (std::getline(std::cin, line)) {
      std::istringstream input(line);
      std::vector<uint64_t> rows;
      uint64_t word;
      while (input >> word) rows.push_back(word);
      if (!input.eof() || rows.size() != k) throw std::runtime_error("bad input row");
      for (auto x : rows) if (x > unit || (std::popcount(x) & 1))
        throw std::runtime_error("invalid physical mask or parity");
      for (unsigned i = 0; i < k; ++i) for (unsigned j = i+1; j < k; ++j)
        if (std::popcount(rows[i] & rows[j]) & 1) throw std::runtime_error("not isotropic");
      auto full = rows; full.push_back(unit);
      if (low_rank(full, n) != k+1) throw std::runtime_error("dependent physical rows");
      std::vector<unsigned> columns(n);
      for (unsigned j = 0; j < n; ++j) for (unsigned i = 0; i < k; ++i)
        columns[j] |= unsigned((rows[i] >> j) & 1) << i;
      if (std::set<unsigned>(columns.begin(), columns.end()).size() != n)
        throw std::runtime_error("nonprojective physical matrix");
      std::set<unsigned> differences;
      for (unsigned i = 0; i < n; ++i) for (unsigned j = i+1; j < n; ++j)
        differences.insert(columns[i] ^ columns[j]);
      std::vector<Wide> contractions(k);
      for (unsigned a = 0; a < k; ++a) {
        unsigned bit = 0;
        for (unsigned b = 0; b < k; ++b) for (unsigned c = b; c < k; ++c, ++bit)
          if (std::popcount(rows[a] & rows[b] & rows[c]) & 1)
            contractions[a] |= Wide(1) << bit;
      }
      std::cout << low_rank(contractions, k*(k+1)/2) << ' '
                << ((1u << k)-1-differences.size()) << '\n';
    }
  } catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
  }
}
