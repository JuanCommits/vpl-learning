from base.vpl import VPL
from base.vpl_star_comparator import VPLStarComparator
from vpl_extraction.vpl_star_oracle import VPLStarOracle
from utils.encoding import sequence_2_tree, is_in_bparse

class VPLStarSetComparator(VPLStarComparator):
    """
    Class for comparing VPLs using a set of predefined counter examples.
    The set of counter examples is provided during initialization.
    """

    def __init__(self, counter_examples: list[str] = None, path: str = None):
        if path is not None:
            with open(path, 'r') as file:
                self.counter_examples = [line.strip() for line in file.readlines()]
        elif counter_examples is not None:
            self.counter_examples = counter_examples
        else:
            raise ValueError("Either counter_examples or path must be provided.")
        print(f"Loaded {len(self.counter_examples)} counter examples.")

    def get_counter_example(self, automata: VPL, oracle: VPLStarOracle) -> str | None:
        """
        Get a counter example from the oracle.
        :param automata: The automata to be compared.
        :return: A counter example if one exists, otherwise None.
        """
        for word in self.counter_examples:
            try:
                if not is_in_bparse(word, oracle.get_alphabet()):
                    continue
                tree = sequence_2_tree(word, oracle.get_alphabet())
                # If the tree is accepted by the oracle but not by the tree automata
                if oracle.is_accepted(tree) != automata.is_accepted(tree):
                    return tree
            except Exception:
                continue
        # If no counter example was found
        return None
