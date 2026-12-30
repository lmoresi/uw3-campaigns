## Arithmetic with a temperature needs kelvin; fields are declared in K

**This PR edits `src/underworld3/cython/petsc_generic_snes_solvers.pyx`: 16 lines, 12 removed and 4 added, in `SolverBaseClass`'s boundary-condition check (around line 6174).** It removes the offset-unit zero check. That check set `offset_unit` for a Dirichlet value on a field declared in degC or degF, refused a plain `0` there ("0 is not 0 K"), and said so in the ambiguous-value message. Fields can no longer be declared in degC or degF (below), so the case can't arise: the comment, the condition (`float(val) != 0.0`) and the message ("Zero needs none.") are simplified to match. Nothing else in that file changes.

### The problem

A temperature given in degC or degF is stored in kelvin, but arithmetic with it was read differently depending on its form:

- A named `1000 degC` times a named `3e-5 /K` gave 0.0382 (from 1273.15 K), with no message.
- The same product of plain quantities was refused.
- Sums and differences followed a set of offset rules (#1376, #1401).
- One element of a degC array was a bare number holding the degC magnitude, so `T.array.to("degC")[0, 0, 0] * alpha` gave 0.0300 for 1000 degC, again with no message. So did `C.flat[0]` and `C.take(0)`.

### The rule

Any arithmetic with a temperature in degC or degF is refused, with one message that says what to write instead: `uw.quantity(20, "degC").to("K")` (for an array, `A.to("K")`), and a temperature difference in K. The rule covers:

- plain quantities, and named expressions, both when built and when read (unwrapped, evaluated or compiled), so a named expression reassigned to degC after it was used is refused too;
- arrays (`uw.quantity(array, "degC")` and unit-aware arrays in degC), their reductions and NumPy functions;
- one element of such an array (`A[0]`, `A.item(0)`, iterating, `A.flat[0]`, iterating `A.flat`, `A.take(0)`), which is now a 0-d array in degC: arithmetic with it is refused, `.to("K")` converts it, and `print`, f-string formatting, `float()`, `round()` and plotting still give the degC number. Assigning such an element into a K field converts it (`T.array[...] = C.flat[0]` stores 1273.15 K for 1000 degC);
- a reference temperature given in degC or degF;
- fields: mesh, swarm and surface variables are declared in K, and one declared in degC or degF is refused.

### Still accepted

- Giving a value in degC: `T.array[...] = uw.quantity(20, "degC")` stores 293.15 K, and a degC boundary value on a K field converts.
- Reading a result in degC: `T.array.to("degC")`, `evaluate(...).to("degC")`, comparisons, sort, median, mean and max.
- Old files: a field saved in degC is read into a field in K, with one notice. Mesh and swarm variables give the same notice. The notice is given after the read's collective verdict, so with warnings turned into errors it raises on every rank (it raised on rank 0 alone, and the other ranks waited in the read's next collective). A swarm file whose `units_metadata` is JSON but not a dict is read as before (it made rank 0 alone raise `AttributeError`).
- Explicit forms that give the plain degC numbers, with no check: `float(t)`, `A.tolist()`, `np.asarray(A)`, `A.magnitude`, `A.view(np.ndarray)`, and a list of elements made into an array, `np.array([A[0], A[1]])`, which is read like `np.asarray(A)`. Arithmetic on what they give is the user's.

### Also changed (behaviour to note)

Arithmetic on a 0-d array with units gave a bare number with its units dropped; it now gives a quantity, as a reduction does (`M0 * 3` is 6 m; `e += M0` keeps metres). With it:

- `abs()` and `round()` of such a quantity give a quantity in the same units: `UWQuantity` gains `__abs__` (refused for a point on a degC/degF scale, as negation is) and `__round__`/`round()` (`round(q)` with no digits gives an int, as for a number).
- `json.dumps` of such a result, or of a degC element, raises `TypeError`; it gave the number. Use `float()` or `.magnitude`.
- `np.array([r1, r2])` of such results is an object array of quantities; its sum is still right.
- `str()` and f-string formatting with a format spec include the units (`"6.0 [meter]"`, `"6.00 [meter]"`); `'%.2f'` still gives the number.

### Tests

- New `tests/test_0705_temperature_arithmetic_needs_kelvin.py`: every form above, in both modes (with and without reference quantities), against hand values. The element, `.flat`/`.take()` and `abs()`/`round()` tests fail on the code before each fix (the last set: 76 failures on the pre-fix files); the collective-notice tests hang at 2 ranks on the pre-fix files.
- The tests that encoded the old offset rules (#1376, #1401) are rewritten to the new rule.
- Results on this head (2cc2e96c, development 7ab5cf88 merged in):
  - Full suite (excluding `tier_c`), run in three parts: 7456 passed, 0 failed (39 skipped, 17 xfailed, 2 xpassed).
  - `test_0705` at 2 and 4 MPI ranks: 360 passed, 4 skipped on every rank.
  - Label and coverage gates pass.

Machine: a 96-thread Linux workstation (single system image; Intel Xeon Gold 6240R, AVX-512; MPICH).

Supersedes the offset rules of #1376 and #1401.

Underworld development team with AI support from [Claude Code](https://claude.com/claude-code)
