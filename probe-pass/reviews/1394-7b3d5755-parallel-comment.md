**Parallel review (np 2/3/4) of 7b3d5755 — ready to merge on green from this review.**

Fresh builds of the head and of development 4c0ca634, the merged-in base; the head changes a .pyx file. Run on a 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- **Closed-form elasticity tests** (under mpirun):
  - `test_1400_solid_laws`: 11/11 at np 2, 3 and 4.
  - `test_1401_elasticity_static`: 23/23 at np 2, 3 and 4. This includes the lithostatic prestress on rotated free slip, which uses the new round-off floor in `rotated_bc`.
  - `test_1402_elasticity_units`: 15/15 at np 2, 3 and 4.
- **Units**, with and without reference quantities, at np 2 and 3 (reference quantities also at np 4). Every result is the same on every rank:
  - Mixed units of the right dimension: mu 30 GPa, K 500 kbar, initial stress diag(300 bar, -50 MPa) on rollers. This gives the closed-form strain to 5e-13 relative.
  - A body force of 0.03 MPa/m and one of 3e4 Pa/m give the same max |u| (0.7441 m) to 3e-16.
  - Wrong dimension in a later entry is refused, with the same message on every rank: a modulus in m/s; an initial stress diag(30 MPa, 1 Pa s); a body force (0 Pa/m, 1 m/s^2).
- **A solid law on a flow solver**, at np 2, 3 and 4, refused with the same TypeError on every rank:
  - `LinearElastic` on Stokes (as a class and as an instance), on Poisson and on Vector_Projection.
  - After each refusal the solver still holds its previous model.
  - A Stokes solve after two refusals is bit-identical on every rank to one with no refused attempt.
  - Elasticity refuses `ViscousFlowModel` and then takes `LinearElastic`.
- **The setter reorder** (Unknowns bound before the model is stored) changes nothing for existing models at np 2. Head and development give the same iteration counts and bit-identical fields on every rank for:
  - Stokes: viscous (class and instance), viscoplastic, transverse-isotropic;
  - Poisson (diffusion), Darcy, and one step of AdvDiffusion.
  
  At np 3, development's own Stokes and Poisson fields vary in the last bits from run to run. Head's fields fall inside that spread, with the same iteration counts and norms to 15 digits. Darcy and AdvDiffusion are bit-identical.
- **92 parallel files touching Stokes, Poisson, vector solvers, projections, body forces, rotated free slip or constitutive models**, at np 2: 403 passed and 18 skipped, on the head and on development, file for file.
