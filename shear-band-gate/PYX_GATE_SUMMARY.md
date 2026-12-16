# Solver-file changes in the shear-band merge, against development

`petsc_generic_snes_solvers.pyx` is the only `.pyx` file that changes between development (3e864c0c) and the merge head (29753c84). The diff is 31 hunks, +584 / −82. The hunks fall into three groups.

## 1. Coupled volume fields: inert unless a field is added (about 520 of the +584)

**What.** `add_coupled_field(field, F0, F1, momentum_flux)` solves an extra field in the same Newton system as u and p. The micromorphic regularisation and the Cosserat tests use it.

**Hunks.**
- the `_CoupledField` record and `add_coupled_field` (222 lines);
- the DM field and DS registration (`_setup_discretisation`, `getDS`, `get_local_field_is`);
- the field's residual and Jacobian blocks (`_setup_pointwise_functions`) and its essential conditions, with two small `cdef` helpers (`_residual_fn`, `_jacobian_fn`, `_add_essential_boundary`);
- split 0 of the Schur fieldsplit takes u plus the coupled fields (`_setup_block_fieldsplit_options`);
- the adjoint takes the assembled-matrix route when a coupled field is present, and refuses a rotated wall plus a coupled field (not yet verified against finite differences);
- `describe()` and the constraint inventory list the field.

`_guard_sqrts` moves out of `_jacobian_unwrap` to module level, unchanged, so the frozen source of a coupled row can use it.

**Why it is safe for existing models.** `_coupled_fields` is empty on an ordinary solver, and every reader is guarded by `if self._coupled_fields:`. Evidence, on bit-identical serial runs (GEMV paths off):
- **unchanged hashes:** the u and p hashes match development for plain, multi-material, transversely isotropic, VE (BDF and ETD), Nitsche (both forms), linear rotated, ThinSheet (three cases), viscoplastic, multi-material viscoplastic, VEP, FMG, rotated with FMG, a multiplier constraint, and a viscous Coulomb fault;
- **regression:** 1015 tests passed with 0 failures, development's suite plus the branch's.

## 2. Picard warm-up in the rotated loop: changes iteration counts on purpose

**What.**
- `_plan_picard_warmup` gains `own_loop_cold_step`.
- The Stokes rotated free-slip and fault-contact loop now takes the standard path's warm-up: the cold start's one automatic Picard step, or an explicit `picard=N`, counted against the loop's iteration cap.
- Development took no automatic step there and staged `picard=N` late.
- The vector solvers' rotated path (manifold ThinSheet) keeps development's rule: an explicit `picard=N` only, and no linearity probe. Probing would build the sheet's lazy pressure on every solve.
- `_capture_rotated_report` records the steps taken; `solve()` passes the new flag.

**Evidence** (serial, rotated-loop iterations):

| case | development | merge |
|---|---|---|
| power law, cold | 8 | 8, identical hashes |
| power law, `picard=2` | 18 | 8, the same answer to 2e-13 |
| Drucker-Prager, cold | 5 | 5, \|u\| and \|p\| equal to 16 digits |
| Coulomb fault in a viscoplastic matrix, cold, tol 1e-10 | 13, **not converged** (line search stalled) | 13, converged |
| the same with `picard=2` | 29 | 13 |

The fault case is now a test that fails on development: `test_0846`, at np 1, 2 and 4. The counts are identical across process counts. No case in the set stalls on the merge.

## 3. The adjoint after a blended solve (part of 97837d49)

**What.**
- `_newton_alpha_for_adjoint` now puts the tangent at full Newton (alpha = 1) whenever the blend is compiled.
- Development did this only under `"continuation"`. Under `consistent_jacobian=True`, a Picard warm-up compiles the blend, and the rotated loop leaves alpha at 0, so the adjoint transposed the frozen tangent.

**Why.** On development, a rotated power-law solve with `picard=2` gave an adjoint of 0.12454 against a central difference of 0.19036, 53 % off. On the merge they agree within 2e-3: `test_0022`, failing on development. A multiplier-constraint adjoint agrees across the two routes to all 11 printed digits.

## Also in 97837d49, the same commit

The cold-start rule had reached the vector solvers' rotated path (group 2's exception), and `test_1159` now expects the Stokes cold step. Development's `test_0018`, `test_0022` and `test_1159` failed on the first merge commit and pass now.

## Reviews and parallel runs

- **Adversarial review of the merge** (97e81d55 to b7d1d73d): five Lows, no High or Medium. Lows 1, 2 and 5 are fixed in 29753c84.
- **Parallel review:**
  - branch Newton counts are equal to the pre-merge branch at np 2 and 4;
  - development paths are identical across process counts;
  - the moving level set is correct.
- **The one gap it found** (the coupled momentum flux in the tangent when `flux_jacobian` is set) now has a test. It passes on the merge at np 1 and 2 (11 iterations) and fails on two mutants (34 to 36 iterations, step-test stop).
- **Coarse-level scatter:** a probe where some ranks own no coupled-field dofs on a coarse level found no fault.
  - np 1 to 4 give identical results: 47 iterations, the same digits as the native solver;
  - ranks at np 3 and 4 owned no coarse coupled dofs, and nothing hung.
  - One robustness follow-up is recorded, not fixed here: an exception raised inside that scatter is not agreed across ranks.
