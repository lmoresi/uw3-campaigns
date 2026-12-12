"""H1 count check for the coupled momentum flux in the Newton tangent (mutant A), v2.

A coupled field that carries a momentum flux: test_1070's Cosserat micro-rotation omega,
with momentum_flux = 2 eta_c (spin - omega) R. The velocity's viscosity is a power law
(so Newton has work to do), consistent_jacobian True, snes_rtol 1e-10, and
flux_jacobian = cm.flux so the u-u tangent is built through _flux_closure. With the
coupled flux in the closure the tangent is the residual's derivative; leaving it out
(mutant A) drops d(momentum_flux)/d(grad u) from the u-u block.
Reports Newton iterations, reason and |u|, |omega| at probe points."""
import numpy as np
import sympy
import underworld3 as uw

ETA_C, B_COUPLE = 0.5, 0.01
P = np.array([[a, b] for a in np.linspace(0.05, 0.95, 7) for b in np.linspace(0.05, 0.95, 7)])


def run(surrogate):
    uw.reset_default_model()
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=1.0 / 12, qdegree=4)
    stokes = uw.systems.Stokes(mesh)
    stokes.constitutive_model = uw.constitutive_models.ViscousFlowModel
    cm = stokes.constitutive_model
    E = stokes.Unknowns.Einv2
    cm.Parameters.shear_viscosity_0 = (E ** 2 + 1.0e-4) ** ((1.0 / 3.0 - 1.0) / 2.0)     # power law, n = 3
    omega = uw.discretisation.MeshVariable("omega", mesh, 1, degree=2)
    spin = stokes.Unknowns.W[1, 0]
    rotation = sympy.Matrix([[0, -1], [1, 0]])
    stokes.add_coupled_field(omega, F0=4 * ETA_C * (omega.sym[0] - spin),
                             F1=B_COUPLE * omega.sym.jacobian(mesh.CoordinateSystem.N),
                             momentum_flux=2 * ETA_C * (spin - omega.sym[0]) * rotation)
    x, y = mesh.X
    stokes.bodyforce = sympy.Matrix([[sympy.sin(sympy.pi * y), sympy.cos(sympy.pi * x)]])
    stokes.add_dirichlet_bc((1.0, 0.0), "Top")
    stokes.add_dirichlet_bc((0.0, 0.0), "Bottom")
    stokes.add_coupled_dirichlet_bc(0.0, "Top", omega)
    stokes.add_coupled_dirichlet_bc(0.0, "Bottom", omega)
    if surrogate:
        cm.flux_jacobian = cm.flux
    stokes.consistent_jacobian = True
    stokes.petsc_options["snes_rtol"] = 1.0e-10
    stokes.petsc_options["snes_max_it"] = 60
    stokes.solve()
    u = np.asarray(uw.function.global_evaluate(stokes.Unknowns.u.sym, P))
    w = np.asarray(uw.function.global_evaluate(omega.sym[0], P))
    return int(stokes.snes.getIterationNumber()), int(stokes.snes.getConvergedReason()), float(np.linalg.norm(u)), float(np.linalg.norm(w))


a = run(False)
b = run(True)
if uw.mpi.rank == 0:
    print(f"np={uw.mpi.size} snes_rtol 1e-10, consistent_jacobian True, power law n=3, Cosserat coupled field")
    print(f"TANGENT2 (a) no flux_jacobian:     its {a[0]} reason {a[1]} |u| {a[2]:.12e} |omega| {a[3]:.12e}")
    print(f"TANGENT2 (b) flux_jacobian = flux: its {b[0]} reason {b[1]} |u| {b[2]:.12e} |omega| {b[3]:.12e}")
