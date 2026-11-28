#
**Author:** Ridhi Garg (S24CSEU0934)— Turing Machine Core Logic, State Management & Transitions

File: `TMsim/machine.py` · Tests: `tests/test_machine.py`

The `TuringMachine` class is the centre of the simulator: it holds the formal
definition (Γ, Q, δ), the current state, the tapes, and applies one transition
at a time. The other modules plug into it — the tape (Member 2), the parser
(Member 3) and the execution engine (Member 4).

## 1. Core logic

- **Machine model**: `TuringMachine(num_tapes, alphabet, states, transition_func)`
  or `TuringMachine.from_txt(path)` for a machine file in `codes/`.
- **Definition checks at build time**: the alphabet must contain `>` and `_`,
  the states must contain `Qinit` and at least one of `Qhalt`, `Qaccept`,
  `Qreject`. A broken machine fails immediately with a clear message, not
  halfway through a run.
- **Input loading**: `load_input(s)` writes the input after `>` on tape 1.
  It rejects symbols outside the alphabet and the start symbol `>` itself.
- **`run(max_steps=None)`** runs until a halting state and returns the result.
  With `max_steps`, an infinite loop raises `StepLimitExceeded` instead of
  hanging.

## 2. State management

| Member | Meaning |
|---|---|
| `state`, `previous_state` | current and last state |
| `set_state(q)` | changes state, rejects states not in Q |
| `is_halted`, `is_accepted`, `is_rejected` | halting checks |
| `result` | `'ACCEPTED'`, `'REJECTED'`, `'HALTED'` or `None` while running |
| `reset(input)` | back to `Qinit`, step 0, fresh tapes, optional new input |

## 3. Transition implementation

Every rule of δ is validated when the machine is built:

- left side = 1 state + *n* read symbols; right side = 1 state + *n* write
  symbols + *n* moves (*n* = number of tapes)
- every state is declared in Q and every symbol is in Γ
- every move is `L`, `R` or `S`
- halting states have no outgoing transitions

At run time:

- `get_config()` → `(state, symbol under head 1, …, symbol under head n)`
- `get_transition(config)` → δ(config), or `TransitionNotFoundError`
- `execute(instructions)` → change state, write on each tape, move each head
- `make_step()` → one full step; returns the transition applied, e.g.
  `{'from_state': 'Q1', 'read': ('0',), 'to_state': 'Q1', 'write': ('0',), 'moves': ('R',)}`
  (also saved in `last_transition` for the visualization module)

### Errors

| Exception | When |
|---|---|
| `InvalidStateError` | undeclared state, missing `Qinit` / halting state |
| `InvalidTransitionError` | wrong arity, unknown symbol, bad move, rule out of a halting state |
| `InvalidInputError` | input symbol not in Γ, or `>` in the input |
| `TransitionNotFoundError` | no rule for the current configuration (is also a `KeyError`) |
| `StepLimitExceeded` | `run(max_steps)` limit hit |

All of them inherit from `TuringMachineError`.

## Integration

The interface Member 4's `ExecutionEngine` relies on is unchanged: `make_step`,
`get_config`, `state`, `steps`, `tapes`, `_initialize`, `load_input` and
`halt_states`. `make_step()` still does not increment `steps`; the caller does.
`TransitionNotFoundError` subclasses `KeyError`, so the engine's existing
missing-transition handling still works.

## Example

```python
from TMsim.machine import TuringMachine

tm = TuringMachine.from_txt('codes/1tape_palindrome.txt')
tm.load_input('0110')
print(tm.run(max_steps=10000))   # ACCEPTED
print(tm.steps)
```

## Tests

```bash
python -m unittest discover -s tests -v
```

`tests/test_machine.py` covers the initial configuration, state checks,
transition validation, missing transitions, input validation, the step limit,
and runs every example machine in `codes/` to check its result.
