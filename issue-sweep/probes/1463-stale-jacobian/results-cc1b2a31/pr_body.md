Addresses #1463.

## What was wrong

With reference quantities, a number or a quantity times (or over) a named quantity is a named product, whose value is folded from its operands each time it is read (#1465). Two gaps remained, both in `function/expressions.py`.

1. **Only one name was followed.** A constitutive parameter is itself a named expression holding the user's named expression. So the products the solvers build from it (`1*eta` and `1/eta` in the Stokes Jacobian and pressure preconditioner, `2*G` in the solid laws' stress) are two or more names away from the quantity. Two things looked only one name deep:
   - the test that makes a product live;
   - the key its cached fold is checked against.

   As a result, after `eta.sym = ...` or `G.sym = ...` between two solves of one solver:
   - `LinearElastic` and `ElastoPlastic` (displacement and mixed forms) converged to the **old shear modulus's answer**: 15% off after a threefold change for `LinearElastic`, 2% for `ElastoPlastic`;
   - a changed bulk modulus took 20 to 28 Newton steps instead of 1 or 2;
   - Stokes took 50 to 60 Newton steps or stopped at the iteration limit, with the Jacobian 0.24 off finite differences.
2. **An operand given a plain number broke the product.** This regression came in with #1465. After `L.sym = 5.0`, reading `.value`, `.units` or `.to()` of `2*L` raised `AttributeError`, and so did a solve that read it. Before #1465 the frozen product kept a (stale) value.

## The change

- `_end_of_names(x)` follows a chain of named expressions to its end, visiting each name once. A chain that returns to a name it has already passed is a cycle: the walk stops there, and the cycle counts as holding no quantity.
- `_a_held_named_quantity` and `_NamedProduct._held_values` (the cache key) both read the end of the chain.
- Where an operand no longer holds a quantity, the fold is the plain product of the operands' current values. `.value`, `.data`, `.units` and `.quantity` read it as any named expression reads what it holds. If the operand becomes a quantity again, so does the product.

No solver file is touched. `CHANGES.md` has the entry.

## Tests: `tests/test_1463_named_chain_follows_reassignment.py`, 54 cases

- The chain cases:
  - products three names deep;
  - a middle name re-pointed at another object;
  - a 300-deep chain;
  - a cycle.
- Stokes: a viscosity change between solves. Newton steps and both matrices are compared against a fresh solver, at one name and at three names deep, with and without units.
- `LinearElastic` and `ElastoPlastic`, displacement and mixed forms, shear and bulk moduli, with and without units: the answer against a fresh solver.
- A yielding law: no frozen product reaches the constants array.
- An operand that becomes a plain number, in six forms (number and quantity, times and over), with and without reference quantities:
  - `.value`, `.units`, `.quantity`, `.to()`, `unwrap` and `evaluate` give what the plain product gives;
  - the reverse, back to a quantity;
  - a product built on a number that becomes a quantity;
  - a Poisson solve against a fresh solver.

Shown failing first:
- **The original 26 cases, on the code before this branch (0bdf2113):** 16 fail and 10 pass. The failures are the chain, the Stokes cases with units, the solid laws with units, and the frozen slot.
- **The 28 plain-number cases on 0bdf2113:** 18 fail with `AttributeError`. The ten that pass are the quantity forms and the product built on a number. Those keep working and are tested so they stay working.
- **The Poisson solve, rewritten afterwards:** both of its cases fail on this branch's first commit.

On this head (122679c9), all 54 pass.

Other test sets on this head (122679c9), serially:
- the units set (`test_07*`, the units-model adjoint, coordinate and source-term files): 1893 passed, 5 skipped, 7 xfailed, 1 xpassed;
- every other quantity, units, expression and non-dimensional test file: 493 passed, 4 skipped, 3 xfailed;
- the elastic solver files (`test_140*`, `test_141*`): 271 passed.

These counts are the same as on the branch's first commit.

With development 93c77a2b merged in (head cc1b2a31; only `CHANGES.md` conflicted, and both sides are kept), the same four runs give the same counts: 54; 1893 passed, 5 skipped, 7 xfailed, 1 xpassed; 493 passed, 4 skipped, 3 xfailed; 271 passed.

Cost of reading a product at the end of a chain of depth d: 1.9 µs at d=1, 3.9 µs at d=10, 25 µs at d=100. A plain snapshot reads in 0.2 µs. Constitutive chains are 2 to 3 deep.

## Not changed

- On a cycle of names, `x.value` and `2*x` still raise `RecursionError` in the existing code, as before. Refusing a cycle when it is assigned would be a separate change.
- The displacement solve's first step after a shear-modulus change takes 2 Newton steps instead of 1, because PETSc's GAMG reuses its interpolation. The answer is right, and with reuse off it matches a fresh solver. The tests allow one extra step.

Underworld development team with AI support from Claude Code
