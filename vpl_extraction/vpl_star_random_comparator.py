from math import ceil, log
from base.vpl_star_comparator import VPLStarComparator
from vpl_extraction.vpl_star_oracle import VPLStarOracle
from base.alphabet import VPAlphabet
from utils.encoding import vpalphabet_2_ranked
from tree_automata.tree_generator import TreeGenerator
from tree_automata.tree_automata import TreeAutomata
from vpl_extraction.leakage_detector import LeakageDetector, LeakageReport
from utils.non_bparse_sampler import NonBParseSampler, MalformationType

class VPLRandomComparator(VPLStarComparator):
    """
    A comparator for VPLs that uses a random sequence of symbols to compare two automata.
    """
    
    def __init__(self, alphabet: VPAlphabet, random_trees: int = 100, max_depth: int = 6, delta: float = 0.05, n_non_bparse_per_call: int = 1000):
        self.eq_count = 0
        self.random_trees = random_trees
        self.max_depth = max_depth
        self.vpa_alphabet = alphabet
        self.generator = TreeGenerator(vpalphabet_2_ranked(alphabet))
        self.sampler = NonBParseSampler(alphabet, max_depth)
        self.detector = LeakageDetector(delta)
        self.n_non_bparse = n_non_bparse_per_call


    def get_counter_example(self, tree_automata: TreeAutomata, oracle: VPLStarOracle) -> str | None:
        """
        Get a counter example from the oracle by generating random words.
        """
        self.eq_count += 1
        trees = self.generator.generate_trees(self.random_trees, self.max_depth)
        counterexample = None
        for tree in trees:
            # If the tree is accepted by the oracle but not by the tree automata
            if oracle.is_accepted(tree) != tree_automata.is_accepted(tree):
                counterexample = tree
                break
    
        self._collect_leakage(oracle)
        # If no counter example was found
        return counterexample
    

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