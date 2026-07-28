from vpl_extraction.vpl_star_oracle import VPLStarOracle, GATED
from vpl_extraction.pac_comparator import PACComparator
from vpl_extraction.leakage_detector import LeakageDetector, LeakageReport
from base.vpl_star_comparator import VPLStarComparator
from tree_automata_extraction.tl_star import TLStar
from models.tree_automata_vpl import nta_2_vpg
from base.vpl import VPL


class VPLStar:
    def __init__(
        self,
        oracle: VPL,
        comparator: VPLStarComparator | None = None,
        policy: str = GATED,
        *,
        collect_mq_leakage: bool = False,
        mq_leakage_delta: float = 0.05,
    ):
        """
        Args:
            oracle: target VPL (string acceptor).
            comparator: equivalence-query strategy. Defaults to PACComparator.
            policy: one of ``"gated"`` (default, original VPL*), ``"raw"``
                (no BParse gate), or ``"hybrid"`` (gated on T(BParse) and
                the collision class B, raw on class C — see VPLStarOracle).
            collect_mq_leakage: when True, record a witness whenever an MQ
                lands on a tree outside T(BParse) whose yield is also outside
                BParse and the target accepts it. Distribution is the trees
                queried by TL*, not a uniform sampler — use the EQ-time
                leakage report for rate estimates and this for found-during-
                learning witnesses. See ``get_mq_leakage_report``.
            mq_leakage_delta: confidence parameter for the MQ-time report's
                Hoeffding margin. Has no effect when ``collect_mq_leakage``
                is False.
        """
        self.mq_leakage_detector = (
            LeakageDetector(mq_leakage_delta) if collect_mq_leakage else None
        )
        self.oracle = VPLStarOracle(
            oracle,
            policy=policy,
            mq_leakage_detector=self.mq_leakage_detector,
        )
        if comparator is None:
            comparator = PACComparator(oracle.alphabet)
        self.comparator = comparator
        self.TLStar = TLStar(self.oracle, self.comparator)

    def learn(self):
        learned_tree_automata = self.TLStar.learn()
        self.learned_tree_automata = learned_tree_automata
        return nta_2_vpg(learned_tree_automata, self.oracle.get_alphabet())

    @property
    def observation_table(self):
        """The observation table of the underlying TL* run (final state after learn)."""
        return self.TLStar.observation_table

    def get_leakage_report(self) -> LeakageReport | None:
        """
        Return the EQ-time non-BParse leakage report (from the comparator's
        stratified sampler). Only available when the comparator exposes a
        ``leakage_report`` property; returns None otherwise.

        For the MQ-time companion (witnesses found incidentally during
        learning), see ``get_mq_leakage_report``.
        """
        report = getattr(self.comparator, "leakage_report", None)
        if callable(report):
            return report()
        return report

    def get_mq_leakage_report(self) -> LeakageReport | None:
        """
        Return the MQ-time leakage report, if ``collect_mq_leakage=True`` was
        passed to ``__init__``. Each witness is a non-BParse sequence on which
        the target replied True during the learning run.

        Caveats:
        - The witness distribution is the trees TL* chose to query (not a
          uniform sampler over Σ*). Use this as a witness collector, not a
          rate estimator — the EQ-time report from ``get_leakage_report``
          owns the PAC bound.
        - In ``gated`` mode this adds one extra target query per non-TBParse,
          non-BParse-yield MQ. In ``raw``/``hybrid`` mode it reuses the
          existing target query (no overhead).
        """
        if self.mq_leakage_detector is None:
            return None
        return self.mq_leakage_detector.generate_report()
