# Exact alternating-form saturation and its Pareto consequence

The immutable `audit-through8.json` certifies all alternating trilinear forms on
binary vector spaces of dimension at most eight. `audit-through9.json` is an
honest nonsaturation result for the next dimension. Neither is a full physical
protocol census or an ordinary logical-task receipt.

For each previously certified radical-free output, `groups.cpp` builds a graph
with all nonzero primal vectors, all nonzero dual vectors, one separately colored
zero dual, evaluation edges, and one contraction vertex for every unordered pair
of distinct primal vectors. A contraction vertex joins its two primal arguments
and the dual vector T(a,b,-). Diagonal contractions vanish for alternating forms.
The evaluation subgraph forces a primal permutation to be linear and the dual
permutation to be its contragredient: pairing with every dual separates vectors,
and preserves addition. Contraction vertices then impose precisely preservation
of T. Every such linear automorphism extends uniquely to the graph; there is no
gadget kernel. Consequently its graph automorphism order is exactly |Aut(T)|.

Bliss uses exact GMP orders. The independent coefficient code replays every
canonical basis and every returned generator. `schreier.py` additionally computes
the order of the generated matrix group independently by deterministic Schreier
closure along the ordered vector basis. Its stabilizer orbit lengths multiply
to the same orders in all 31 classes through eight and all 311 classes through
nine. The complete faithful graph canonical words are distinct for every listed
output of the same dimension. Changed-basis controls preserve these words and
the group orders. The build, libraries, algebra, prior frontier and its exact
certification are hash-bound in the two audit layers.

Let M_q be the sum of |GL(q,2)|/|Aut(T)| over these distinct radical-free
q-dimensional classes. Every alternating form on F_2^k has a unique radical K.
If dim(F_2^k/K)=q, it is the pullback of a unique radical-free form on that
quotient. The number of choices of K is the binary Gaussian coefficient [k q]_2.
Thus the represented mass is

    1 + sum_{q=1}^k [k q]_2 M_q.

The initial 1 is the zero form. There are exactly 2^(binomial(k,3)) alternating
forms in total. Equality holds for every k<=8. The nonzero radical-free class
counts are 1,1,3,6,20 at q=3,5,6,7,8; all other q<=8 have none.

At k=9, the 280 already known radical-free q9 classes do not exhaust the space:

    total       19,342,813,113,834,066,795,298,816
    represented 17,807,297,139,552,904,772,386,816
    residual     1,535,515,974,281,162,022,912,000.

No blanket k9 exclusion follows from those witnesses.

For the protocol application, suppose the check space H contains the unit vector
and physical logical dimension k<=8. The check constraints imply T(x,x,y)=0,
so its output tensor is alternating. Its intrinsic nonzero tensor has dimension
q<=k and hence is one of the listed classes. Each has a certified distance-two
witness at n<=27 with N=w=q+1. Any full-support distance-at-least-two protocol
has N=k+r>=k+1 and w>=k+1: deleting the last input coordinate does not lower the
rank of the physical row space R, since e_j cannot belong to R orthogonal to the
nonzero check column. At that rotation cut the prefix R rank is N and the suffix
H rank is one, giving width N+1-r=k+1. Therefore every such new protocol at
n>=28 is Pareto dominated by a known witness. Zero-output protocols remain
excluded by the original scientific scope.

This proves a Pareto exclusion for H containing the unit at any rank, not only
rank-one H. It does not assert that physical candidate spaces are absent or
invent their census. Without the unit condition, the tensor need not alternate.
An alternating tensor of intrinsic dimension <=8 at any larger physical k is
also dominated once alternation is independently established.
