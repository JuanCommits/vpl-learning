import random
from base.alphabet import VPAlphabet
from utils.encoding import tree_2_sequence, is_in_bparse, vpalphabet_2_ranked
from tree_automata.tree_generator import TreeGenerator


class MalformationType:
    EXCESS_OPEN = "excess_open"
    EXCESS_CLOSE = "excess_close"
    TYPE_MISMATCH = "type_mismatch"
    RANDOM = "random"


def classify_malformation(sequence: str, alphabet: VPAlphabet) -> str:
    push_syms = alphabet.get_push_symbols()
    pop_syms = alphabet.get_pop_symbols()
    balance = 0
    went_negative = False
    for char in sequence:
        if char in push_syms:
            balance += 1
        elif char in pop_syms:
            balance -= 1
        if balance < 0:
            went_negative = True
    if went_negative:
        return MalformationType.EXCESS_CLOSE
    if balance > 0:
        return MalformationType.EXCESS_OPEN
    return MalformationType.RANDOM


class NonBParseSampler:
    """
    Generates non-BParse sequences for leakage detection in VPL*.

    Two sampling strategies:
      - Random: generate random trees via TreeGenerator, keep those whose sequence
        seq(t) is not in BParse.
      - Corruption-based (typed): generate a valid BParse sequence, then apply a
        targeted mutation to produce a specific malformation type.

    The corruption approach is more informative for characterization because it lets
    us measure acceptance rates per malformation category.
    """

    def __init__(self, alphabet: VPAlphabet, max_depth: int = 6):
        self.alphabet = alphabet
        self.max_depth = max_depth
        self.generator = TreeGenerator(vpalphabet_2_ranked(alphabet))

    # ------------------------------------------------------------------
    # BParse sequence generator (used internally for corruption)
    # ------------------------------------------------------------------

    def _generate_bparse_sequence(self, max_depth: int) -> str:
        """Generate a random well-formed sequence by recursive derivation from G_Σ."""
        if max_depth == 0 or random.random() < 0.3:
            return ""

        push_syms = list(self.alphabet.push_symbols)
        pop_syms = list(self.alphabet.pop_symbols)
        int_syms = list(self.alphabet.int_symbols)

        choices = ["epsilon"]
        if int_syms:
            choices.append("int")
        if push_syms and pop_syms:
            choices.append("push_pop")

        choice = random.choice(choices)

        if choice == "epsilon":
            return ""
        elif choice == "int":
            c = random.choice(int_syms)
            return c + self._generate_bparse_sequence(max_depth - 1)
        else:
            a = random.choice(push_syms)
            r = random.choice(pop_syms)
            inner = self._generate_bparse_sequence(max_depth - 1)
            rest = self._generate_bparse_sequence(max_depth - 1)
            return a + inner + r + rest

    # ------------------------------------------------------------------
    # Typed samplers
    # ------------------------------------------------------------------

    def sample_random(self, n: int) -> list[str]:
        """
        Generate non-BParse sequences by filtering random trees.
        Generates up to 10*n trees and returns the first n non-BParse ones found.
        """
        results = []
        for _ in range(n * 10):
            if len(results) == n:
                break
            tree = self.generator.generate_tree(self.max_depth)
            seq = tree_2_sequence(tree, self.alphabet)
            if not is_in_bparse(seq, self.alphabet):
                results.append(seq)
        return results

    def sample_excess_open(self, n: int) -> list[str]:
        """
        Generate sequences with more calls than returns.
        Strategy: take a BParse sequence and append one call symbol.
        """
        push_syms = list(self.alphabet.push_symbols)
        if not push_syms:
            return []
        results = []
        for _ in range(n):
            base = self._generate_bparse_sequence(self.max_depth)
            push = random.choice(push_syms)
            results.append(base + push)
        return results

    def sample_excess_close(self, n: int) -> list[str]:
        """
        Generate sequences with more returns than calls.
        Strategy: take a BParse sequence and prepend one return symbol.
        """
        pop_syms = list(self.alphabet.pop_symbols)
        if not pop_syms:
            return []
        results = []
        for _ in range(n):
            base = self._generate_bparse_sequence(self.max_depth)
            pop = random.choice(pop_syms)
            results.append(pop + base)
        return results

    def sample_type_mismatch(self, n: int) -> list[str]:
        """
        Generate sequences that are count-balanced but have mismatched bracket types.
        Only meaningful for alphabets with multiple push/pop symbol pairs.
        Strategy: take a BParse sequence, pick a return position, swap it for
        a different return symbol.
        """
        pop_syms = list(self.alphabet.pop_symbols)
        if len(pop_syms) < 2:
            return []

        results = []
        attempts = 0
        while len(results) < n and attempts < n * 10:
            attempts += 1
            base = self._generate_bparse_sequence(self.max_depth)
            if not base:
                continue
            positions = [i for i, c in enumerate(base) if c in pop_syms]
            if not positions:
                continue
            pos = random.choice(positions)
            original = base[pos]
            alternatives = [s for s in pop_syms if s != original]
            replacement = random.choice(alternatives)
            mutated = base[:pos] + replacement + base[pos + 1:]
            if not is_in_bparse(mutated, self.alphabet):
                results.append(mutated)

        return results

    def sample_by_type(self, n_per_type: int) -> dict[str, list[str]]:
        """Sample n_per_type sequences for each malformation category."""
        return {
            MalformationType.EXCESS_OPEN:  self.sample_excess_open(n_per_type),
            MalformationType.EXCESS_CLOSE: self.sample_excess_close(n_per_type),
            MalformationType.TYPE_MISMATCH: self.sample_type_mismatch(n_per_type),
            MalformationType.RANDOM:       self.sample_random(n_per_type),
        }
