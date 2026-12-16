# Merge of development into feature/shear-band-length-scale: hunk resolutions

Branch head 114c472c, development 3e864c0c, merge base 262a2968.
The rule throughout: development's behaviour holds wherever the branch does not intend a change. Every coupled-field path is guarded by `if self._coupled_fields:`, or by a regularisation being set, so a solver without either emits development's DS and kernels.

## petsc_generic_snes_solvers.pyx (11 conflict hunks)

1. **Boundary helpers.**
   - Development replaced the bare `PetscDSAddBoundary_UW` call with `_add_boundary`. That function refuses a missing label, an empty stratum and a bad field id over all ranks, and returns the id through an out-argument.
   - Kept `_add_boundary`, and the branch's `_residual_fn` and `_jacobian_fn`.
   - Rewrote the branch's `_add_essential_boundary` to call `_add_boundary`, so a coupled field's Dirichlet condition gets the same refusals as a velocity one.
2. **`_plan_picard_warmup` docstring.** Combined. It names `rotated_bc.solve_rotated_freeslip` and describes the branch's staging, where a warm-up under `True` only compiles the blended Jacobian.
3. **`_adjoint_support`.** Took development's version. Development now routes the rotated free-slip adjoint (`solve_rotated_adjoint`) and refuses only fault contact, so the branch's TODO, which refused every rotated constraint, is out of date and dropped.
   - Open item: development's rotated adjoint knows nothing of coupled fields; see the rotated_bc section.
4. **`_adjoint_by_kernels`.** The union of both lists: rotated free-slip (development), natural conditions, coupled fields and block-constraint multipliers (branch) all take the matrix route.
   - Sending multiplier solvers to the matrix route is a change to a development path, intended by the branch: the multiplier pair's boundary Jacobian is not swapped by the kernel route.
   - Checked by the adjoint and constraint tests (numbers below).
5. **Stokes `__init__`.** Kept only the branch's `_coupled_fields` and `_coupled_essential_bcs`. Development moved the rotated and fault-contact attributes to `SolverBaseClass.__init__`, so the branch's copies were dropped.
6. **The large hunk (313 lines).** Git misaligned the branch's new methods against development's new `pressure_split` docstring. Resolved as development's text, then:
   - the branch's methods `add_coupled_field`, `_set_coupled_equation`, `remove_coupled_field`, `add_coupled_dirichlet_bc`, `_coupled_momentum_flux` and `_coupled_jacobian_block` are inserted in `SNES_Stokes_SaddlePt`, before `pressure_split`. Not in `SolverBaseClass`: development moved `add_rotated_freeslip_bc` there, and the branch's anchor followed it;
   - the branch's TODO in the constraint-mechanism check, which sits in `SolverBaseClass` on development, is kept.
7. **Essential conditions in `_setup_discretisation`.** Development's velocity and pressure loop is kept verbatim (`_add_boundary`, label `boundary`). The branch's loop for coupled-field conditions is added after it. The branch's rewrite of the velocity loop is dropped, so that loop is development's exactly.
8. and 9. **`get_local_field_is`.** Development's #1167 fix already takes every DOF of each point. That is what the branch's `every_dof=True` was for, so the branch's parameter is dropped and the coupled-field call uses the plain form.
10. **The Picard plan at Stokes `solve()`.** Took the branch's version: `staged_loop=own_loop`, and `picard = self._own_loop_picard` on the rotated path.
    - Intended change (acb3b642): a cold nonlinear rotated or fault-contact Stokes solve takes the automatic Picard step the standard path takes.
    - Decision with Louis; the fallback is reverting this hunk and dropping the two tests that depend on it (test_1018 cold start, one test_1078 case).
    - `src/underworld3/AGENTS.md` describes the old behaviour and is updated to match.
11. **The rotated branch of Stokes `solve()`.** Took development's `_solve_rotated_if_registered(...)` refactor. The branch's only change there was a TODO about instrumentation, now carried into that helper.

### Auto-merged regions, read for renamed calls

- `_guard_sqrts`: moved to module level; the body is identical to development's nested one apart from indent.
- `_setup_pointwise_functions` coupled block: `U_list`, `L`, `p_scalar`, `Gp`, `PF0_jac`, `_f0_flat` and `F1_for_jac` all exist under those names in development's function.
- `_setup_block_fieldsplit_options`: with no coupled fields, `group0 == ["0"]`, as development wrote. `_clear_block_fieldsplit_options()` returns at once when nothing was written.

## systems/solvers.py (1 hunk)

- Development builds F1 as `self._flux_closure(self.stress_deviator)` and applies the same closure to the Newton tangent (`_newton_flux`).
- The branch's F1 added `self._coupled_momentum_flux()` to the old stress expression.
- Resolved by taking development's F1 and adding the coupled momentum flux inside `_flux_closure`, only when coupled fields exist. F1 and the tangent therefore carry the same coupled flux, and the plain F1 is unchanged.
- The u-row against coupled-column block (`_coupled_jacobian_block`) differentiates `F1_for_jac`, which now includes it in both the exact and the `flux_jacobian` route.
- Navier-Stokes builds its own `_flux_closure` and keeps `_F1_carries_coupled_momentum_flux = False`, so `add_coupled_field` refuses a momentum flux there.

## constitutive_models.py (5 hunks)

Development's floor rule (`_require_residual_strength`, `_floor_is_off`, `_second_invariant`) and the branch's `_regularised_yield_stress` are combined at each meeting point:
- the viscoplastic viscosity;
- the rate-strengthening probe;
- the viscoelastic-plastic correction;
- the lagged split estimate, where development's #759 TODO is kept.

Without a regularisation, `_regularised_yield_stress(t)` returns `t`, so the expressions are development's.
`_require_residual_strength` still reads the user's `yield_stress` (development's rule). The shift is not a yield stress the user states.

**The multi-material indicator.** Development's `_level_set_weighted` (the flux weights, recomputed each call) is kept as it is. The branch's `_material_indicator` is kept for the regularisation mask, because the mask is compared by identity. Recomputing it every call would reset the model and rewire at every solve.

The cache holds expressions in the level-set variable's symbols, so a level-set update (new values, same symbols) does not make it stale. Its key now includes the variable, the number of materials and the normalisation, so replacing any of them rebuilds it.

## docs/developer/index.md, tests/test_1018

- Index: both sets of rows and toctree entries.
- test_1018: both. The branch's cold-start test is marked `tier_b`, a proven new test; development marks each test individually.

## utilities/custom_mg.py (4 hunks)

1-3. **Component count and the cross-partition fallback.** Development's version. Its component count is agreed across ranks (`agreed_allreduce`); the branch counted locally. Development's `"auto"` cross-partition rebuild (`_misplaced_outside_global_hull`) covers the case the branch handled with its own `no_local_coarse` test.
4. **New methods on both sides.** Both are kept: the branch's `_build_multifield` and development's patch (FAC) methods.

`build(solver, _var=None)` sends a solver with coupled fields to `_build_multifield` before development's `agreed_build`. A solver without them takes development's path unchanged. `_build_body` takes the variable as an argument, defaulting to `solver.Unknowns.u`. `_build_multifield` now sets the attributes development's callers read after a build (`fac_gate`, `patch_summary`, `level_transfer_stats`, `level_parent_rows`), to None or to empty lists.

## utilities/rotated_bc.py

- **Information keys.** Both: the branch's `picard_steps` and development's `continuation_switch_iteration`.
- **Loop shape.** Development's `range(max_it + 1)` measuring pass with the break at `iters == max_it`.
- **Switch rule.** The branch's rule: with `consistent_jacobian=True` the loop switches to Newton after exactly `picard` steps (`iters >= picard`, and not on the first iterate of a lifted datum). Development waited for the basin (`rnorm <= switch_rtol * ref`). With the cold start's one automatic step this switches at iteration 1, as development did. With an explicit `picard=N`, development took more steps than N (measured below). The maintainer ruled that the description "the rotated loop waits for the basin" was not a rule; `src/underworld3/AGENTS.md` now describes the step.
- **Linear solve target.** Development's `abs_target` / increment target. The branch's `lin_atol` was dropped: development's target does the same job and is the tested one.
- **Coarse-level transfers.** Development's per-level wall rotation (`rotated_split_transfers`, the fix for the zero coarse pivot) numbers the velocity alone. It is used only for solvers without coupled fields. With coupled fields the coarse levels keep the branch's Cartesian transfer and `_velocity_split_is`, which carries a TODO(BUG). Making the per-level rotation see coupled fields is follow-up work.
- `_complete_mode_on_coupled_fields` merged without a conflict. The mean |diagonal| used for scaling stays velocity-only.

## Behaviour changes on purpose

- **src/underworld3/AGENTS.md.** The rotated loop takes the standard path's Picard warm-up: the cold start's one automatic step, or an explicit `picard=N`, staged by its own loop and counted against its iteration cap (`_rotated_max_it`). Development's loop already counted every increment against the cap.
- **test_1078 states its residual strength.** Development's floor rule (#759) refuses a yield stress that reads fields while the floor is 0. Both halves of test_1078 (the hand-built coupling and the option) now set `yield_stress_min = 0.1`. Without it, the hand-built half failed with that refusal.
- **Adjoint routes.** `_adjoint_by_kernels` returns False for rotated free-slip, natural conditions, coupled fields and multiplier constraints. Those take the assembled-matrix route. The rotated adjoint refuses coupled fields until a finite-difference test covers them.

## Measurements: development 3e864c0c against the merge 9b47243c

Serial, one process per case, with `-vec_mdot_use_gemv 0 -vec_maxpy_use_gemv 0` so that repeat runs agree bit for bit. Each field is compared by the SHA-256 of its array (first 16 hex digits).

**Development's paths unchanged: identical u and p hashes.** The tested set:
- plain and multi-material Stokes;
- transversely isotropic;
- viscoelastic with BDF and with ETD (three steps);
- Nitsche, alone and with Dirichlet;
- rotated free-slip (linear);
- ThinSheet, alone, with Nitsche, and viscoelastic;
- cold Drucker-Prager on the standard path (single material and multi-material);
- VEP (three steps);
- geometric FMG;
- rotated free-slip with FMG (linear);
- a multiplier constraint (`Stokes_Constrained`, `add_constraint_bc`);
- a Coulomb fault contact in a viscous matrix.

The iteration counts are identical too. The only difference in this set: the rotated information dictionary now carries `picard_steps`.

**Rotated loop with a nonlinear rheology: changed on purpose.** Counts are nonlinear iterations of the rotated loop, Picard steps included.

| case | development | merge | converged fields |
|---|---|---|---|
| power law, rotated, cold | 8, no switch | 8, switch at 1 | identical hashes |
| power law, rotated, `picard=2` | 18, switch at 15 | 8, switch at 2 | \|u\| 2e-15, \|p\| 2e-13 relative |
| Drucker-Prager, rotated, cold | 5, no switch | 5, switch at 1 | \|u\|, \|p\| equal to 16 digits |
| Coulomb fault contact, viscoplastic matrix, cold | 13, **not converged** (line search stalled, residual 0.37 → 0.21, still in Picard mode) | 13, switch at 1, converged | — |
| the same, `picard=2` | 29, switch at 23 | 13, switch at 2 | u 5e-13 relative; p (mean removed) 3e-11 |

The last two rows are at tolerance 1e-10. Between those runs |p| differs by about 1e-3, and that difference is the arbitrary pressure constant: with the mean removed the pressures agree to 2e-11. The merge's cold solve matches development's `picard=2` solve to the same figures.

**Fault contact in a viscous matrix takes no automatic step.** The flux is linear and the nonlinearity sits in the interface law, so the cold-start rule does not fire. Development took no step either.

**The warm-up counts against the cap.** Each Picard step is one iteration of the rotated loop and counts against `_rotated_max_it` (default 50, or `snes_max_it`), as every increment already did on development.

**Stalls.** One cured: the cold viscoplastic fault-contact case. None caused in this set.

**Adjoint with a multiplier constraint.** A viscosity parameter, on `Stokes_Constrained` with `add_constraint_bc`, against a central difference (h = 1e-4):

| build | route | adjoint | central difference | relative difference |
|---|---|---|---|---|
| development | kernels | -6.5747803585e-04 | -6.5747701547e-04 | 1.6e-6 |
| merge | assembled matrix | -6.5747803585e-04 | -6.5747792599e-04 | 1.7e-7 |

The two routes agree to all 11 printed digits. The central differences differ in the sixth digit because the forward solves differ at solver tolerance.

**The branch's own tests against the branch head 114c472c.** test_1070, test_1075 and test_1078: 41 passed on both builds. Newton and Picard counts are identical in every one of the 32 tests that solve.

**Notch, micromorphic, ξ = 0, β = 0.1, l = 1 km, serial.** Refinements 1–3 use the exact linear solve. Refinement 4 uses the production Schur fieldsplit with the multi-field FMG velocity block (every linear solve to 1e-8), started from refinement 3. The report's numbers are from the branch before the merge.

| refinement | W (km), merge | Newton steps, merge | report |
|---|---|---|---|
| 1 | 4.28 | 5 | 4.28 (5) |
| 2 | 4.27 | 6 | 4.27 (6) |
| 3 | 4.26 | 6 | 4.26 (6) |
| 4 (FMG, grid-sequenced from 3) | 4.26, peak 1.18 | 5 | 4.26 / 1.18 (5) |

The campaign driver needed one change for development's floor rule. Its yield stress already carries the residual strength through `smooth_max(…, 0.02 C, 0.02 C)`, so the parameter floor is switched off (`yield_stress_min = -oo`), as the rule's message allows.

## After the merge commit

**The floor rule under the shift** (fc29d6d0). The residual-strength rule now counts a Micromorphic regularisation as reading a field. The reason: its shift enters the yield stress before the floor and reads the velocity and chi, so it can lower a yield stress that reads no field down to a floor of zero. Coverage:
- applies to all three yielding families;
- the test was shown failing first;
- the test_1078 fixtures that reach the flux or a solve state a residual strength of 0.1;
- the design note's example states its floor.

Development has no Micromorphic, so no development test or tutorial is affected.

**Three regressions found by the touched-area regression** (97837d49). Each was caught by a development test that passes on development and failed on the merge commit.
- **The cold-start rule reached the vector solvers' rotated path** (test_0018, test_1159). Development's own-loop solvers returned before the linearity probe. The probe reads `self.p`, which on a manifold sheet builds the lazy diagnostic pressure. Each sheet solve then ran an extra projection, recorded as the step's last solve. The automatic step now belongs to the Stokes loop only (`own_loop_cold_step`). The vector solvers keep development's explicit-only rule.
- **The adjoint after a Picard phase** (test_0022). Under `consistent_jacobian=True` the rotated loop ends with alpha = 0. `_newton_alpha_for_adjoint` reset it to 1 only under continuation, so the adjoint transposed the frozen tangent: 53 % off the finite difference on a cold power-law rotated solve. It now sets alpha = 1 wherever the blend is compiled. On development only an explicit `picard` before a rotated adjoint reached this.
- **test_1159's Stokes fault-contact case** expected no blend after a cold solve. It now expects the cold step: `picard_steps == 1`.

**A regression test for the adjoint after an explicit warm-up** (a54157c0). test_0022 gains a case that solves the fixture's rotated power-law problem with `picard=2` and compares the adjoint with a central difference. On development 3e864c0c the adjoint is 0.12454 against 0.19036 (53 % off); on 97837d49 the two agree within 2e-3. Tier B.

**The review record names machines by what they are** (8c4e9429). Wording only.

## Final measurements on the follow-up build (97837d49 code)

**Hashes.** The full set above, rerun on this build:
- every case that is identical to development on the merge commit is still identical, bit for bit;
- every rotated nonlinear case gives the same hashes and counts as on the merge commit.

Coulomb fault contact with a viscoplastic matrix, at the harness tolerance of 1e-6: 12 iterations, both cold and with `picard=2`. The table above is at 1e-10.

**Touched-area regression.** Development's test suite plus the branch's tests, run serially on this build: 1015 passed, 3 skipped, 4 expected failures, 0 failed. The skips are the standing ones:
- a swarm reduction test, skipped for a known bug;
- coarsening that needs mmg;
- a kernel forced only on x86.

## Landing (2026-12-16)

Development 16cdb560 (#1400, #1406, #1411, #1414) merged in as f17673af, with no conflicts. The two files both sides touch, the solver `.pyx` (development's proxy refusal in `_check_expression_meshes`) and `rotated_bc.py` (warning wording), read consistently. Rebuilt; the installed files match the source.
- Hash set: all 23 cases identical to the follow-up build, bit for bit, with the same counts.
- Touched-area regression (222 files, including swarm, proxy, units, evaluate, test_0846, 1070, 1078, 1168): 1983 passed, 10 skipped, 9 xfailed, 0 failed.
- The PR branch was fast-forwarded 114c472c → f17673af (no force). PR #1418.
