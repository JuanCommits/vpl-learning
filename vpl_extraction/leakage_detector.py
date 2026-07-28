from dataclasses import dataclass, field
from math import log, sqrt
from typing import Callable


@dataclass
class LeakageWitness:
    sequence: str
    malformation_type: str | None = None


@dataclass
class LeakageReport:
    """
    Summary of non-BParse leakage detection.

    A target model T is VPL-consistent iff it rejects every sequence outside BParse.
    This report estimates the leakage rate p = Pr_{w ~ D'}[T(w) = True, w ∉ BParse]
    and provides a Hoeffding confidence interval.

    PAC guarantee: if p > ε and total_sampled ≥ (1/ε) ln(1/δ), then at least one
    witness is found with probability ≥ 1 - δ.
    """

    witnesses: list[LeakageWitness]
    total_sampled: int
    delta: float

    @property
    def acceptance_rate(self) -> float:
        if self.total_sampled == 0:
            return 0.0
        return len(self.witnesses) / self.total_sampled

    @property
    def margin(self) -> float:
        """Hoeffding margin: |p - p_hat| ≤ margin with probability ≥ 1 - delta."""
        if self.total_sampled == 0:
            return 1.0
        return sqrt(log(2 / self.delta) / (2 * self.total_sampled))

    @property
    def confidence_interval(self) -> tuple[float, float]:
        rate = self.acceptance_rate
        m = self.margin
        return (max(0.0, rate - m), min(1.0, rate + m))

    @property
    def is_vpl_consistent(self) -> bool:
        return len(self.witnesses) == 0

    def by_type(self) -> dict[str, list[LeakageWitness]]:
        """Group witnesses by malformation type."""
        result: dict[str, list[LeakageWitness]] = {}
        for w in self.witnesses:
            key = w.malformation_type or "unknown"
            result.setdefault(key, []).append(w)
        return result

    def summary(self) -> str:
        ci = self.confidence_interval
        lines = [
            "Non-BParse leakage report",
            f"  Total non-BParse sequences sampled: {self.total_sampled}",
            f"  Witnesses (accepted by target):     {len(self.witnesses)}",
            f"  Leakage rate:                       {self.acceptance_rate:.4f}",
            f"  95% CI (δ={self.delta}):                [{ci[0]:.4f}, {ci[1]:.4f}]",
            f"  VPL-consistent:                     {self.is_vpl_consistent}",
        ]
        if self.witnesses:
            lines.append("  Witnesses by type:")
            for mtype, ws in self.by_type().items():
                lines.append(f"    {mtype}: {len(ws)} accepted")
                for w in ws[:3]:
                    lines.append(f"      {repr(w.sequence)}")
                if len(ws) > 3:
                    lines.append(f"      ... and {len(ws) - 3} more")
        return "\n".join(lines)


class LeakageDetector:
    """
    Accumulates non-BParse samples across all EQ calls and generates a LeakageReport.

    Usage:
        detector = LeakageDetector(delta=0.05)
        detector.record_batch(sequences, target.is_accepted, "excess_open")
        report = detector.generate_report()
    """

    def __init__(self, delta: float):
        self.delta = delta
        self._witnesses: list[LeakageWitness] = []
        self._total_sampled: int = 0

    def record(self, sequence: str, accepted: bool, malformation_type: str | None = None):
        """Record a single non-BParse query result."""
        self._total_sampled += 1
        if accepted:
            self._witnesses.append(LeakageWitness(sequence=sequence, malformation_type=malformation_type))

    def record_batch(
        self,
        sequences: list[str],
        target_accepts_fn: Callable[[str], bool],
        malformation_type: str | None = None,
    ):
        """Query target on each sequence and record results."""
        for seq in sequences:
            accepted = target_accepts_fn(seq)
            self.record(seq, accepted, malformation_type)

    def generate_report(self) -> LeakageReport:
        return LeakageReport(
            witnesses=list(self._witnesses),
            total_sampled=self._total_sampled,
            delta=self.delta,
        )
