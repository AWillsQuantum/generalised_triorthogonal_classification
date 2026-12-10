// Evaluate the pinned physical checker on disjoint ordinal intervals and deliver ranks in source order.
#include <cstdlib>
#include <deque>
#include <future>

class OrderedPhysical {
    using Histogram = std::array<std::uint64_t,16>;
    struct Batch {
        std::vector<unsigned char> ranks;
        Histogram histogram{};
    };
    static constexpr std::size_t block = 8192;
    unsigned n, k, workers;
    Histogram& histogram;
    std::ofstream& output;
    std::vector<Key> filling;
    std::deque<std::future<Batch>> running;

    static unsigned concurrency() {
        const char* requested = std::getenv("D2_AUDIT_THREADS");
        if (!requested) return 1;
        const auto total = argument(requested);
        if (total < 1 || total > 64) throw std::runtime_error("Expected 1..64 audit threads");
        if (const char* cpus = std::getenv("SLURM_CPUS_PER_TASK")) {
            if (total > argument(cpus)) throw std::runtime_error("More audit threads than allocated task CPUs");
        }
        return static_cast<unsigned>(total);
    }
    static Batch evaluate(const std::vector<Key>& keys, unsigned n, unsigned k) {
        Batch batch;
        batch.ranks.reserve(keys.size());
        for (const auto& key : keys) {
            const auto q = physical(key,n,k);
            if (q > k) throw std::logic_error("Physical rank exceeds logical dimension");
            ++batch.histogram[q];
            batch.ranks.push_back(static_cast<unsigned char>(q));
        }
        return batch;
    }
    void emit(const Batch& batch) {
        for (unsigned i=0;i<histogram.size();++i) {
            if (batch.histogram[i] > std::numeric_limits<std::uint64_t>::max()-histogram[i])
                throw std::runtime_error("Histogram exceeds uint64 bound");
            histogram[i] += batch.histogram[i];
        }
        if (output.is_open()) {
            output.write(reinterpret_cast<const char*>(batch.ranks.data()),batch.ranks.size());
            if (!output) throw std::runtime_error("Rank sidecar write failed");
        }
    }
    void oldest() {
        emit(running.front().get());
        running.pop_front();
    }
    void schedule() {
        if (filling.empty()) return;
        if (workers == 0) {
            emit(evaluate(filling,n,k));
            filling.clear();
            return;
        }
        if (running.size() == workers) oldest();
        running.emplace_back(std::async(std::launch::async,
            [keys=std::move(filling), nn=n, kk=k] { return evaluate(keys,nn,kk); }));
        filling = {};
        filling.reserve(block);
    }
public:
    OrderedPhysical(unsigned n, unsigned k, Histogram& histogram, std::ofstream& output)
        : n(n), k(k), workers(concurrency()-1), histogram(histogram), output(output) {
        filling.reserve(block);
    }
    void add(const Key& key) {
        filling.push_back(key);
        if (filling.size() == block) schedule();
    }
    void finish() {
        schedule();
        while (!running.empty()) oldest();
    }
};
