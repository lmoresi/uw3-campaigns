"""H1 (H6's Low 4): custom FMG on a split holding a coupled field, with a coarse level on
which some rank holds no coupled-field dofs. custom_mg._build_multifield's scatter runs
outside agreed_build; on ordinary input it must neither hang nor change the answer.

Fine: UnstructuredSimplexBox cellSize 1/8, refinement 1, P2/P1 + a P1 coupled chi
(chi - l^2 lap chi = edot_II, two-way: eta = 1 + 5 chi^2). Independent coarse level: a
two-cell box (cellSize 1.5), so at np >= 3 at least one rank owns no coarse cell (no chi
dofs there). consistent_jacobian, tolerance 1e-8. Prints, per np: which ranks own no
coarse cell, iterations, reason, |u| and |chi| (L2 over the domain)."""
import numpy as np
import sympy
import underworld3 as uw

SMOOTHING = 0.01
fine = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=1.0 / 8,
                                         refinement=1, qdegree=3)
coarse = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=1.5, qdegree=3)
cells = coarse.dm.getHeightStratum(0)
none_here = int(cells[1] - cells[0] == 0)
owners_none = uw.mpi.comm.allgather(none_here)

stokes = uw.systems.Stokes(fine)
stokes.constitutive_model = uw.constitutive_models.ViscousFlowModel
chi = uw.discretisation.MeshVariable("chi", fine, 1, degree=1)
stokes.constitutive_model.Parameters.shear_viscosity_0 = 1 + 5.0 * chi.sym[0] ** 2
stokes.add_coupled_field(chi, F0=chi.sym[0] - stokes.Unknowns.Einv2,
                         F1=SMOOTHING * chi.sym.jacobian(fine.CoordinateSystem.N))
stokes.add_dirichlet_bc((1.0, 0.0), "Top")
stokes.add_dirichlet_bc((0.0, 0.0), "Bottom")
stokes.add_dirichlet_bc((0.0, 0.0), "Left")
stokes.set_custom_fmg([coarse] + fine._coarse_level_meshes()[:-1], field_id=0)
stokes.consistent_jacobian = True
stokes.tolerance = 1.0e-8
stokes.solve()
un = float(np.sqrt(uw.maths.Integral(fine, stokes.Unknowns.u.sym.dot(stokes.Unknowns.u.sym)).evaluate()))
cn = float(np.sqrt(uw.maths.Integral(fine, chi.sym[0] ** 2).evaluate()))
its, reason = int(stokes.snes.getIterationNumber()), int(stokes.snes.getConvergedReason())
fields = getattr(stokes, "_custom_mg", None)
if uw.mpi.rank == 0:
    print(f"MGMF np={uw.mpi.size} ranks owning no coarse cell {[i for i, v in enumerate(owners_none) if v]} "
          f"tolerance 1e-8: its {its} reason {reason} |u| {un:.12e} |chi| {cn:.12e}")
