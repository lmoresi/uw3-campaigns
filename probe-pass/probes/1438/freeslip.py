"""H1: rotated free-slip Stokes on a SphericalShell, development only. argv: refinement (0|1) pc
(fmg|gamg) [cell=4]. P2-P1, constant viscosity, body force (xz/r^2) r_hat, rotated free slip on
Lower and Upper, pressure null space. solve(verbose=True) so the rotated loop prints each outer
iteration. Reports the rotated loop's own record, the setup and solve times (timed around the
first call of the residual assembly, i.e. setup = time to the first outer iteration line), and
the velocity sub-KSP iterations."""
import sys
import time
import numpy as np
import sympy
import underworld3 as uw

ref = int(sys.argv[1]); pc = sys.argv[2]; cell = float(sys.argv[3]) if len(sys.argv) > 3 else 4.0
variant = sys.argv[4] if len(sys.argv) > 4 else "plain"
t0 = time.time()
_kw = {} if variant == "dev" else dict(smooth_refinement=(variant != "plain"), radial_grading=(variant == "graded"))
mesh = uw.meshing.SphericalShell(radiusInner=0.5, radiusOuter=1.0, cellSize=1.0 / cell, refinement=(ref or None), **_kw)
tm = time.time() - t0
x, y, z = mesh.X
r = sympy.sqrt(x ** 2 + y ** 2 + z ** 2)
rhat = sympy.Matrix([[x / r, y / r, z / r]])
v = uw.discretisation.MeshVariable("V", mesh, 3, degree=2)
p = uw.discretisation.MeshVariable("P", mesh, 1, degree=1)
st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
st.constitutive_model = uw.constitutive_models.ViscousFlowModel
st.constitutive_model.Parameters.shear_viscosity_0 = 1.0
st.bodyforce = 10.0 * (z * x / r ** 2) * rhat
st.add_rotated_freeslip_bc(0, "Lower")
st.add_rotated_freeslip_bc(0, "Upper")
st.petsc_use_pressure_nullspace = True
if pc == "gamg":
    st.petsc_options["fieldsplit_velocity_pc_type"] = "gamg"
if pc == "custom":
    from underworld3.utilities import custom_mg
    custom_mg.set_custom_fmg(st, mesh.multigrid_levels[:-1], field_id=0)
cells = mesh.dm.getHeightStratum(0); ncell = uw.mpi.comm.allreduce(int(cells[1] - cells[0]))
if uw.mpi.rank == 0:
    print(f"FS start: ref {ref} pc {pc} cells {ncell} mesh {tm:.0f}s", flush=True)
t1 = time.time()
st.solve(verbose=True)
ts = time.time() - t1
info = dict(getattr(st, "_rotated_freeslip_info", {}) or {})
keep = {k: (v if isinstance(v, (int, float, str, bool, type(None))) else str(v)[:80]) for k, v in info.items()}
if uw.mpi.rank == 0:
    print(f"FS done np={uw.mpi.size} {variant} ref {ref} pc {pc} cells {ncell}: solve {ts:.0f}s; info {keep}; fallbacks {getattr(st, 'pc_fallbacks', None)}", flush=True)
