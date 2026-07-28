"""
This module contains example configurations for the Barbot paper. https://proceedings.mlr.press/v153/barbot21a/barbot21a.pdf

The examples include:
- L(X, Y)
- RE-Dyck(X, Y )
- Dyck 1 < X
- Dyck n
- Alternating
- Dyck 2 < X
"""

from base.vpl import VPL
from base.alphabet import VPAlphabet

class L_X_Y(VPL):
    """
    L(X, Y) language is a variant of the Dyck language where all push symbols must appear before any pop symbols.
    Eg ( ) ( ) is invalid, but ( ( ) ) is valid.
    """
    def __init__(self, push_symbols: set = {'(', '['}, pop_symbols: set = {')', ']'}, internal_symbols: set = None):
        alphabet = VPAlphabet(
            push_symbols=push_symbols,
            pop_symbols=pop_symbols,
            int_symbols=internal_symbols if internal_symbols is not None else set(),
            name='L(X, Y) Alphabet'
        )
        super().__init__(alphabet, name='L(X, Y)')

    def is_accepted(self, sequence: str) -> bool:
        balance = 0
        is_opening = True
        for char in sequence:
            if char not in self.alphabet.get_all_symbols():
                return False
            if char in self.alphabet.push_symbols:
                balance += 1
                # If we see a push symbol after a pop symbol, it's invalid
                if not is_opening:
                    return False
            elif char in self.alphabet.pop_symbols:
                balance -= 1
                if is_opening:
                    is_opening = False
            if balance < 0:
                return False
        return balance == 0

class RE_Dyck_X_Y(VPL):
    """
    RE-Dyck(X, Y) language is a variant of the Dyck language where push and pop symbols can be interleaved, but must still be balanced.
    Eg ( [ ) ] or ( ] [ ) are valid, but ( [ ] is not.
    """
    def __init__(self, push_symbols: set = {'(', '['}, pop_symbols: set = {')', ']'}, int_symbols: set = None):
        alphabet = VPAlphabet(
            push_symbols=push_symbols,
            pop_symbols=pop_symbols,
            int_symbols=int_symbols if int_symbols is not None else set(),
            name='RE-Dyck(X, Y) Alphabet'
        )
        super().__init__(alphabet, name='RE-Dyck(X, Y)')

    def is_accepted(self, sequence: str) -> bool:
        if not sequence:
            return False
        
        first = sequence[0]
        last = sequence[-1]

        if first not in self.alphabet.push_symbols \
            or last not in self.alphabet.pop_symbols:
            return False

        correct_sequence = self._is_L_correct(sequence[1:-1])

        return correct_sequence

    def _is_L_correct(self, sequence: str):
        balance = 0
        for char in sequence:
            if char not in self.alphabet.get_all_symbols():
                return False
            if char in self.alphabet.push_symbols:
                balance += 1
            elif char in self.alphabet.pop_symbols:
                balance -= 1
            if balance < 0:
                return False
        return balance == 0
    
class Dyck_n_X(VPL):
    """
    Dyck n X language is a generalization of the Dyck language with n types of parenthesis and a set of internal symbols.
    """
    def __init__(self, push_symbols: set, pop_symbols: set, int_symbols: set = {'a', 'b', 'c'}, matching_pairs: dict = None):
        alphabet = VPAlphabet(
            push_symbols=push_symbols,
            pop_symbols=pop_symbols,
            int_symbols=int_symbols,
            name='Dyck n X Alphabet'
        )
        self.matching_pairs = matching_pairs

        for symbol in push_symbols:
            if symbol not in matching_pairs:
                raise ValueError(f"Push symbol {symbol} does not have a matching pair defined.")

        super().__init__(alphabet, name='Dyck n X')

    def is_accepted(self, sequence: str) -> bool:
        queue = []
        for char in sequence:
            if char in self.alphabet.push_symbols:
                queue.append(self.matching_pairs[char])
            elif char in self.alphabet.pop_symbols:
                queue_symbol = queue.pop() if queue else None
                if char != queue_symbol:
                    return False
        return not queue
    

class Alternating(VPL):
    """
    Alternating language is a variant of the Dyck language where push/pop symbols must be alternated, 
        so to say, there can be no two consecutive push or pop symbols of the same type. Eg. ( [ ] ) is valid, but ( ( ) ) is not.
    """
    def __init__(self, push_symbols: set = {'(', '['}, pop_symbols: set = {')', ']'}, int_symbols: set = None, matching_pairs: dict = None):
        alphabet = VPAlphabet(
            push_symbols=push_symbols,
            pop_symbols=pop_symbols,
            int_symbols=int_symbols if int_symbols is not None else set(),
            name='Alternating Alphabet'
        )
        self.matching_pairs = matching_pairs if matching_pairs is not None else {'(': ')', '[': ']'}
        super().__init__(alphabet, name='Alternating')

    def is_accepted(self, sequence: str) -> bool:
        queue = []
        is_opening = True
        for char in sequence:
            if char in self.alphabet.push_symbols:
                if not is_opening:
                    return False
                # If the last symbol in the queue is the same type as the current push, it's invalid
                if queue and self.matching_pairs[char] == queue[-1]:
                    return False
                queue.append(self.matching_pairs[char])
            elif char in self.alphabet.pop_symbols:
                is_opening = False
                if not queue:
                    return False
                last_symbol = queue.pop()
                if last_symbol != char:
                    return False
        return not queue


class Dyck_X_Y_PAPER(VPL):
    """
    Dyck Paper(X, Y) language is a variant of the Dyck language used in the Barbot paper.
    It does not allow the first level to have multiple parenthesis in sequence.
    Eg ( ) ( ) is invalid, but ( ( ) ) is valid.
    """
    def __init__(self, push_symbols: set = {'(', '['}, pop_symbols: set = {')', ']'}, matching_pairs: dict = None, int_symbols: set = None):
        alphabet = VPAlphabet(
            push_symbols=push_symbols,
            pop_symbols=pop_symbols,
            int_symbols=int_symbols if int_symbols is not None else set(),
            name='Dyck Paper(X, Y) Alphabet'
        )
        self.matching_pairs = matching_pairs
        super().__init__(alphabet, name='Dyck Paper(X, Y)')

    def is_accepted(self, sequence: str) -> bool:
        if not sequence:
            return False
        
        first = sequence[0]
        last = sequence[-1]

        if first not in self.alphabet.push_symbols \
            or last not in self.alphabet.pop_symbols:
            return False
        
        if self.matching_pairs and self.matching_pairs.get(first) != last:
            return False

        correct_sequence = self._is_Dyck_correct(sequence[1:-1])

        return correct_sequence

    def _is_Dyck_correct(self, sequence: str):
        queue = []
        for char in sequence:
            if char in self.alphabet.push_symbols:
                queue.append(self.matching_pairs[char])
            elif char in self.alphabet.pop_symbols:
                queue_symbol = queue.pop() if queue else None
                if char != queue_symbol:
                    return False
            elif char in self.alphabet.int_symbols:
                continue
            else:
                return False
        return not queue