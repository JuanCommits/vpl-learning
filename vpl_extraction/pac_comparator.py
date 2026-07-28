from math import ceil, log
from base.vpl_star_comparator import VPLStarComparator
from vpl_extraction.vpl_star_oracle import VPLStarOracle
from vpl_extraction.leakage_detector import LeakageDetector, LeakageReport
from utils.non_bparse_sampler import NonBParseSampler, MalformationType
from base.alphabet import VPAlphabet
from utils.encoding import vpalphabet_2_ranked
from tree_automata.tree_generator import TreeGenerator
from tree_automata.tree_automata import TreeAutomata


class PACComparator(VPLStarComparator):
    """
    PAC-based equivalence query for VPL*.

    Each call to get_counter_example does two things:

    1. BParse counterexample search: samples n_bparse trees from the ranked alphabet
       and returns the first tree where hypothesis ≠ oracle (restricted to T(BParse)).
       PAC guarantee: if the hypothesis has BParse-error > ε, a counterexample is found
       with probability ≥ 1 - δ per call. Required: n_bparse ≥ (1/ε) ln(1/δ).

    2. Non-BParse leakage collection: samples n_non_bparse_per_call non-BParse sequences
       (stratified by malformation type) and queries the target directly, bypassing the
       BParse gate. Witnesses are accumulated in a LeakageDetector across all EQ calls.
       Non-BParse witnesses are never fed back to TL* as counterexamples.

    After learning, call leakage_report to get the full leakage analysis.
    """

    def __init__(
        self,
        alphabet: VPAlphabet,
        epsilon: float = 0.05,
        delta: float = 0.05,
        max_depth: int = 8,
        n_non_bparse_per_call: int | None = None,
    ):
        self.epsilon = epsilon
        self.delta = delta
        self.max_depth = max_depth
        self.eq_count = 0

        # EQ samples trees directly over the ranked alphabet; it does NOT
        # sample sequences and lift via seq^{-1}. This is required for the
        # raw policy: outside T(BParse) the seq map is many-to-one, so the
        # lift is not well-defined. Sampling trees uniformly works under both
        # the gated and raw policies and keeps the comparator policy-agnostic.
        self.generator = TreeGenerator(vpalphabet_2_ranked(alphabet))
        self.sampler = NonBParseSampler(alphabet, max_depth)
        self.detector = LeakageDetector(delta)

        self.n_bparse = ceil((1 / epsilon) * log(1 / delta))
        self.n_non_bparse = (
            n_non_bparse_per_call
            if n_non_bparse_per_call is not None
            else ceil((1 / epsilon) * log(1 / delta))
        )

    def get_counter_example(self, tree_automata: TreeAutomata, oracle: VPLStarOracle):
        self.eq_count += 1
        counterexample = self._search_bparse_counterexample(tree_automata, oracle)
        self._collect_leakage(oracle)
        return counterexample

    def _search_bparse_counterexample(self, tree_automata: TreeAutomata, oracle: VPLStarOracle):
        trees = self.generator.generate_trees(self.n_bparse, self.max_depth)
        for tree in trees:
            if oracle.is_accepted(tree) != tree_automata.is_accepted(tree):
                return tree
        return None

    def _collect_leakage(self, oracle: VPLStarOracle):
        """
        Sample non-BParse sequences stratified by malformation type and record results.
        Budget is split evenly across the four types; any remainder goes to RANDOM.
        """
        n_each = max(1, self.n_non_bparse // 4)
        remainder = self.n_non_bparse - n_each * 4

        batches = [
            (self.sampler.sample_excess_open(n_each),          MalformationType.EXCESS_OPEN),
            (self.sampler.sample_excess_close(n_each),         MalformationType.EXCESS_CLOSE),
            (self.sampler.sample_type_mismatch(n_each),        MalformationType.TYPE_MISMATCH),
            (self.sampler.sample_random(n_each + remainder),   MalformationType.RANDOM),
        ]

        for sequences, malformation_type in batches:
            self.detector.record_batch(
                sequences,
                target_accepts_fn=oracle.is_accepted_raw,
                malformation_type=malformation_type,
            )

    @property
    def leakage_report(self) -> LeakageReport:
        return self.detector.generate_report()
