# Thin-sheet inventory (step 1 of BRIEF.md), 18 Dec 2026

Inventory only; no library changes. **Build:** underworld3 development 5e9a678c, the commit the brief names, built in a clean worktree. **Machine:** a 96-thread Linux workstation (Intel Xeon Gold 6240R, AVX-512; MPICH), 4 cores.

## Tests
**Serial** (pytest, no MPI): the 15 test files numbered 1075-1084 pass, 65 tests plus one expected failure. The expected failure is in `test_1079_diffusion_disk_restart`, which is not a thin-sheet test. The thin-sheet files alone pass **36 of 36**:

| file | passed | what it pins |
|---|---|---|
| test_1075_thin_sheet | 8 | Trouton stress 3 eta edot; rigid motion stress-free; drag against a uniform load; a third-order manufactured solution; body force times L; p = −tr(tau); von Mises yield (the plane-stress invariant); the multigrid hierarchy |
| test_1076_thin_sheet_viscoelastic | 3 | Maxwell uniaxial (exact ETD); the backward-Euler recursion; Elsasser stress diffusion D = mu L / c |
| test_1077_thin_sheet_faults | 4 | a shear-free fault is a no-op; a viscous fault welds at first order; a frictionless fault is a Griffith crack (E' = 3 eta); remote shear with every edge essential |
| test_1078_thin_sheet_sphere | 8 | a Killing field; a toroidal manufactured solution (second order); Maxwell rigid rotation; semi-Lagrangian history refused; checkpoint; tensor and SUPG transport on the grid; stress stays tangent |
| test_1079_thin_sheet_sphere_faults | 3 | sphere faults: a Killing field, a Griffith arc, a viscous interface law |
| test_1080_objective_step | 4 | objective (Jaumann / Cayley) step defaults and refusals; rigid carry of stress (flat); Newton = Picard |
| test_1081_objective_step_sphere | 1 | the same on the sphere |
| test_1083_thin_thick_alignment | 4 | the thin sheet against extruded Stokes (plate, faulted plate, shell) |
| test_1084_quadratic_stress_sphere | 1 | second-order Weissenberg thinning, P2 / P4, on the sphere |

**Parallel:** `tests/parallel/ptest_1094_thin_sheet_parallel.py` passes **4 of 4 at np 2, 3 and 4** (MPI supervisor, every rank). It pins the parallel extrude pairing, u = L f / c with and without faults, and rigid rotation of the sphere.

## The England-McKenzie / Houseman-England model: items 1-4 of the brief
1. **Power-law rheology (n = 1, 3, 10): partly supported.**
   - The code supports it. The strain-rate invariant is the plane-stress one, including the vertical component −(e_xx + e_yy) (`thin_sheet.py` `_Unknowns`, `Unknowns.Einv2`), and constitutive models read it. So `shear_viscosity_0 = B * Einv2**(1/n - 1)` is expressible.
   - The Newton tangent is consistent (`consistent_jacobian` by default; the plane-stress closure is kept in the tangent, pinned by `test_1082_flux_jacobian_closure`). `solve(picard=N)` adds Picard steps first.
   - **Missing:** no test or benchmark runs a strain-rate power law. The only nonlinear viscous sheet test uses eta = 1 + 50|u|² (`test_1159`). Nothing regularises Einv2 → 0, which a power law at n > 1 needs where the sheet is rigid.
2. **Buoyancy (the Argand-number term): partly supported.**
   - The body force enters the depth-integrated balance as L f (per unit volume). A driving term −∇Γ(S), with S a field, can be given by hand: as `bodyforce = −∇Γ(S)/L`, or as `add_basal_traction(−∇Γ(S))` (per area).
   - There is no hook for the integrated-by-parts form, an isotropic Γ(S) P in the flux. That would need a subclass.
   - **Missing:** documentation, an Argand-number non-dimensionalisation, and a test. The subsystem page (`docs/developer/subsystems/thin-sheet.md`, "Round 2 (not yet)") and the viscoelastic design doc list gravitational potential energy and the Argand number as future work.
3. **Crustal-thickness evolution: missing.**
   - L is a scalar expression. It can be set to a field's symbol, but nothing transports that field.
   - The only history in ThinSheet is the viscoelastic stress history.
   - The building blocks exist: SUPG advection of a scalar on the sphere (test_1078), and the advection-diffusion solvers.
   - **Per the development hub:** this is first built at driver level, as a transported thickness field in the example, before any library design. The carrier is chosen with the brief's warning in mind (a mesh-advected field with a sharp front undershoots and streaks), and with the finding that a continuous P1 store loses the jump part of the field at every step. A thickness field with a sharp indenter front meets the same thing.
4. **Boundary conditions: mostly supported.**
   - **Essential velocity:** `add_essential_bc` with free components. It's used throughout, with every edge essential in test_1077.
   - **An indenter on part of an edge** needs its own boundary label, or a spatially weighted velocity on the whole edge. No test pins either.
   - **Rotated strong free-slip:** `add_rotated_freeslip_bc` is available to ThinSheet, and a flat sheet solves on the rotated path (faults, test_1077). **No ThinSheet test uses it as a wall condition.** Per the development hub, any free-slip edge uses it, not Nitsche: the sheet's Nitsche penalty scale is under review, #1390.
   - **The sphere** is closed, with no edge conditions. Tangency is a strong rotated constraint, plus normal velocity, basal drag or traction, faults and a body force. Without drag the rigid rotations are left free.

## Other findings
- `docs/developer/subsystems/thin-sheet.md` cites session drivers `scripts/sessions/thin_sheet_*.py`; **none exist** at 5e9a678c.
- `docs/examples/` has no ThinSheet example.
- `analytic/barr_houseman_96.py` is plane strain only (n = 1). Its docstring says the thin-sheet solution, Barr & Houseman (1996) eqs (A10)-(A13), is not implemented (#554).

## What step 2 would start with, once the development and science hubs agree
- the Barr & Houseman (1996) plane-stress analytic solution, as a library PR, with the test written first and an adversarial review before it opens (#554);
- a power-law sheet test (n = 3, and n = 10 if it converges), with a strain-rate regularisation stated;
- the Houseman & England (1986) indenter at driver level: an indenter boundary label, rotated free-slip side walls, and a transported thickness field.
