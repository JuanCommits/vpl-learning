from abc import ABC, abstractmethod
from base.alphabet import VPAlphabet

class VPL(ABC):
    def __init__(self, alphabet: VPAlphabet, name: str = None):
        self.alphabet = alphabet
        self.name = name

    def get_alphabet(self) -> VPAlphabet:
        return self.alphabet
    
    @abstractmethod
    def is_accepted(self, sequence: str) -> bool:
        raise NotImplementedError
