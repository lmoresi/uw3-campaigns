**Parallel review of the #1439 delta (a798ae0b to dcdb63b6, np 1-4) — ready to merge on green from this review.**

Both findings of the earlier parallel review are fixed, and nothing new was found in parallel. The head is level with development cb11df41 and changes only Python files. Run as an overlay on a build of the identical compiled sources and lock, with development cb11df41 for comparison. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- **A `Piecewise` cohesion, friction angle or hardening** now steps. Each was run on the PR's load path (load, unload, reverse, turn) with one value in the corner x, y < 0.25 and another elsewhere: cohesion C or 100 C, friction angle 0.1 or 0.5, hardening 0 or 0.5. All three ran in both forms at np 1, 2 and 4, and cohesion at np 3 too.
  - The global accumulated plastic strain agrees across np to 5e-13 at every step, and the Newton counts are identical.
  - At np 4 the corner's return holds only on the last rank for cohesion and hardening.
  - A weak corner makes the strain non-uniform, so this probe has no per-point oracle. The PR's closed-form weak-layer tests (`test_1410`, below) cover per-point values.
- **A value refused on one rank only** is now refused on every rank. The PR's `test_1410_elastoplastic_parallel` covers cohesion, initial stress, friction angle and penalty, and passes 5/5 at np 2, 3 and 4. On the earlier head the same case hung.
- **The new collective calls** (`_carries_a_stress_at_rest`, the round-off floor, the apex warning) are reached on a mesh of 4 cells where two of four ranks, or one of three, own none:
  - Maxwell, three steps and then a repeated solve at its own answer: reason 2 on every rank, with 0 Newton iterations for the repeated solve.
  - Drucker-Prager pulled past the apex with no hardening: the displacement form steps and every rank warns once; the mixed form raises on every rank.
- **A failed step restores everything on every rank.** After two steps (hardening 0.1), the hardening is removed and the load raised to 3 C. Every rank raises (reason -3 in the displacement form, -6 in the mixed form). The displacement, pressure and state are bit-identical to before, on every rank, at np 2, 3 and 4. The next step (1.1 C, hardening back) is accepted on every rank.
- **Linear elasticity, Maxwell and power law**, both forms, four steps:
  - np 2 and 4 agree with np 1 to about 1e-8, the solve tolerance (the global max of the displacement and its values at four points, read collectively). The Newton counts are identical at every np.
  - The head is bit-identical to development cb11df41 at np 1 and 2, and agrees to 1e-12 at np 4, with the same Newton counts. Development is not bit-reproducible run to run at np 4.
- **The PR's tests:**
  - `test_1410_elastoplastic` 50/50, `test_1403_elasticity_mixed` 32/32, `test_1404_integration_point_state` 14/14 and `test_1405_maxwell_viscoelastic` 35/35, at np 2 and 4.
  - `test_1410_elastoplastic_parallel` 5/5 at np 2, 3 and 4.
  - On development `test_1403` passes the 22 tests it has, and `test_1405` the 19 it has (np 2).
- **Low:** the apex warning is issued on every rank, so np copies appear in a run's output. The #1432 notice is issued on rank 0 only.

**Not run:** the serial review's thick cylinder in parallel; the stopping rules' edge cases (a user's own `snes_stol`, rotated free slip, a stiff-spring datum), which are with the serial review.

Underworld development team with AI support from Claude Code
