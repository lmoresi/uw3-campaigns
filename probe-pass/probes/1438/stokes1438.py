"""H1 for Louis (#1438): FMG on a SphericalShell whose finest level is smoothed.
argv: variant (plain|smooth|graded) bc (noslip|freeslip) pc (fmg|gamg) eta (const|contrast) [cell=4]
SphericalShell(0.5, 1.0, cellSize 1/cell, refinement 2, default file transfer). P2-P1 Stokes,
body force rho' r_hat with rho' = cos(3 theta)-like (z * x), viscosity 1 or 1e4 contrast
(1 + 9999 * step(r > 0.75)). Default tolerance solve, then a tight solve (1e-10) from it.
Reports: SNES its, outer KSP its, velocity sub-KSP its of the last solve, converged reason,
pc_fallbacks, rotated-loop counts, rel L2 velocity difference default vs tight, wall time."""
import sys
import time
import numpy as np
import sympy
import underworld3 as uw

variant, bc, pc, eta = sys.argv[1:5]
cell = float(sys.argv[5]) if len(sys.argv) > 5 else 4.0
kw = dict(smooth_refinement=(variant != "plain"), radial_grading=(variant == "graded"))
t0 = time.time()
mesh = uw.meshing.SphericalShell(radiusInner=0.5, radiusOuter=1.0, cellSize=1.0 / cell, refinement=2, **kw)
tmesh = time.time() - t0
x, y, z = mesh.X
r = sympy.sqrt(x ** 2 + y ** 2 + z ** 2)
rhat = sympy.Matrix([[x / r, y / r, z / r]])
v = uw.discretisation.MeshVariable("V", mesh, 3, degree=2)
p = uw.discretisation.MeshVariable("P", mesh, 1, degree=1)
st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
st.constitutive_model = uw.constitutive_models.ViscousFlowModel
st.constitutive_model.Parameters.shear_viscosity_0 = 1.0 if eta == "const" else 1.0 + 9999.0 * sympy.Piecewise((1, r > 0.75), (0, True))
st.bodyforce = 10.0 * (z * x / r ** 2) * rhat
if bc == "noslip":
    st.add_dirichlet_bc((0.0, 0.0, 0.0), "Lower")
    st.add_dirichlet_bc((0.0, 0.0, 0.0), "Upper")
else:
    st.add_rotated_freeslip_bc(0, "Lower")
    st.add_rotated_freeslip_bc(0, "Upper")
st.petsc_use_pressure_nullspace = True
if pc == "gamg":
    st.preconditioner = "gamg"
if eta == "contrast":
    st.petsc_options["ksp_monitor"] = None          # outer iterations, and output for the supervisor
    st.petsc_options["fieldsplit_velocity_ksp_converged_reason"] = None
t1 = time.time()
st.solve()
ts = time.time() - t1
snes = st.snes
info = getattr(st, "_rotated_freeslip_info", None) or {}
try:
    sub = snes.getKSP().getPC().getFieldSplitSubKSP()[0]
    vel_last = sub.getIterationNumber(); vel_pc = sub.getPC().getType()
except Exception as e:  # noqa
    vel_last, vel_pc = None, f"? {type(e).__name__}"
rec = dict(snes=snes.getIterationNumber(), ksp=snes.getLinearSolveIterations(), reason=snes.getConvergedReason(),
           vel_last=vel_last, vel_pc=vel_pc, fallbacks=str(getattr(st, "pc_fallbacks", None))[:120],
           rot={k: info.get(k) for k in ("nonlinear_iterations", "vel_its_last", "ksp_reason", "converged")} if info else None)
V0 = np.array(v.data, copy=True)
st.tolerance = 1.0e-10
st.solve(zero_init_guess=False)
dv = v.sym - sympy.Matrix(1, 3, list(v.sym))  # placeholder, replaced below
vt = np.array(v.data, copy=True)
num = uw.mpi.comm.allreduce(float(((V0 - vt) ** 2).sum()))
den = uw.mpi.comm.allreduce(float((vt ** 2).sum()))
cells = mesh.dm.getHeightStratum(0); ncell = uw.mpi.comm.allreduce(int(cells[1] - cells[0]))
if uw.mpi.rank == 0:
    print(f"ST1438 np={uw.mpi.size} {variant} {bc} {pc} {eta} cell=1/{cell:g} cells={ncell}: {rec}; "
          f"rel dofs diff default vs tight {np.sqrt(num / den):.2e}; mesh {tmesh:.0f}s solve {ts:.0f}s", flush=True)
