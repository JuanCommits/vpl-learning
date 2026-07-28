from tree_automata.tree_automata import (
    TreeAutomata,
    TreeAutomataTransitionKey,
    TreeAutomataState
)
from base.alphabet import VPAlphabet

class VPG:

    def __init__(
        self,
        variables: set[str],
        start_symbols: set[str],
        rules: list[tuple[str, str, str]],
        variable_map: dict[str, str] = None,
        name: str = "VPG"
    ):
        self.name = name
        self.variables = variables
        self.start_symbols = start_symbols
        self.variable_map = variable_map if variable_map is not None else {}
        self.rules = rules


    def print_grammar(self):
        result = f"Grammar {self.name}\n"
        result += f"Variables: {', '.join(self.variables)}\n"
        result += f"Start Symbols: {', '.join([self.variable_map[start_symbol] for start_symbol in self.start_symbols])}\n"
        result += f"Rules:\n"
        for rule in self.rules:
            result += f"{rule[0]} -> {rule[1]}    # {rule[2]}\n"
        result += f"\n\nVariable Map:\n"
        for state, var in self.variable_map.items():
            result += f"{state} -> {var}\n"
        return result
    



# Barbot et al.'s literal three-rule-family construction (thesis Ch 4, §4.2):
# emits one epsilon / internal / push-pop rule per matching transition.
def vpg_from_tree_automata_paper(tree_automata: TreeAutomata, alphabet: VPAlphabet) -> VPG:
    start_symbols = {state.name for state in tree_automata.final_states}
    variable_map = {
        state.name:f"q{i}" for i, state in enumerate(list(tree_automata.states))
    }
    variables = {variable_map[state.name] for state in tree_automata.states}

    rules = []
    # Create epsilon rules
    for transition_key, transition_state in tree_automata.transitions.items():
        # q → ε for all q ∈ δ(ε());
        if transition_key.is_epsilon():
            rules.append(
                _process_epsilon_rule(
                    transition_key,
                    transition_state,
                    variable_map
                )
            )
        # q' → cq for all c ∈ Σint, q ∈ Q, and q' ∈ δ(c(q));
        elif transition_key.symbol.value in alphabet.get_int_symbols():
            rules.append(
                _process_internal_rule(
                    transition_key,
                    transition_state,
                    variable_map
                )
            )
        # q^ → apbq for all a ∈ Σpush, b ∈ Σpop, and p, q, q', q^ ∈ Q such that q' ∈ δ(b(q)) and q^ ∈ δ(a(p, q')).
        elif transition_key.symbol.value in alphabet.get_pop_symbols():
            rules.extend(
                _process_push_pop_rules(
                    transition_key,
                    transition_state,
                    variable_map,
                    tree_automata,
                    alphabet
                )
            )
    return VPG(
            variables=variables, 
            variable_map=variable_map,
            start_symbols=start_symbols, 
            rules=rules
        )

# The reduce-loop variant used by the thesis (Ch 6, ``nta2vpg``): collects the
# push and pop rules first, then joins each pop onto every push whose
# continuation state matches, emitting the combined push-pop rules.
def vpg_from_tree_automata(tree_automata: TreeAutomata, alphabet: VPAlphabet) -> VPG:
    start_symbols = {state.name for state in tree_automata.final_states}
    variable_map = {
        state.name:f"q{i}" for i, state in enumerate(list(tree_automata.states))
    }
    variables = {variable_map[state.name] for state in tree_automata.states}

    push_rules = []
    pop_rules = []
    rules = []
    for transition_key, transition_state in tree_automata.transitions.items():
        if transition_key.is_epsilon():
            rules.append(
                _process_epsilon_rule(
                    transition_key,
                    transition_state,
                    variable_map
                )
            )
        elif transition_key.symbol.value in alphabet.get_push_symbols():
            push_rules.append((
                variable_map[transition_state.name],
                f"{transition_key.symbol.value} {' '.join([variable_map[state.name] for state in transition_key.child_states])}",
                "push"
                ))
        elif transition_key.symbol.value in alphabet.get_int_symbols():
            rules.append((
                variable_map[transition_state.name],
                f"{transition_key.symbol.value} {variable_map[transition_key.child_states[0].name]}",
                "internal"
            ))
        elif transition_key.symbol.value in alphabet.get_pop_symbols():
            pop_rules.append((
                variable_map[transition_state.name],
                f"{transition_key.symbol.value} {variable_map[transition_key.child_states[0].name]}",
                "pop"
            ))

    # reduce rules
    for pop_rule in pop_rules:
        # Find all the push rules that can match with this pop rule
        for push_rule in push_rules:
            # The continuation state must match
            push_rule_symbols = push_rule[1].split(" ")
            if push_rule_symbols[-1] == pop_rule[0]:
                # Build the new rule
                new_rule = (
                    push_rule[0],
                    f"{push_rule_symbols[0]} {push_rule_symbols[1]} {pop_rule[1]}",
                    "push-pop"
                )
                rules.append(new_rule)


    return VPG(
            variables=variables, 
            variable_map=variable_map,
            start_symbols=start_symbols, 
            rules=rules
        )


def _process_epsilon_rule(
    transition_key: TreeAutomataTransitionKey,
    transition_state: TreeAutomataState,
    variable_map: dict[str, str]
):
    """
    Epsilon rule definition:
    q → ε for all q ∈ δ(ε());
    """
    return (
        variable_map[transition_state.name],
        transition_key.symbol.value,
        "epsilon"
    )

def _process_internal_rule(
    transition_key: TreeAutomataTransitionKey,
    transition_state: TreeAutomataState,
    variable_map: dict[str, str]
) -> tuple[str, str, str]:
    """
    Internal rule definition:
    q' → cq for all c ∈ Σint, q ∈ Q, and q' ∈ δ(c(q));
    """
    assert len(transition_key.child_states) == 1, "Int symbols should have exactly one child state."
    return (
        variable_map[transition_state.name],
        f"{transition_key.symbol} {variable_map[transition_key.child_states[0].name]}",
        "internal"
    )

def _process_push_pop_rules(
    transition_key: TreeAutomataTransitionKey,
    transition_state: TreeAutomataState,
    variable_map: dict[str, str],
    tree_automata: TreeAutomata,
    alphabet: VPAlphabet
):
    """
    Push Pop rule definition:
    - q^ → apbq for all a ∈ Σpush, b ∈ Σpop, and p, q, q', q^ ∈ Q such that q' ∈ δ(b(q)) and q^ ∈ δ(a(p, q')).
    """
    assert len(transition_key.child_states) == 1, "Pop symbols should have exactly one child state."

    push_pop_rules = []
    # We found - b.  -   q' ∈ δ(b(q))
    b = transition_key.symbol
    # q is the only child of the transition
    q = variable_map[transition_key.child_states[0].name]
    # q' is the reaching state of b
    q_prime = transition_state
    
    # Now that we have b, let's search for an a.  -   q^ ∈ δ(a(p, q'))
    for transition_key2, transition_state2 in tree_automata.transitions.items():
        if transition_key2.symbol.value in alphabet.get_push_symbols():
            assert len(transition_key2.child_states) == 2, "Push symbols should have exactly two child states."
            # We found - a.   -   q^ ∈ δ(a(p, q'))
            a = transition_key2.symbol
            # q^ is the reaching state of a
            q_hat = variable_map[transition_state2.name]
            # p is the first child of the transition
            p = variable_map[transition_key2.child_states[0].name]
            # Check if q' is the second child (continuation) of a. If it is, we found a new rule
            if q_prime == transition_key2.child_states[1]:
                # Now we are certain that there is a new push rule
                # Let's build it - q^ → apbq
                push_pop_rules.append((
                    q_hat,
                    f"{a} {p} {b} {q}",
                    "push-pop"
                ))
    return push_pop_rules

