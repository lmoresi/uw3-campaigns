# Solver-file changes in the shear-band merge, against development

Merge head 29753c84 on merge/shear-band-length-scale-development; development 3e864c0c.
petsc_generic_snes_solvers.pyx is the only .pyx file changed: 31 hunks, +584 / -82.

## 1. Coupled volume fields: inert unless a field is added (~520 of +584)
add_coupled_field(field, F0, F1, momentum_flux) solves an extra field in the same Newton system as u, p (micromorphic regularisation, Cosserat tests). Hunks: _CoupledField record + add_coupled_field; DM/DS registration; residual/Jacobian blocks and essential BCs; Schur split 0 takes u + coupled fields; adjoint takes the assembled-matrix route with a coupled field and refuses rotated wall + coupled field (unverified against FD); describe()/constraint inventory. _guard_sqrts moved to module level unchanged.
Safe for existing models: every reader guarded by `if self._coupled_fields:`. Evidence: u/p hashes identical to development for 19 cases (plain, multi, TI, VE BDF/ETD, Nitsche x2, rotated, ThinSheet x3, VP, multi-VP, VEP, FMG, rotated FMG, multiplier constraint, viscous Coulomb fault); regression 1015 passed, 0 failed.

## 2. Picard warm-up in the rotated loop: changes iteration counts on purpose
_plan_picard_warmup(own_loop_cold_step); the Stokes rotated / fault-contact loop takes the standard path's cold-start Picard step (or explicit picard=N), counted against the loop cap. ThinSheet rotated path keeps development's explicit-only rule, no linearity probe.
Evidence (serial, development -> merge): power law cold 8 -> 8 (identical hashes); power law picard=2 18 -> 8 (same answer to 2e-13); DP cold 5 -> 5 (16 digits); Coulomb fault in VP matrix cold, tol 1e-10: 13 NOT CONVERGED -> 13 converged; picard=2 29 -> 13. test_0846 fails on development, passes on merge at np 1/2/4 with identical counts.

## 3. Adjoint after a blended solve (97837d49)
_newton_alpha_for_adjoint sets alpha = 1 whenever the blend is compiled (development: only under continuation). Development: rotated power-law adjoint with picard=2 is 53 % off (0.12454 vs FD 0.19036); merge within 2e-3 (test_0022, fails on development). Multiplier-constraint adjoint agrees across routes to 11 digits.

## Reviews
Adversarial serial review: READY, five Lows, none High/Medium; 1, 2, 5 fixed. Parallel review: READY; branch counts equal pre-merge branch at np 2/4; development paths identical across np; moving level set correct; coupled-flux tangent gap now tested (passes np 1/2, fails two mutants).
Coarse-level scatter: probe with ranks owning no coupled-field dofs on a coarse level found no fault (np 1-4 identical, 47 its, same digits as native; nothing hung). Robustness follow-up recorded, not fixed: an exception inside that scatter is not agreed across ranks.
Notch on the merged build (a54157c0, np 8, beta 0.1, l 1 km): refs 3/4/5 converged in 6/5/5 Newton, W_int 4.26/4.26/4.26 km = REPORT.md; peak 1.18; estimator 4.617/4.635/4.640. About 48 core-h. Later side-branch commits change only the Micromorphic default refusal, docs, a script and tests.
No open items.
