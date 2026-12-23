**Parallel review (np 1-4) of a798ae0b — CHANGES.**

No wrong values in parallel. There are two findings to fix in the same round as the serial review's: a High (a cohesion, friction angle or hardening given as a `Piecewise` fails at the first yielding step) and a Medium (a range refusal on one rank only hangs the others).

The head is level with development 3688dff6 and changes only Python files. Run as an overlay on a build of the identical compiled sources and lock, with development 3688dff6 for comparison. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

**High: a `Piecewise` parameter fails at the first yielding step.**
- **What fails:** a cohesion `C0 * Piecewise((1, x < 0.5), (100, True))`, a weak zone, solves the step, then the state update raises `TypeError: invalid entry 0 in condlist: should be boolean ndarray` from numpy's `select`.
  - It fails the same way with the condition on `mesh.CoordinateSystem.N` or on a mesh field.
  - A `Piecewise` friction angle or hardening modulus fails in the same update with `evaluate_at_integration_points: the expression depends on ['N.x', ...], which is neither a field of the mesh nor a coordinate`.
- **What works:** smooth expressions of position, and mesh fields, for all three parameters.
- **Where the fault is:** Maxwell with a `Piecewise` viscosity steps on development and on the head, so the store handles a `Piecewise` parameter. The fault is in the new law's yield test: the user's `Piecewise` sits inside the relations of `elastic`, which is the folding the PR describes for its own floor.
- **Parallel behaviour:** the error is raised on every rank, with no hang, at np 2.
- **Fix:** a weak zone given as a `Piecewise` is the usual way to set one, so this needs a fix and a test with a `Piecewise` cohesion.

**Medium: a range refusal on one rank only hangs the others.**
- **Case:** a cohesion set to -1 through `.sym` on rank 1 only, then a solve.
- **What happens:** at np 2, rank 1 raises `Parameters.cohesion must be positive` and rank 0 goes into the solve and waits in an allreduce until the time limit. The supervisor reports rank 0 in the solve and rank 1 at module level.
- **How likely:** parameters are normally the same on every rank, so this needs a parameter computed from rank-local data.
- **Fix:** the check runs at every solve, so agreeing on it costs one allreduce of a flag (`_refuse_parameters_out_of_range`, and the initial-stress refusal beside it).

**Correct in parallel:**
- **The non-finite update on one rank is agreed.** With NaN in a state on rank 1 only at np 4, rank 1 raises `FloatingPointError ... not finite ... in 372 of 372 entries on this rank`. Ranks 0, 2 and 3 raise `another rank failed while evaluating`, and nothing is written on any rank.
- **Load path with unloading, np 1, 2, 3 and 4.** The PR's path loads past yield, unloads, yields in reverse, then turns. It was run for J2 in the displacement form; Drucker-Prager with hardening in the mixed form, with and without a penalty; and 3-D Drucker-Prager with hardening in the mixed form.
  - At every step and every np, the plastic strain and the accumulated plastic strain match the scalar return to at most 1e-12.
  - The global sum of the accumulated plastic strain agrees across np to 7e-13.
  - Newton takes 3-7 iterations a step and is the same at every np. The exception is the unloading step of the perfectly plastic displacement form: 9, 4, 7 and 9 at np 1-4, with the same answer.
- **Ranks where no point yields while others do.** The cohesion is 100 times higher outside the corner x, y < 0.25, written with a steep tanh because of the High finding. At np 4 only rank 3 has yielding points, and the run steps without a hang.
  - Every step's figures and Newton counts are identical at np 2 and np 4.
- **The 3-D case:** the PR's tests include the 3-D strain path and the 3-D frictional bar on corner rollers. Both pass at np 2, 3 and 4, and the 3-D path above agrees across np.
- **Prandtl's footing,** h = b/2:
  - mixed form 5.331097 C (+3.69%), displacement form 5.690366 C (+10.67%);
  - identical to 7 digits at np 1, 2 and 4, matching the PR's table;
  - Newton per step near collapse differs with np (mixed: 23, 12 and 9 at the last step).
- **The PR's tests:**
  - `test_1410_elastoplastic` passes 29/29 at np 2, 3 and 4. `test_1404_integration_point_state` (14) and its parallel file (2) pass at np 2 and 4.
  - **Mutant:** with the hardening dropped from the return's denominator, the strain-path test fails on all 4 hardening cases at np 2 and passes the 3 without.
- **Maxwell and power law are unchanged.** `test_1405` passes 19/19 and `test_1409` 21/21 at np 2 on both builds. The power-law relaxation (n = 3, two time steps, np 2) is identical to development in every printed digit, Newton counts included.

**Past collapse, np 1-4: the same reason and decision on every rank.** Each step gathers every rank's (accepted or raised, SNES reason, Newton count, residual norm) and compares them.
- **Footing driven past its limit,** settlement 0.02-1.5, both forms: in every step at every np, all ranks hold the same tuple.
  - The accepted steps end on reason 2. The raised ones end on -3, -5 or -6 on every rank.
  - The level stays at 5.3322 C (mixed) and 5.697 C (displacement).
  - Near collapse, which steps hit the 50-iteration cap depends on np. The mixed form's deepest step is accepted at np 2 and 4, and raised at np 1 and 3. Where it is accepted, the level is the same.
- **Pure shear by tractions above the cohesion (J2, no hardening, no equilibrium),** 1.02, 1.2 and 2 C, np 1, 2 and 4: every rank raises (mixed reason -6, displacement -3). Below yield every rank accepts in one Newton step. The figures are the same at every np.
- Neither case reproduced the reason-4 acceptance of the serial review's blocker, which needed a finer mesh past the limit load. Where SNES stops, its reason is global, and the accept-or-raise decision follows it on every rank.

**Not run:** a 3-D footing; the serial review's thick cylinder at h 0.07 in parallel.

Underworld development team with AI support from Claude Code
