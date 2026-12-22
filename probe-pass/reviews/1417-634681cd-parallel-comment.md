**Parallel review (np 1-4) of 634681cd: CHANGES. Two parallel tests still assume the old behaviour; the library change itself behaves as intended in parallel.**

Python only, so run as an overlay on a build with the same compiled sources and lock; development 16cdb560 (the merge base) for comparison. Run on a 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

**What holds:**
- `tests/test_1168_rotated_direct_route_given_normal.py` (the PR's direct-route test, under mpirun): 1/1 at np 2, 3 and 4. On development at np 2 it fails: integral of div u -8.37e-7 against a bound of 5.7e-13.
- `tests/parallel/test_1168_rotated_given_normal_matches_default_parallel.py`: 1/1 at np 2, 3 and 4. On development at np 2 it fails: the normals differ by 5.2e-2.
- `tests/test_1168_rotated_given_normal_constrains_along_the_mesh_normal.py` (under mpirun): 2/2 at np 2 and 3. On development at np 2: 2 failed (3.2e-1 apart; error 3.4e-1 at cell 0.05).
- **Manufactured shell** (`SphericalShell(1, 0.5)`, cell 0.3, both walls rotated free slip, P2/P1, MUMPS on the velocity block; both the poloidal and the toroidal solution), at np 1, 2, 3 and 4. The velocity error, modulo rigid rotation, is the same at every np, and the given normal X/|X| equals the default normal in every digit shown:

  | kind | essential control | rotated, default normal | rotated, normal = X/\|X\| | development np 2, normal = X/\|X\| |
  |---|---:|---:|---:|---:|
  | pol | 8.624e-02 | 1.036e-01 | 1.036e-01 | 1.013e-01 |
  | tor | 3.082e-03 | 1.415e-02 | 1.415e-02 | 1.501e-02 |

  The given-normal warning no longer prints. The mean-pressure offset varies with np, the same way in the essential control, because the pressure constant is a null space. Without a gauge it carries no information, and the velocity is unaffected.
- **46 parallel files touching rotated free slip, at np 2:** every file except the two below matches development file for file. At np 3, all 46: green except the two below and `test_1114[rotated]`, a known np 3 iteration-cap failure that predates this PR and shows on development's builds too.

**Changes needed (both are tests the PR's serial updates did not reach):**

1. **`tests/parallel/test_1064_rotated_freeslip_parallel.py`, two failures at np 2 and np 3.** The custom-FMG and mesh-owned-FMG annulus with the given radial normal check an accuracy anchor of velocity L2 0.01906961759626. The head gives 0.01875698821375 at np 2 and 0.01875698821376 at np 3, 1.6 % away against rtol 1e-2. That is the intended effect of constraining along the mesh normal, and it is the same answer at both np. Only the anchor `ANCHORS["annulus_fmg"]` needs updating, with its reason, as was done for `L2_EXACT` in the serial test_1142. The leakage anchors in the same tuple should be re-measured at the same time.
2. **`tests/parallel/test_1142_rotated_exact_mode_projected_pc_parallel.py` crashes rank 0 at np 2 and np 3** (SIGSEGV, MPI exit 59, nothing reported). The test builds the wrapped radial-normal annulus that the serial file moved away from. On the head that annulus has no exact mode: `projected_null_modes` is 0 on every rank and the velocity PC is a plain `mg`. On development it is 1, through a Python PC. Line 66's `getPC().getPythonContext()` on a non-Python PC then segfaults inside petsc4py, which takes the whole MPI job down rather than failing the test. The solve itself converges on the head (KSP reason 3, 5 inner iterations). The fix is the serial file's: use the factory annulus, which declares its rotation, so one mode is projected. Checking the PC type before calling `getPythonContext()` would make a future change fail cleanly.

Not counted: the changed serial rotated files run under mpirun at np 2. They are not written for MPI and fail on development too (test_1018_rotated_freeslip and test_1018_rotated_nodal_normal stop at the silence limit on both; test_1066 fails 4 on the head and 5 on development; test_1131 stops at the silence limit on the head and fails 8 on development; test_1142 passes 16/16 on the head). Rank-dependent failures in a serial file leave the ranks in different collectives, so these say nothing about this PR. The serial half covers them.
