# Shear-band merge (merge/shear-band-length-scale-development): parallel half of the review

Verdict: **READY** (from the parallel half). Not on a PR yet; nothing posted to GitHub.

Heads:
- library at 8c4e9429. Later heads were checked: 97e81d55 adds the reference script and a docstring; c9bdc899 and b7d1d73d change the Micromorphic default modulus and its docstring, Python only, run as an overlay.
- Fresh builds, identity checked before runs: wt-sbmerge (8c4e9429) and wt-sb114 (114c472c, own pixi.lock).
- Development 3e864c0c as an overlay on a build with matching compiled sources.

Machine and resources: a 96-thread Linux workstation (Xeon Gold 6240R, MPICH), 8 cores.

## (1) Newton/Picard counts, np 2 and 4, against the branch head 114c472c
- A pytest plugin logged every solve: the rotated loop's own count where it ran, SNES iterations otherwise, and the tolerances.
- Merge and branch counts are identical in every common solve at np 2 and np 4:
  - test_1070 serial file: 36 solves, 176 iterations;
  - test_1078 serial file: 7 solves, 141;
  - parallel test_1070 rotated: 8 or 9 solves, 35 or 36;
  - parallel test_1075: 2 solves, 22;
  - parallel test_1078: 2 solves, 50.
  All pass at np 2/4. test_1078 at c9bdc899: serial file 13 passed (with the new refusal), parallel file 2 passed, at np 2 and 4.
- Mutant check (the coupled flux left out of _flux_closure, hence out of the tangent):
  - The test suite does not catch it: the closure enters the tangent only when the model supplies flux_jacobian, and no 1070/1078 case has a coupled momentum flux together with flux_jacobian.
  - A probe with test_1070's Cosserat field (momentum_flux), a power-law viscosity, consistent_jacobian, flux_jacobian = flux and snes_rtol 1e-10 does catch it. The merge takes 11 iterations at np 1, 2 and 4, with or without the surrogate. The mutant with the surrogate takes 33–36 and stops on the step test (reason 4). The margin is 3x or more.
  - Suggestion: add that case as a test.

## (2) Moving level set, np 4 (multi-material, Micromorphic masked by its level set; rtol 1e-10)
- (i) Value move, the same IndexSwarmVariable moved: matches a fresh model to 4.5e-11.
- (ii) Variable swap: matches a fresh model to 2.2e-16.
- Mutant (the indicator cache never refreshed): (ii) is off by 5.6e-2. (i) passes, as designed: the cache holds the level set's symbols, so a value move cannot leave it stale.

## (3) Development-path identity, np 1/2/4 (W1's reference_cases.py at 97e81d55, unchanged)

| case | tol | merge its | development its | merge vs development |
|---|---|---|---|---|
| rotated | 1e-10 | 1 | 1 | same digits at each np |
| rotated-fmg | 1e-9 | 1 | 1 | same digits at each np |
| rotated-plaw (cold) | 1e-9 | 8 | 8 | same digits at each np |
| rotated-plaw-picard2 | 1e-9 | 8 | 18 | same answer, |u| agrees to 1e-12 |
| coulomb-vp (cold) | 1e-6 | 12, converged | 13, not converged | development stalls on a wrong answer |
| coulomb-vp (cold) | 1e-10 | 13, converged | 13, not converged | same |
| coulomb-vp-picard2 | 1e-6 | 11 | 28 | same answer |
| coulomb-vp-picard2 | 1e-10 | 12 | 29 | same answer |

- The counts are identical at np 1, 2 and 4 in every case, merge and development.
- |u| (global vectors) at 1e-10, np 1/2/4:
  - rotated: 1.306508733659399e-01 / ...659737e-01 / ...659756e-01;
  - coulomb-vp: 1.570489856793691e+01 / ...793724e+01 / ...793712e+01.
- |p − mean| at 1e-10 for coulomb: merge 3.370196425e-02 at every np, cold and picard 2. Development cold gives 2.793186e-01 (wrong, stalled); development with picard 2 gives 3.370196425e-02.
- Raw |p| differs between np by the arbitrary pressure constant.
- My rotated numbers equal W1's laptop values to the last digit. On the irregular coulomb mesh, hyperion's |u| differs from W1's by about 1e-6, on the merge and on development alike, which agree with each other here. That is the platform's mesh generation, not the code.

## (4) Cold-start Picard on the rotated loop
- Annulus, rotated free slip on both walls, cold, picard default and picard 2, tolerances 1e-6 and 1e-10, np 1–4.
- The counts are identical at every np:
  - vp: 2/3 at 1e-6 and 3/3 at 1e-10;
  - vp_dp: 2/3 and 3/4.
- The switch iteration and the Picard steps are as requested.
- vp: |u| and |p − mean| agree across np to about 1e-12 at 1e-10.
- vp_dp: |u| differs across np by about 1e-6 at any tolerance. Development gives the same numbers to every digit, so this predates the merge: the yield stress 0.2 + 0.3 p reads a pressure that both-wall free slip fixes only up to a constant, and the constant each partition picks enters the yield stress. Suggested as a row (a p-dependent yield with a pressure null space).

## Addendum (2026-12-13): H6's Low 4, custom_mg._build_multifield outside agreed_build
- Case: custom FMG on a split holding a coupled P1 field chi (two-way, eta = 1 + 5 chi^2), with an independent two-cell coarse level. At np 3, rank 0 owns no coarse cell; at np 4, ranks 1 and 3 own none, so they hold no chi dofs on that level. Tolerance 1e-8 (probe: mg_multifield.py).
- No hang, and no difference: 47 Newton iterations, |u| 3.799151573906e-01 and |chi| 1.254179264767e+00 at np 1, 2, 3 and 4. np 3 and np 4 were each run twice. The native solver, with no custom FMG, gives the same 47 and the same digits.
- So ordinary input through the scatter is rank-safe. What stays a robustness note: an exception raised inside the scatter on one rank would not be agreed, as H6 says. Not a blocker.
