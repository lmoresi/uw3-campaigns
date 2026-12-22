**Serial review of 06e4a431 — ready to merge on green from this review. Two Lows, neither blocking.**

The head merged with current development 5e9a678c: the merge is clean, and adds only development's `rotated_bc.py` change and `test_0022_rotated_direct_lu_exact_modes.py`. Run on a build of the head's compiled sources, which the merge doesn't change. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- **Gates** on the merged tree: `check_deprecated_patterns.py` exit 0; `check_test_coverage.py` exit 0. All 597 test files are reachable from `scripts/test.sh`, including the new `test_1403_elasticity_mixed.py`.
- **Tests, serial:** `test_1400_solid_laws` 12, `test_1401_elasticity_static` 23, `test_1402_elasticity_units` 15, `test_1403_elasticity_mixed` 19. 69 passed, none failed.
- **Docs:** `sphinx -b html docs` exits 0.
  - No warning on any page or docstring the PR changes: the elasticity guide, both design notes, the boundary-condition rulings, the developer index, the solver API page, `elasticity.py`, `_solid_laws.py` and `constitutive_models.py`'s new method.
  - `KINEMATIC_DECLARATIONS_2026-12` and `ELASTIC_DISPLACEMENT_SOLVER_2026-12` are in a toctree.
  - The only nearby warning is in `ViscoElasticPlasticFlowModel.__init__`'s docstring, which the PR doesn't touch.
- **Read against `KINEMATIC_DECLARATIONS_2026-12.md`.** The code does what the note says of the interim hook:
  - The base `_refuse_unknowns` refuses nothing.
  - The solid laws' override is the `kinematics` check, which their `Unknowns` setter calls.
  - The generic setter calls it first on an instance, before `order`, `Unknowns` or `Parameters._solver` is touched. In parallel, a refused instance is left exactly as it was.
  - `Elasticity_Mixed` refuses Nitsche, faults, a pressure null space, a pressure gauge, DEVSS and an advective time step, as documented. Its penalty is checked against K/mu when set and again at every solve.

**Lows:**
1. **The class branch of the generic setter does not call the hook.** For a class, the setter runs `model_or_class(self.Unknowns)`. A solid law is refused today only because its own `Unknowns` setter calls `_refuse_unknowns` during construction. Step 3 of the note's migration moves the check into the base `_refuse_unknowns` and removes the solid laws' override. Unless the base `Unknowns` setter, or the class branch, then calls the hook, a class would no longer be refused while an instance would. Worth one line in the note's step 3, or calling the hook from the base `Unknowns` setter now.
   
   Also, outside this PR: the class branch assigns `_constitutive_model` before it sets `order`. The instance branch was ordered so that "a model that refuses the order is never assigned", but the class branch was not.
2. **`Elasticity_Mixed.pressure` raises `AttributeError: 'NoneType' object has no attribute 'K'` before a law is set.** `constraints` and `saddle_preconditioner` handle the missing law (they return `div u` and `None`); `pressure` doesn't. A clear message, or `p.sym[0]` while there is no law and no penalty, would match its neighbours.
