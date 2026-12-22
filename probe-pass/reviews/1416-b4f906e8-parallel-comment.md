**Parallel review (np 2/3) of b4f906e8 — ready to merge on green from this review.**

A fresh build of the head; development acfea3ae (the merge base) for comparison, on a build with the same compiled sources. Run on a 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- **`tests/test_1407_saddle_point_at_rest.py`** (under mpirun): 2/2 at np 2 and np 3, three runs each. Development fails both cases at np 2 and np 3 with reason -6 (DIVERGED_LINE_SEARCH).
- **Regression sweep: 70 parallel files that build a Stokes, VE_Stokes, Stokes_Constrained or NavierStokes solver**, run at np 2 and np 3 on the head and on development. A pytest plugin logged every solve: converged reason, SNES and linear iterations, and the convergence reference.
  - np 2: 314 solves. Every one has the same reason and the same SNES and linear iteration counts on both builds, except one.
  - np 3: 328 solves, with the same single exception.
  - The exception is in `test_1179_velocity_nullspace_rank_without_cells_parallel::test_a_mode_with_the_wrong_component_count_is_refused_on_every_rank`: a Stokes solve whose initial residual is exactly zero (F_ref = 0). On development it ends at -6 after no iteration; it now converges (reason 2) after no iteration. It is the only solve in the sweep with F_ref = 0.
  - No solve that converged before stops earlier, and none converges in fewer iterations.
  - Test outcomes are the same file for file: np 2, 299 passed and 11 skipped on both; np 3, 303 passed, 1 failed and 7 skipped on both. The one failure is `test_1114_mg_coarse_gamg_parallel` at np 3, a known iteration-cap failure that predates this PR.
