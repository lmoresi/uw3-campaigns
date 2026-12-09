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

Inertia (dynamic rupture) is a later, explicit decision, not assumed.

## What already exists and must be reused, not duplicated

- **Pointwise kernels.** PyLith 3+ and underworld3 both assemble through PETSc
  DS pointwise functions (f0/f1, g0-g3). Underworld generates those from sympy.
  PyLith's kernels are the reference for the residuals and Jacobians; the
  underworld route is a constitutive model expressed symbolically.
- **SNES_Vector** (`cython/petsc_generic_snes_solvers.pyx`) is the base. Build
  the new solver as a new class in `systems/`, not as edits to the generic SNES
  classes. CLAUDE.md: solver stability is paramount, and nothing in
  `petsc_generic_snes_solvers` changes without extensive benchmarking.
- **Constitutive models** (`constitutive_models.py`): the VE/VEP models, stress
  history (`_StressHistoryMixin`), and the yield / plasticity machinery (see the
  `plasticity-solvers` and `nonlinear-solver` skills). Aim for one constitutive
  library that serves both the velocity (Stokes / VE_Stokes) and displacement
  formulations, not a parallel copy.
- **Faults.** These are split-node faults
  (`docs/developer/design/SPLIT_NODE_FAULT_METHOD_2026-08.md`,
  `FAULT_CONTACT_DEPLOYMENT_2026-08.md`, `utilities/fault_contact.py`): the mesh
  is duplicated across the fault, the pairs go to mean and jump in a rotated
  frame, there is no Lagrange multiplier, and rate-and-state with ageing
  already exists. In displacement form the jump is slip rather than slip rate.
  This is the underworld alternative to PyLith's cohesive cells with Lagrange
  multipliers, and it should be the starting point. Departing from it needs a
  written reason.
- **History at quadrature points.** The swarm proxy
  `proxy_location="integration_points"` path was fixed this week (#1363 /
  #1369). Prefer it to inventing new storage.
- Rotated free-slip, units and non-dimensionalisation, and adapt-on-top fault
  meshes are already in place.

## Decisions to make early, and write down

1. Quasi-static only, or a path to inertia (rupture dynamics versus the
   earthquake cycle)? This drives the time integrator and the fault law.
2. Scaling: an elastic scale (shear modulus, a reference length) alongside the
   viscous one. How it fits the units system's reference quantities.
3. Small strain only, or with an incremental update for large deformation.
4. Whether VE_Stokes and the displacement solver share a stress-history
   implementation.

## Validation

PyLith's published benchmarks and analytic cases are the yardstick:
- a 2-D strike-slip dislocation (Savage-Prescott, infinite-fault viscoelastic);
- Okada-type static slip;
- the SCEC/USGS spontaneous-rupture code-verification problems (TPV series), if
  and when dynamics is in scope.

Every stage ships its benchmark and tests, written first.

## Working rules

- PyLith is MIT-licensed. Follow its design and formulations freely, but don't
  copy code without attribution.
- Read `docs/developer/UW3_STYLE_CHARTER.md` and CLAUDE.md before writing code.
- Use a worktree on a feature branch. Design notes go in
  `docs/developer/design/`.
- Report to the dev hub through the usual relay; PRs follow the merge rules
  (green CI, reviews resolved, no internal labels in public text).
