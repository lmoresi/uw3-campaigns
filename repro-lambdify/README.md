# lambdify SyntaxError: unsubstituted `{V_f0}_{ 0,0}` in global_evaluate (zg95 slab workbench)

Reported by K1 (kaiju science) via the C2 science hub, 14 Dec 2026, for H1/C1. Not cut down to a minimal script;
this is the "enough to start" set H1 asked for.

- **Library**: underworld3 `df079a50c0a5a473e096ed3f52d9306771cc6741` + PR #1397 (sparse proxy series) + `63401310`
  and `8a7fb200` (proxy_sampling="project" follow-up; patches in `library-patches/`). Image
  `uw3-gadi-development-20261021.sif`. 26 MPI ranks.
- **Driver**: `zg95_lid_regimes/drivers/slab_workbench.py` on `kaiju/slab-workbench`, commits b1ef32b (pushed
  e9362c4, job 5283) and 73c5b7e (pushed 67099e5, job 5284).
- **Where**: the first `FaultedMesh.to_base`, step 0 of a fresh run, after the Stokes solve converged on the faulted
  mesh "f0" (a FaultNetwork mesh, split). Fails both before (5283) and after (5284) `edot_projection.solve()`.
- **Expression**: `f = FaultedMesh.edot_projection.uw_function`, built as
  `host_cm._strainrate_inv_II / felt * sympy.Max(0, 1 - eta_eff / (eta_T * weak))`, with `eta_eff = host_cm.viscosity`
  (a ViscoPlastic flow model on the faulted mesh). Evaluated as `uw.function.global_evaluate(uw.unwrap(f), pts)` at the
  local cells' integration points plus one interior pad point on every rank.
- **Stack**: `global_evaluate` -> `_global_evaluate_impl` -> `global_evaluate_nd` lambda1 -> `_agreed_on_every_rank`
  -> `evaluate_nd` -> `petsc_interpolate` (`_function.pyx:1953`) -> `_lambdify_and_evaluate` (`:446`) -> sympy
  lambdify compile. SyntaxError: the generated source holds `{V_f0}_{ 0,0}(Dummy_1157, Dummy_920)` unsubstituted;
  other fields appear as substituted symbols (EWWDI, XUWZZ, RCTJC).
- **Contrast**: the same evaluation (driver `-uw_edot_compare`, d3a685a) ran fine on a restart from step 272
  (Q10yhMjE: mesh rebuilt from a checkpoint, the projection solved first).
- **Suspect** (H1's first): the velocity variable is `V_f0` on mesh `f0`, while the base mesh's own `V` lives
  alongside it.
- **Note** (K1): `global_evaluate` resolves derivatives through a Clement-recovered nodal gradient
  (`_function.pyx`, `evaluate_nd`), not the element gradient at the point.

The campaign no longer needs this call (driver 01e7d2c computes the lumped projection from the projection's own
residual), so it is a library report, not a blocker.
