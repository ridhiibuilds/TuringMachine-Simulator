"""Turing Machine core logic — Member 1.

Responsibilities of this module:
    * core machine model (alphabet, states, tapes, transition function)
    * state management (initial / current / previous / halting states)
    * transition implementation (lookup, validation and application of delta)

The public interface used by the rest of the project is kept unchanged:
``from_txt``, ``_initialize``, ``load_input``, ``get_config``, ``execute``,
``make_step``, ``run``, ``state``, ``steps``, ``tapes`` and ``halt_states``.
"""
from TMsim.parsing import parse_text, get_delta_dict
from TMsim.tape import Tape


# --------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------

class TuringMachineError(Exception):
    """Base class for all errors raised by the machine core."""


class InvalidStateError(TuringMachineError, ValueError):
    """A state is used that is not declared, or a required state is missing."""


class InvalidTransitionError(TuringMachineError, ValueError):
    """A rule of the transition function is malformed."""


class InvalidInputError(TuringMachineError, ValueError):
    """The input string contains symbols that cannot be placed on the tape."""


class TransitionNotFoundError(TuringMachineError, KeyError):
    """No rule exists for the current configuration.

    Subclasses KeyError so existing callers (e.g. ExecutionEngine) that catch
    KeyError keep working.
    """

    def __init__(self, config):
        self.config = config
        super().__init__(config)

    def __str__(self):
        return f'No transition defined for configuration {self.config}'


class StepLimitExceeded(TuringMachineError, RuntimeError):
    """``run`` hit its ``max_steps`` limit before reaching a halting state."""


# --------------------------------------------------------------------------
# Machine
# --------------------------------------------------------------------------

class TuringMachine:

    init_state = 'Qinit'
    halt_states = {'Qhalt', 'Qaccept', 'Qreject'}
    valid_moves = {'L', 'R', 'S'}
    start_symbol = '>'
    blank_symbol = '_'

    def __init__(self, num_tapes, alphabet, states, transition_func):
        if not isinstance(num_tapes, int) or num_tapes < 1:
            raise ValueError(
                f'num_tapes must be a positive integer, got {num_tapes!r}')
        self.num_tapes = num_tapes
        self.alphabet = set(alphabet)
        self.states = set(states)
        self.transition_func = dict(transition_func)
        self._validate_transitions()
        self._initialize()

    def __repr__(self):
        class_name = self.__class__.__qualname__
        params = list(self.__init__.__code__.co_varnames)
        params.remove('self')
        params.remove('transition_func')
        args = '\n'.join([f'\t{key} = {getattr(self, key)}' for key in params])
        return f'{class_name}(\n{args}\n)'

    @classmethod
    def from_txt(cls, filepath):
        with open(filepath) as file:
            lines = file.readlines()
        num_tapes, alphabet, states, transitions = parse_text(lines)
        transition_func = get_delta_dict(transitions, alphabet)
        return cls(num_tapes=num_tapes, alphabet=alphabet, states=states,
                   transition_func=transition_func)

    # ------------------------------------------------------------------
    # Initialisation and definition checks
    # ------------------------------------------------------------------

    def _initialize(self):
        """Put the machine back in its initial configuration (empty tapes)."""
        self._check_symbols()
        self._check_init_state()
        self._check_halt_states()
        self.state = self.init_state
        self.previous_state = None
        self.last_transition = None
        self.steps = 0
        self.tapes = self._init_tapes()

    def _check_symbols(self):
        for symbol in {self.start_symbol, self.blank_symbol}:
            if symbol not in self.alphabet:
                raise ValueError(
                    f'The required symbol "{symbol}" is not in the alphabet!')

    def _check_init_state(self):
        if self.init_state not in self.states:
            raise InvalidStateError(
                f'The required state "{self.init_state}" is not in the set of states!')

    def _check_halt_states(self):
        if not self.states & self.halt_states:
            raise InvalidStateError(
                'At least one halting state '
                f'{sorted(self.halt_states)} must be in the set of states!')

    def _validate_transitions(self):
        """Check every rule of delta before the machine is ever run."""
        n = self.num_tapes
        for key, value in self.transition_func.items():
            rule = f'{key} --> {value}'
            if len(key) != 1 + n:
                raise InvalidTransitionError(
                    f'{rule}: left side needs 1 state + {n} read symbol(s)')
            if len(value) != 1 + 2 * n:
                raise InvalidTransitionError(
                    f'{rule}: right side needs 1 state + {n} write symbol(s) '
                    f'+ {n} move(s)')
            src, read = key[0], key[1:]
            dst, write, moves = value[0], value[1:1 + n], value[1 + n:]
            for state in (src, dst):
                if state not in self.states:
                    raise InvalidStateError(
                        f'{rule}: state "{state}" is not in the set of states')
            if src in self.halt_states:
                raise InvalidTransitionError(
                    f'{rule}: halting state "{src}" cannot have outgoing transitions')
            for symbol in read + write:
                if symbol not in self.alphabet:
                    raise InvalidTransitionError(
                        f'{rule}: symbol "{symbol}" is not in the alphabet')
            for move in moves:
                if move not in self.valid_moves:
                    raise InvalidTransitionError(
                        f'{rule}: move "{move}" must be one of '
                        f'{sorted(self.valid_moves)}')

    def _init_tapes(self):
        return [Tape() for _ in range(self.num_tapes)]

    # ------------------------------------------------------------------
    # Input
    # ------------------------------------------------------------------

    def load_input(self, string):
        """Write the input after the start symbol of tape 1, head on 1st symbol."""
        for s in string:
            if s not in self.alphabet:
                raise InvalidInputError(
                    f'Input symbol "{s}" is not in the alphabet {sorted(self.alphabet)}')
            if s == self.start_symbol:
                raise InvalidInputError(
                    f'The start symbol "{self.start_symbol}" cannot be part of the input')
        for s in string:
            self.tapes[0].move(key='R')
            self.tapes[0].write(s)
        self.tapes[0].head = self.tapes[0].min_head + 1

    def reset(self, input_string=''):
        """Restore the initial configuration, optionally loading a new input."""
        self._initialize()
        if input_string:
            self.load_input(input_string)

    # ------------------------------------------------------------------
    # State management
    # ------------------------------------------------------------------

    @property
    def is_halted(self):
        return self.state in self.halt_states

    @property
    def is_accepted(self):
        return self.state == 'Qaccept'

    @property
    def is_rejected(self):
        return self.state == 'Qreject'

    @property
    def result(self):
        """'ACCEPTED', 'REJECTED', 'HALTED', or None while still running."""
        if self.is_accepted:
            return 'ACCEPTED'
        if self.is_rejected:
            return 'REJECTED'
        if self.is_halted:
            return 'HALTED'
        return None

    def set_state(self, state):
        """Move to ``state`` after checking it is declared."""
        if state not in self.states:
            raise InvalidStateError(
                f'State "{state}" is not in the set of states {sorted(self.states)}')
        self.previous_state = self.state
        self.state = state

    # ------------------------------------------------------------------
    # Transitions
    # ------------------------------------------------------------------

    def get_config(self):
        """Current configuration: (state, symbol under head 1, ..., head n)."""
        config = (self.state,)
        for tape in self.tapes:
            config += (tape.read(),)
        return config

    def has_transition(self, config=None):
        config = self.get_config() if config is None else config
        return config in self.transition_func

    def get_transition(self, config=None):
        """Return delta(config), raising TransitionNotFoundError if undefined."""
        config = self.get_config() if config is None else config
        try:
            return self.transition_func[config]
        except KeyError:
            raise TransitionNotFoundError(config) from None

    def execute(self, instructions):
        """Apply one right-hand side of delta: new state, write, move."""
        k = 1 + self.num_tapes
        symbols = instructions[1:k]
        moves = instructions[k:]
        self.set_state(instructions[0])
        for tape, s, m in zip(self.tapes, symbols, moves):
            tape.write(symbol=s)
            tape.move(key=m)

    def make_step(self):
        """Look up and apply one transition. Does not touch ``steps``.

        Returns a dict describing the applied transition.
        """
        if self.is_halted:
            raise TuringMachineError(
                f'Machine already halted in state "{self.state}"')
        config = self.get_config()
        instructions = self.get_transition(config)
        self.execute(instructions)
        k = 1 + self.num_tapes
        self.last_transition = {
            'from_state': config[0],
            'read': config[1:],
            'to_state': instructions[0],
            'write': instructions[1:k],
            'moves': instructions[k:],
        }
        return self.last_transition

    def run(self, max_steps=None):
        """Run until a halting state; return ``self.result``.

        If ``max_steps`` is given, raise StepLimitExceeded once that many steps
        have been taken without halting (protects against infinite loops).
        """
        while not self.is_halted:
            if max_steps is not None and self.steps >= max_steps:
                raise StepLimitExceeded(
                    f'No halting state reached after {max_steps} steps')
            self.make_step()
            self.steps += 1
        return self.result

    # ------------------------------------------------------------------
    # Display
    # ------------------------------------------------------------------

    def show_state(self, prefix=''):
        print(f'{prefix}state = {self.state}')

    def show_input(self):
        self.show_state(prefix='init_')
        print(f'input = {self.tapes[0]}')

    def show_output(self):
        self.show_state(prefix='final_')
        print(f'output = {self.tapes[-1]}')
        print(f'num_steps = {self.steps}')

    def show_transitions(self):
        """Print the transition function as a readable table."""
        for key in sorted(self.transition_func):
            lhs = ', '.join(key)
            rhs = ', '.join(self.transition_func[key])
            print(f'({lhs}) --> ({rhs})')


if __name__ == '__main__':

    filepath = './../codes/1tape_inverse.txt'
    TM = TuringMachine.from_txt(filepath)

    input_string = '00011101'
    TM.load_input(input_string)

    TM.show_input()
    TM.run()
    TM.show_output()
