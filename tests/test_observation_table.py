"""
Tests for ObservationTable._decompose, the recursive descent that finds the
deepest s in Omega(S) \\ S inside a counterexample tree.

Run from the learning-cfg/ directory:
    python -m unittest tests.test_observation_table

These tests also pin down the apply_context semantics implicitly used by
_decompose (the outer accumulated context wraps the inner shell).
"""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from base.tree import Tree, TreeSymbol, Context, context_node
from base.alphabet import RankedAlphabet
from tree_automata_extraction.observation_table import ObservationTable


# ---------------------------------------------------------------------------
# Tree construction helpers (Dyck-1 over push '(', pop ')', leaf 'sq')
# ---------------------------------------------------------------------------

PUSH = TreeSymbol("(", 2)   # binary push
POP = TreeSymbol(")", 1)    # unary pop
LEAF = TreeSymbol("sq", 0)  # leaf

ALPHABET = RankedAlphabet({PUSH, POP, LEAF}, name="dyck1-test")


def leaf():
    return Tree(LEAF, [])


def pop_of(child):
    return Tree(POP, [child])


def push_of(left, right):
    return Tree(PUSH, [left, right])


# ---------------------------------------------------------------------------

class DecomposeTests(unittest.TestCase):
    """
    Three scenarios for ObservationTable._decompose:
      1. counterexample whose root is already in Omega(S) \\ S,
      2. counterexample requiring at least one descent step,
      3. subtree-closure-violation corner case (verifies the stricter guards
         on lines 1 and 4 of the §3.3 pseudocode).
    """

    def setUp(self):
        self.table = ObservationTable(ALPHABET)

    def _identity(self):
        return Context(context_node)

    def test_root_is_omega_minus_S(self):
        """
        With S = {leaf, pop(leaf)} and counterexample push(leaf, pop(leaf)),
        the root has both children in S and is itself not in S, so Decompose
        should return (identity_context, root).
        """
        l = leaf()
        p = pop_of(leaf())
        self.table.S = {l, p}
        counterexample = push_of(leaf(), pop_of(leaf()))

        result = self.table._decompose(counterexample, self._identity())

        self.assertIsNotNone(result)
        c, s = result
        self.assertEqual(s, counterexample)
        # identity context: filling its hole with s gives back s
        self.assertEqual(s.apply_context(c), counterexample)

    def test_descent_required(self):
        """
        With S = {leaf} and counterexample push(leaf, pop(leaf)), the descent
        must reach pop(leaf): its only child is in S, and pop(leaf) itself is
        not in S. The accumulated context wraps it as push(leaf, [.]).
        """
        self.table.S = {leaf()}
        counterexample = push_of(leaf(), pop_of(leaf()))

        result = self.table._decompose(counterexample, self._identity())

        self.assertIsNotNone(result)
        c, s = result
        self.assertEqual(s, pop_of(leaf()))
        # The reconstructed tree must equal the original counterexample.
        self.assertEqual(s.apply_context(c), counterexample)

    def test_subtree_closure_violation_returns_none(self):
        """
        Stricter-guard regression test (matches §3.3's line-1 and line-4 guards):
        if every node of the counterexample is in S — including the root — there
        is no s in Omega(S) \\ S to find, and Decompose must return None rather
        than (incorrectly) returning a tree already in S.

        Construct: S contains {leaf, pop(leaf), push(leaf, pop(leaf))} and the
        counterexample IS push(leaf, pop(leaf)) itself.
        """
        l = leaf()
        p = pop_of(leaf())
        root = push_of(leaf(), pop_of(leaf()))
        self.table.S = {l, p, root}

        result = self.table._decompose(root, self._identity())

        self.assertIsNone(
            result,
            "Decompose must return None when no Omega(S)\\S node exists in t; "
            "returning t itself would mis-feed Extend's case split."
        )


if __name__ == "__main__":
    unittest.main()
