**Parallel review (np 2/3/4) of 06e4a431 — ready to merge on green from this review.**

A fresh build of the head; development acfea3ae (the merge base) for comparison, on a build with the same compiled sources. Run on a 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- **Tests under mpirun**, at np 2, 3 and 4:
  - `test_1403_elasticity_mixed`: 19/19. On development all 19 fail: there is no `Elasticity_Mixed`.
  - `test_1400_solid_laws`: 12/12.
  - `test_1401_elasticity_static`: 23/23.
  - `test_1402_elasticity_units`: 15/15.
- **The setter outside the `_refuse_unknowns` hook is unchanged.** Ten existing models give bit-identical fields on every rank, with the same iteration counts, on the head and on development at np 2, run twice on each:
  - Stokes: viscous (class and instance), viscoplastic, transverse-isotropic;
  - Poisson, Darcy, and one AdvDiffusion step;
  - displacement-form Elasticity: a gravity block, a prestress on rollers, and a lithostatic prestress on rotated free slip, which balances at rest.
- **The hook**, at np 2, 3 and 4, gives the same outcome on every rank:
  - `LinearElastic` on Stokes (class and instance), Poisson and Vector_Projection is refused, and the solver keeps its model.
  - An Elasticity's own `LinearElastic` instance assigned to Stokes is refused before anything is set on it: its `Unknowns`, `order` and `Parameters._solver` are unchanged.
  - Elasticity and Elasticity_Mixed refuse `ViscousFlowModel` and take `LinearElastic`.
  - A flow law with an order (`ViscoElasticPlasticFlowModel`) is taken by Stokes: the base hook is a no-op.
  - A Stokes solve after the refusals equals a clean solve bit for bit at np 2 and 4. At np 3 two clean solves differ from each other in the last bits too, so that comparison carries no information there.
- **Units for `Elasticity_Mixed`**, with and without reference quantities, at np 2 and 3 (reference quantities also at np 4). Every result is the same on every rank:
  - Mixed units of the right dimension (GPa, kbar, bar, MPa) give the closed-form strain to 2e-15 (SI) and 3e-12 (reference quantities).
  - A body force of 0.03 MPa/m and one of 3e4 Pa/m give the same displacement.
  - A wrong dimension in a later entry is refused: a modulus in m/s; an initial stress with a Pa s entry; a body force with an m/s^2 entry.
- **92 parallel files touching Stokes, Poisson, vector solvers, projections, body forces, rotated free slip or constitutive models**, at np 2: 403 passed and 18 skipped on the head and on development, file for file.
