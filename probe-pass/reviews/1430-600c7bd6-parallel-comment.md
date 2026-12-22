**Parallel adversarial review (np 1-4) of 600c7bd6, merged with development 4fb0ebbf — ready to merge on green from this review.**

A fresh build of the merged tree, checked by tree hash before any run; development 4fb0ebbf on the same build (identical compiled sources). 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- **The PR's tests, under mpirun at np 2, 3 and 4:**
  - `test_1405_maxwell_viscoelastic` 17/17. Development fails all 17.
  - `test_1406_viscoelastic_time_accuracy` 9/9.
  - `test_1404_integration_point_state_parallel` 2/2 and `test_1404_integration_point_state` 12/12.
  - `test_1403_elasticity_mixed` 21/21.
- **Relaxation against the closed form, at np 1, 2, 3 and 4.** A unit box is held in simple shear from t = 0 (u = (g y, 0) on every wall), with mu = 1, eta = 2 (tau_M = 2) and K = 5/3, on P2. The shear stress at every integration point at t = tau_M is compared with mu g exp(-1), on both the displacement and the mixed form:
  - **Backward Euler**, dt/tau_M = 0.1 and 0.05: 0.3855433 and 0.3768895, i.e. +4.80 % and +2.45 %. These are exactly the discrete (1 + x)^-n. The error ratio on halving dt is 1.960: first order.
  - **BDF2:** +0.454 % and +0.108 %, error ratio 4.202: second order.
  - The two forms agree to 1e-12. The stress is uniform over the points to 1e-12.
  - Across np 1-4 every value agrees to about 1e-12 relative, the solve's tolerance.
- **Units through the viscous term**, with reference quantities (1 km, 10 GPa, 1 kyr), mu = 30 GPa, eta = mu x 1 kyr, at np 2 and 3. Every result is the same on every rank.
  - Ten steps of 100 years, of 0.1 kyr and of 3.15576e9 s each give 0.385543289430 of mu g, the exact discrete backward-Euler value.
  - Refused: a viscosity in Pa; a negative viscosity; a step in metres; a plain float step and a dimensionless `sympy.Float` step; a zero step.
- **Read of the change:**
  - The variable-step BDF2 weights are right for the step ratio.
  - BDF2 falls back to backward Euler on the first step, after `reset_step_history()`, and at a step ratio of 1 + sqrt 2 or more. The ratio uses model-unit lengths, the same on every rank.
  - A step that does not converge leaves the state as it was and raises.
  - `_end_step` runs in a `finally`, so the law is always left between steps.
- **The 68 parallel files touching units, evaluation, integration-point fields or elasticity**, at np 2: 396 passed and 17 skipped on the head and on development, file for file.
