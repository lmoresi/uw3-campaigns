**Parallel review (np 1-4) of c622184e — ready to merge on green from this review.**

The branch is behind development, so it was tested merged: development b3f23290 plus the head's five files, none of which development has changed since the merge base. Only Python files change. Run as an overlay on a build of the identical compiled sources and lock, with development b3f23290 for comparison. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- **The PR's tests at np 2, 3 and 4:** `test_1409_power_law_creep` 18/18, `test_1404_integration_point_state` 13/13, `test_1404_integration_point_state_parallel` 2/2, `test_1405_maxwell_viscoelastic` 19/19, `test_1408_gravity_restoring_traction` 11/11.
  - On development `test_1409` does not collect (no `PowerLawRatio`).
  - **Mutant:** with the ratio kernel cut to one Newton iteration, `test_1409` fails 16 of 18. The tests do check the radial return.
- **Relaxation at fixed strain, n = 3, mixed form, backward Euler, against the closed form:**
  - np 1, 2, 3 and 4 agree to 12 digits: tau/tau_i = 0.592345 at dt 0.1 and 0.585054 at dt 0.05, against 0.577350. The error ratio on halving dt is 1.946 (first order).
  - The displacement form at np 2 gives the same numbers to 1e-11.
  - n = 5 at np 2 and 3: errors +1.88e-2 and +9.71e-3, ratio 1.938, identical across np.
  - Newton takes 5-6 iterations per step. The value spread across ranks is at most 4e-11.
- **Steady simple shear at a constant rate, n = 3, np 2 and 3:** tau = 1.0 and 2.15443 at rates 1 and 10, equal to the closed form to 4e-14. The slope d log tau / d log rate is 0.333333 = 1/n.
- **Units model, np 2 and 3:** `stress`, `stress_deviator`, `pressure`, `strain` and `law.flux` all evaluate before and after the first two steps, through both `evaluate` and `global_evaluate`, with stresses in Pa. `global_evaluate` is the same on every rank. The first step gives 27.65 MPa, the hand radial return.
  - Refused on every rank: exponent 2 given as a quantity, a string, an infinite exponent, a reference stress in Pa s, and a negative reference stress.
  - At np 3, the rank-local `evaluate` of a stress differs between ranks by about 1e-10 relative. The linear elastic law on development does the same, so it predates this PR.
- **The 55 parallel files touching evaluation, units, integration-point state or elasticity**, at np 2: 335 passed and 14 skipped on the head and on development, file for file the same. `empty_rank_fixtures` and `ptest_003_swarm_projection` (a helper and a script, not pytest files) behave the same on both builds.

**Not run:** 3-D in parallel; BDF2 in parallel; a power-law run on a refined hierarchy.

Underworld development team with AI support from Claude Code
