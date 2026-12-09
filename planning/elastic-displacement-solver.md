# Elastic displacement solver with viscosity and plasticity: kickoff brief

Louis, 2026-12-09, via the dev hub: build an elastic / displacement-formulation
solver with viscous and plastic behaviour, for earthquake rupture work. It should
be guided by what PyLith implements, designed in the Underworld way, and run by
its own session, not the hub.

## Goal

A displacement-based solid-mechanics solver in underworld3. It needs:
- quasi-static elasticity first;
- then Maxwell / power-law viscoelasticity and elastoplasticity, through
  internal state variables;
- then faults with prescribed slip and spontaneous slip under friction.

Both regimes are in scope (Louis, 2026-12-09):
- quasi-static first;
- then dynamic rupture. This is not a seismic forward-modelling code, but energy propagation by seismic waves has to be captured (dynamic triggering, stress transfer). Design the quasi-static stage so that adding inertia is an extension, not a rewrite:
  - displacement and velocity as fields from the start;
  - a mass operator, which can be lumped for explicit stepping;
  - a time integrator interface that can take a central-difference/Newmark step;
  - a CFL limit from the P-wave speed;
  - absorbing boundaries, so that radiated energy leaves the domain.
  The energy budget (radiated against dissipated on the fault) is a diagnostic to build in.

## What already exists and must be reused, not duplicated

- **Pointwise kernels.** PyLith 3+ and underworld3 both assemble through PETSc
  DS pointwise functions (f0/f1, g0-g3). Underworld generates those from sympy.
  The residuals and Jacobians come from the underworld route (a constitutive
  model expressed symbolically), not from PyLith's kernels.
- **SNES_Vector** (`cython/petsc_generic_snes_solvers.pyx`) is the base. Build
  the new solver as a new class in `systems/`, not as edits to the generic SNES
  classes. CLAUDE.md: solver stability is paramount, and nothing in
  `petsc_generic_snes_solvers` changes without extensive benchmarking.
- **Constitutive models** (`constitutive_models.py`): the VE/VEP models, stress
  history (`_StressHistoryMixin`), and the yield / plasticity machinery (see the
  `plasticity-solvers` and `nonlinear-solver` skills). Aim for one constitutive
  library that serves both the velocity (Stokes / VE_Stokes) and displacement
  formulations, not a parallel copy, provided that can be done elegantly
  without contorting the internals. If it can't, bring the trade-off to the hub
  before forking the models.
- **Faults.** These are split-node faults
  (`docs/developer/design/SPLIT_NODE_FAULT_METHOD_2026-08.md`,
  `FAULT_CONTACT_DEPLOYMENT_2026-08.md`, `utilities/fault_contact.py`): the mesh
  is duplicated across the fault, the pairs go to mean and jump in a rotated
  frame, there is no Lagrange multiplier, and rate-and-state with ageing
  already exists. In displacement form the jump is slip rather than slip rate.
  Use it. PyLith's cohesive-cell / Lagrange-multiplier implementation is not to
  be reproduced (Louis, 2026-12-09).
- **History at quadrature points.** The swarm proxy
  `proxy_location="integration_points"` path was fixed this week (#1363 /
  #1369). Prefer it to inventing new storage.
- Rotated free-slip, units and non-dimensionalisation, and adapt-on-top fault
  meshes are already in place.

## Decisions to make early, and write down

1. Settled: quasi-static first, then inertia for dynamic rupture with wave
   propagation. Still open: the time integrator and how the fault law changes
   between the two regimes.
2. Scaling: an elastic scale (shear modulus, a reference length) alongside the
   viscous one. How it fits the units system's reference quantities.
3. Small strain only, or with an incremental update for large deformation.
4. Whether VE_Stokes and the displacement solver share a stress-history
   implementation.

## Validation

PyLith's published benchmarks and analytic cases are the yardstick:
- a 2-D strike-slip dislocation (Savage-Prescott, infinite-fault viscoelastic);
- Okada-type static slip;
- the SCEC/USGS spontaneous-rupture code-verification problems (TPV series)
  for the dynamic stage. These are what the community will compare against.

Every stage ships its benchmark and tests, written first.

## Working rules

- Borrow NO code from PyLith (Louis, 2026-12-09). PyLith is a guide to what the
  community expects to see (capabilities, benchmarks, outputs), not a coding
  pattern. Both use DMPlex, and Knepley is a co-author of both; that is the
  overlap.
- Read `docs/developer/UW3_STYLE_CHARTER.md` and CLAUDE.md before writing code.
- Use a worktree on a feature branch. Design notes go in
  `docs/developer/design/`.
- Report to the dev hub through the usual relay; PRs follow the merge rules
  (green CI, reviews resolved, no internal labels in public text).
