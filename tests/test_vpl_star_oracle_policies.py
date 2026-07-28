"""
Tests for the three MQ policies of ``VPLStarOracle``: gated / raw / hybrid.

Pins down the A/B/C truth table (thesis Chapter 5, the BParse gate):

  class             | gated | raw           | hybrid
  ------------------+-------+---------------+-------
  A: tree ∈ T_BParse| T(w)  | T(w)          | T(w)
  B: tree ∉ T_BParse| False | T(w)          | False
     yield ∈ BParse |       |               |
  C: tree ∉ T_BParse| False | T(w)          | T(w)
     yield ∉ BParse |       |               |

Run from the learning-cfg/ directory:
    python -m unittest tests.test_vpl_star_oracle_policies
"""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from base.tree import Tree, TreeSymbol, empty_tree
from base.alphabet import VPAlphabet
from base.vpl import VPL
from examples.dyck1 import Dyck1
from vpl_extraction.vpl_star_oracle import VPLStarOracle, GATED, RAW, HYBRID
from vpl_extraction.leakage_detector import LeakageDetector
from utils.non_bparse_sampler import MalformationType


PUSH = TreeSymbol("(", 2)
POP = TreeSymbol(")", 1)


def _t_class_A() -> Tree:
    """BParse-shaped: push with right child a pop-wrapper. Yield "()" ∈ BParse."""
    return Tree(PUSH, [empty_tree, Tree(POP, [empty_tree])])


def _t_class_B() -> Tree:
    """Push with pop on the LEFT — not in T_BParse, but yield "()" ∈ BParse."""
    return Tree(PUSH, [Tree(POP, [empty_tree]), empty_tree])


def _t_class_C() -> Tree:
    """A bare pop wrapper. Yield ")" ∉ BParse."""
    return Tree(POP, [empty_tree])


class _LeakyTarget(VPL):
    """A toy VPL that accepts ``()`` AND the non-BParse string ``)`` — pure
    leakage on the C-class string, so hybrid and raw can be distinguished
    from gated on class C."""

    def __init__(self):
        super().__init__(
            VPAlphabet(
                push_symbols={"(", "["},
                pop_symbols={")", "]"},
                int_symbols={"a", "b", "c"},
                name="LeakyDyck",
            )
        )

    def is_accepted(self, sequence: str) -> bool:
        return sequence in {"()", ")"}


class PolicyTruthTableTests(unittest.TestCase):
    def setUp(self):
        self.target = Dyck1()
        self.tA = _t_class_A()
        self.tB = _t_class_B()
        self.tC = _t_class_C()

    def test_class_A_all_policies_return_target_label(self):
        for policy in (GATED, RAW, HYBRID):
            with self.subTest(policy=policy):
                oracle = VPLStarOracle(self.target, policy=policy)
                self.assertTrue(oracle.is_accepted(self.tA))

    def test_class_B_gated_and_hybrid_zero_raw_passes_through(self):
        # Dyck1 accepts "()" so raw returns True; gated and hybrid drop it.
        gated = VPLStarOracle(self.target, policy=GATED)
        raw = VPLStarOracle(self.target, policy=RAW)
        hybrid = VPLStarOracle(self.target, policy=HYBRID)
        self.assertFalse(gated.is_accepted(self.tB))
        self.assertTrue(raw.is_accepted(self.tB))
        self.assertFalse(hybrid.is_accepted(self.tB))

    def test_class_C_with_non_leaky_target_all_policies_false(self):
        # Dyck1 rejects ")", so every policy returns False on class C.
        for policy in (GATED, RAW, HYBRID):
            with self.subTest(policy=policy):
                oracle = VPLStarOracle(self.target, policy=policy)
                self.assertFalse(oracle.is_accepted(self.tC))

    def test_class_C_with_leaky_target_separates_gated_from_raw_and_hybrid(self):
        # Leaky target accepts ")" — gated drops it, raw and hybrid surface it.
        leaky = _LeakyTarget()
        tC = _t_class_C()
        self.assertFalse(VPLStarOracle(leaky, policy=GATED).is_accepted(tC))
        self.assertTrue(VPLStarOracle(leaky, policy=RAW).is_accepted(tC))
        self.assertTrue(VPLStarOracle(leaky, policy=HYBRID).is_accepted(tC))


class MQLeakageDetectionTests(unittest.TestCase):
    """
    Whenever ``mq_leakage_detector`` is set, every MQ on a tree outside
    T_BParse whose yield is also outside BParse and that the target accepts
    should produce exactly one witness. Class A and class B trees must never
    produce a witness, regardless of policy. The MQ return value must not
    change.
    """

    def _detector(self):
        return LeakageDetector(delta=0.05)

    # Class A: tree ∈ T_BParse → never a witness (we don't enter the branch).
    def test_class_A_never_records_witness(self):
        for policy in (GATED, RAW, HYBRID):
            with self.subTest(policy=policy):
                det = self._detector()
                oracle = VPLStarOracle(
                    Dyck1(), policy=policy, mq_leakage_detector=det,
                )
                oracle.is_accepted(_t_class_A())
                self.assertEqual(det._total_sampled, 0)
                self.assertEqual(det._witnesses, [])

    # Class B: yield ∈ BParse → never a witness (collision case).
    def test_class_B_never_records_witness(self):
        # _LeakyTarget accepts "()" so a naive tree-only check would flag a
        # witness here — pinning down that the sequence-level gate suppresses it.
        for policy in (GATED, RAW, HYBRID):
            with self.subTest(policy=policy):
                det = self._detector()
                oracle = VPLStarOracle(
                    _LeakyTarget(), policy=policy, mq_leakage_detector=det,
                )
                oracle.is_accepted(_t_class_B())
                self.assertEqual(det._total_sampled, 0)
                self.assertEqual(det._witnesses, [])

    # Class C: yield ∉ BParse, target accepts → exactly one witness recorded;
    # MQ return value is the policy-defined value, NOT the witness flag.
    def test_class_C_leaky_target_records_witness_under_every_policy(self):
        expected_mq = {GATED: False, RAW: True, HYBRID: True}
        for policy in (GATED, RAW, HYBRID):
            with self.subTest(policy=policy):
                det = self._detector()
                oracle = VPLStarOracle(
                    _LeakyTarget(), policy=policy, mq_leakage_detector=det,
                )
                got = oracle.is_accepted(_t_class_C())
                self.assertEqual(got, expected_mq[policy])
                self.assertEqual(det._total_sampled, 1)
                self.assertEqual(len(det._witnesses), 1)
                self.assertEqual(det._witnesses[0].sequence, ")")
                self.assertEqual(
                    det._witnesses[0].malformation_type,
                    MalformationType.EXCESS_CLOSE,
                )

    # Class C with non-leaky target: still sampled (denominator++), no witness.
    def test_class_C_non_leaky_target_samples_no_witness(self):
        for policy in (GATED, RAW, HYBRID):
            with self.subTest(policy=policy):
                det = self._detector()
                oracle = VPLStarOracle(
                    Dyck1(), policy=policy, mq_leakage_detector=det,
                )
                self.assertFalse(oracle.is_accepted(_t_class_C()))
                self.assertEqual(det._total_sampled, 1)
                self.assertEqual(det._witnesses, [])

    # Detector left off → behaviour identical to the pre-patch oracle.
    def test_detector_off_preserves_legacy_behaviour(self):
        leaky = _LeakyTarget()
        for policy, expected in ((GATED, False), (RAW, True), (HYBRID, True)):
            with self.subTest(policy=policy):
                oracle = VPLStarOracle(leaky, policy=policy)
                self.assertEqual(oracle.is_accepted(_t_class_C()), expected)


class PolicyConstructionTests(unittest.TestCase):
    def test_unknown_policy_raises(self):
        with self.assertRaises(ValueError):
            VPLStarOracle(Dyck1(), policy="not-a-policy")


if __name__ == "__main__":
    unittest.main()
