from utils.encoding import tree_2_sequence, is_in_bparse
from base.alphabet import VPAlphabet
from base.tree import Tree
from base.vpl import VPL
from utils.b_parse import get_t_b_parse
from utils.non_bparse_sampler import classify_malformation
from vpl_extraction.leakage_detector import LeakageDetector


# Policy names
GATED = "gated"
RAW = "raw"
HYBRID = "hybrid"

_POLICIES = (GATED, RAW, HYBRID)


class VPLStarOracle:
    """
    An oracle for VPLs that provides methods to check if a tree is accepted
    by the VPL and to generate random words from the VPL's alphabet.

    The membership-query policy is controlled by ``policy``:

    * ``"gated"`` (default, original VPL* behaviour). MQ_tree(t) returns
      ``vpl.is_accepted(seq(t))`` if ``t`` is in T(BParse) and ``False``
      otherwise. Forces TL* to learn the BParse-restriction of the target —
      the largest VPL consistent with the labels.
    * ``"raw"``. MQ_tree(t) returns ``vpl.is_accepted(seq(t))`` for every
      tree, regardless of whether ``t`` is in T(BParse). Grammar extraction
      still recovers the correct word language: the class-B duplicates
      collapse onto their class-A twin, so ``nta2vpg`` reads the same
      push/pop rules.
    * ``"hybrid"``. MQ_tree(t) returns ``False`` when ``t`` is not in
      T(BParse) but ``seq(t)`` is in BParse (the collision class B);
      otherwise returns ``vpl.is_accepted(seq(t))``. Agrees with gated
      on T(BParse) and on class B; agrees with raw on trees whose yield is
      not BParse (class C, the only place where leakage from the target can
      surface). Raw and hybrid are equally valid techniques with no clear
      preference on a black-box target; their cost differs target-dependently.

    See the accompanying thesis, Chapter 5 (the BParse gate), for the A/B/C
    partition and the gate-invariance discussion.
    """

    def __init__(
        self,
        vpl: VPL,
        policy: str = GATED,
        *,
        mq_leakage_detector: LeakageDetector | None = None,
    ):
        if policy not in _POLICIES:
            raise ValueError(
                f"Unknown policy {policy!r}; expected one of {_POLICIES}."
            )
        self.vpl = vpl
        self.policy = policy
        self.t_b_parse = get_t_b_parse(vpl.get_alphabet())
        self.mq_count = 0
        self.mq_leakage_detector = mq_leakage_detector

    @property
    def alphabet(self) -> VPAlphabet:
        """
        Get the alphabet of the VPL.
        This is a property to allow easy access to the alphabet.
        """
        return self.vpl.get_alphabet()


    def get_alphabet(self) -> VPAlphabet:
        """
        Get the alphabet of the VPL.
        """

        return self.vpl.get_alphabet()


    def is_accepted(self, tree: Tree) -> bool:
        """
        Membership query for TL*. Behaviour depends on ``self.policy``.

        Gated: returns False for trees outside T(BParse); otherwise queries
        the wrapped VPL on seq(tree). Original VPL* policy.

        Raw: queries the wrapped VPL on seq(tree) for every tree. The
        seq map is many-to-one outside T(BParse), so two distinct trees
        can yield the same sequence and hence the same label.

        Hybrid: gated behaviour on T(BParse) and on trees whose yield is
        BParse (collision class B → False); raw behaviour on trees whose
        yield is not BParse (class C → queries the target). Gates the
        redundant class-B duplicate that raw also labels; recovers the same
        grammar as raw, with no clear preference on a black-box target.
        """
        self.mq_count += 1
        tree_in_bparse = self.t_b_parse.is_accepted(tree)

        if tree_in_bparse:
            # Get sequence by using the mapping with a well-formed tree
            # This is the exact definition proposed by Barbot et.al.
            sequence = tree_2_sequence(tree, self.get_alphabet())
            return self.vpl.is_accepted(sequence)

        # Original VPL* policy presented by Barbot et. al.
        if self.policy == GATED and self.mq_leakage_detector is None:
            return False  # fast path: no detector, no need to compute seq

        # Using an extension of the mapping proposed by Barbot et.al. to all trees, not just well-formed ones.
        # Function is the same but input is not well-formed.
        sequence = tree_2_sequence(tree, self.get_alphabet())
        sequence_in_BParse = is_in_bparse(sequence, self.get_alphabet())

        if self.policy == GATED or self.policy == HYBRID:
            # We define 3 classes of trees:
            # - Class A: trees in T(BParse). These are accepted or rejected according to the target.
            # - Class B: trees outside T(BParse) whose sequence is in BParse. Ignored, always rejected. It always exists one well-formed tree with the same sequence.
            # - Class C: trees outside T(BParse) whose sequence is not in BParse. These are accepted or rejected according to the target, but they also expose leakage since they are outside T(BParse).
            if not sequence_in_BParse:
                is_accepted = self.vpl.is_accepted(sequence)
                if self.mq_leakage_detector is not None:
                    self.mq_leakage_detector.record(
                        sequence,
                        is_accepted,
                        malformation_type=classify_malformation(sequence, self.get_alphabet()),
                    )
                # Only return target response if the policy is HYBRID, for GATED this part is only for leakage detection
                return self.policy == HYBRID and is_accepted  # class B is rejected, class C is accepted iff the target accepts it
            
            # Tree not in TBParse and sequence in BParse: class B, ignored in both GATED and HYBRID.
            return False

        # Class C (raw on any tree, or hybrid with non-BParse yield): query the
        # target. If the yield is outside BParse, this also exposes leakage.
        accepted = self.vpl.is_accepted(sequence)
        if self.mq_leakage_detector is not None and not sequence_in_BParse:
            self.mq_leakage_detector.record(
                sequence,
                accepted,
                malformation_type=classify_malformation(sequence, self.get_alphabet()),
            )
        return accepted


    def is_accepted_raw(self, sequence: str) -> bool:
        """
        Query the target model directly, bypassing the BParse gate.
        Used exclusively by the leakage detector to check whether the target
        accepts non-BParse sequences. Must not be called from TL*.
        """
        return self.vpl.is_accepted(sequence)
