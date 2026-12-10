"""Derive isolated unit-check projective-feasibility pruning from reviewed layers."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;origin=BASE/'marked_layers'
s=(origin/'marked_code_canonical.cpp').read_text().replace('namespace d2_layers','namespace d2_projective')
h=(origin/'marked_code_canonical.hpp').read_text().replace('namespace d2_layers','namespace d2_projective')
h=h.replace('struct IsotropicOrbitLevel {','struct IsotropicOrbitLevel {\n  ExactCount pruned_extension_orbit_attempts = 0;')
anchor='  IsotropicOrbitLevel result;\n  result.dimension = dimension;'
assert s.count(anchor)==1
s=s.replace(anchor,'''  if (label_space.stabilizer_basis.size()!=1 ||
      label_space.stabilizer_basis.front() != (Mask{1} << label_space.points.size())-1)
    throw std::invalid_argument("Projective-feasibility prototype requires the unit check");
  IsotropicOrbitLevel result;
  result.dimension = dimension;''')
s=s.replace('    struct WorkerResult {','    struct WorkerResult {\n      ExactCount pruned_extension_orbit_attempts = 0;')
anchor='''            const CubicExtensionSignature extension_signature(
                parent_label_rows);'''
assert s.count(anchor)==1
s=s.replace(anchor,'''            // A child can first acquire a weight-two word only from its new
            // coset modulo the full parent R. For an admissible extension,
            // such a pair must already have identical parent columns.
            auto full_parent = label_space.stabilizer_basis;
            full_parent.insert(full_parent.end(), parent_label_rows.begin(), parent_label_rows.end());
            full_parent = rref_basis(full_parent);
            std::vector<Mask> columns(label_space.points.size(), 0);
            for (unsigned j=0;j<columns.size();++j)
              for (unsigned i=0;i<parent_label_rows.size();++i)
                columns[j] |= ((parent_label_rows[i] >> j) & 1) << i;
            std::unordered_set<Mask> forbidden_cosets;
            for (unsigned i=0;i<columns.size();++i)
              for (unsigned j=i+1;j<columns.size();++j) {
                if (columns[i]!=columns[j]) continue;
                const auto reduced=reduce_vector((Mask{1}<<i)^(Mask{1}<<j),full_parent);
                if (!reduced) throw std::logic_error("A retained parent contains a weight-two word");
                forbidden_cosets.insert(reduced);
              }
            const CubicExtensionSignature extension_signature(
                parent_label_rows);''')
anchor='''            for (const auto representative : vector_representatives) {
              std::vector<Mask> label_rows;'''
assert s.count(anchor)==1
s=s.replace(anchor,'''            for (const auto representative : vector_representatives) {
              if (!forbidden_cosets.empty()) {
                const auto physical_extension=linear_combination(representative,extension_label_lifts);
                if (forbidden_cosets.contains(reduce_vector(physical_extension,full_parent))) {
                  ++local.pruned_extension_orbit_attempts;
                  continue;
                }
              }
              std::vector<Mask> label_rows;''')
anchor='''      result.parent_orbits += local.streamed_pair_parents;'''
assert s.count(anchor)==1
s=s.replace(anchor,'''      result.pruned_extension_orbit_attempts += local.pruned_extension_orbit_attempts;
      result.parent_orbits += local.streamed_pair_parents;''')
(HERE/'marked_code_canonical.cpp').write_text(s);(HERE/'marked_code_canonical.hpp').write_text(h)
w=(origin/'raw_worker_layers.cpp').read_text().replace('d2_layers::','d2_projective::')
w=w.replace('if (n < 1 || n > 28 || maximum_q < 1 || maximum_q > 13)','if (n < 8 || n > 28 || n%2 || maximum_q < 1 || maximum_q > 13)')
anchor='''        const auto space=label_space(n,checks);'''
w=w.replace(anchor,'''        if (checks.size()!=1 || checks.front()!=(Mask{1}<<n)-1)
            throw std::runtime_error("Projective-feasibility prototype supports unit-check H only");
        const auto space=label_space(n,checks);
        d2_exact::ExactCount last_pruned_count=0;''')
w=w.replace('        const unsigned q=level.dimension;', '        const unsigned q=level.dimension;\n        last_pruned_count=level.pruned_extension_orbit_attempts;')
w=w.replace('            empty.dimension=q;', '            empty.dimension=q;\n            empty.pruned_extension_orbit_attempts=last_pruned_count;')
anchor='''        std::cout << "{\\"kind\\":\\"census\\",\\"mode\\":\\"" << mode << "\\",\\"n\\":" << n << ",\\"k\\":" << q'''
assert w.count(anchor)==1
start=w.index(anchor);end=w.index('\n\n        };',start)
w=w[:start]+'''        // Full weighted counts are a separate analytic symplectic fact, not
        // counts from this pruned traversal. No full orbit count is claimed.
        const unsigned m=(n-2)/2;
        d2_exact::ExactCount analytic=0;
        if (q<=m) {
            d2_exact::ExactCount numerator=1,denominator=1;
            for (unsigned i=0;i<q;++i) {
                numerator=numerator*d2_exact::ExactCount((Mask{1}<<(2*m-i))-(Mask{1}<<i));
                denominator=denominator*d2_exact::ExactCount((Mask{1}<<q)-(Mask{1}<<i));
            }
            if (numerator%denominator!=0) throw std::logic_error("Nonintegral symplectic formula");
            analytic=numerator/denominator;
        }
        std::cout << "{\\"kind\\":\\"projective_census\\",\\"schema\\":\\"d2-projective-feasible-census-v1\\",\\"mode\\":\\"projective-orbits\\",\\"n\\":" << n << ",\\"k\\":" << q
                  << ",\\"r\\":" << checks.size() << ",\\"quotient_dimension\\":" << space.quotient_dimension()
                  << ",\\"retained_predicate\\":\\"R contains no weight-two word\\",\\"projective_domain_complete\\":true"
                  << ",\\"retained_representatives\\":" << seen << ",\\"weighted_retained_subspaces\\":" << level.weighted_subspace_count
                  << ",\\"pruned_extension_orbit_attempts_cumulative\\":" << level.pruned_extension_orbit_attempts
                  << ",\\"full_isotropic_orbit_count\\":null,\\"analytic_full_weighted_isotropic_subspaces\\":" << analytic
                  << ",\\"weighted_projective\\":" << weighted_projective << ",\\"weighted_nonzero\\":" << weighted_nonzero
                  << ",\\"projective_representatives\\":" << projective << ",\\"nonzero_representatives\\":" << nonzero << "}\\n" << std::flush;'''+w[end:]
(HERE/'raw_worker_projective.cpp').write_text(w)
(HERE/'origin-manifest.json').write_text(json.dumps({str(p.relative_to(BASE)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [origin/'marked_code_canonical.cpp',origin/'marked_code_canonical.hpp',origin/'raw_worker_layers.cpp',Path(__file__)]},indent=2)+'\n')
