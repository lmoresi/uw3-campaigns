"""H1 for Louis (#1438): does the hierarchy of a smoothed SphericalShell survive a checkpoint?
argv: variant (plain|smooth|graded) mode (write|read) DIR [cell=4].
write: build (refinement 2), solve P2-P1 no-slip Stokes with FMG, report the velocity-block
iterations and per-level min scaled Jacobian, then mesh.write_checkpoint.
read (fresh process): uw.discretisation.Mesh(<file>), report len(dm_hierarchy), any "without its
multigrid hierarchy" warning, the per-level min scaled Jacobian after a solve, and the same
solve's velocity-block iterations and PC type."""
import sys
import warnings
from pathlib import Path
import numpy as np
import sympy
import underworld3 as uw
from mpi4py import MPI
from underworld3.meshing._spherical_quality import _signed_quality, _owned_cells

variant, mode, D = sys.argv[1], sys.argv[2], Path(sys.argv[3])
cell = float(sys.argv[4]) if len(sys.argv) > 4 else 4.0
comm = uw.mpi.comm
warned = False
if mode == "write":
    kw = dict(smooth_refinement=(variant != "plain"), radial_grading=(variant == "graded"))
    mesh = uw.meshing.SphericalShell(radiusInner=0.5, radiusOuter=1.0, cellSize=1.0 / cell, refinement=2, **kw)
else:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        mesh = uw.discretisation.Mesh(str(D / f"shell_{variant}.mesh.00000.h5"))
    warned = comm.allreduce(any("without its multigrid hierarchy" in str(w.message) for w in caught), op=MPI.LOR)


def solve(mesh):
    x, y, z = mesh.X
    r = sympy.sqrt(x ** 2 + y ** 2 + z ** 2)
    v = uw.discretisation.MeshVariable("V", mesh, 3, degree=2)
    p = uw.discretisation.MeshVariable("P", mesh, 1, degree=1)
    st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = 1.0
    st.bodyforce = 10.0 * (z * x / r ** 2) * sympy.Matrix([[x / r, y / r, z / r]])
    st.add_dirichlet_bc((0.0, 0.0, 0.0), "Lower"); st.add_dirichlet_bc((0.0, 0.0, 0.0), "Upper")
    st.petsc_use_pressure_nullspace = True
    st.solve()
    sub = st.snes.getKSP().getPC().getFieldSplitSubKSP()[0]
    return v, sub.getIterationNumber(), sub.getPC().getType(), st.snes.getConvergedReason()


v, its, pctype, reason = solve(mesh)
mesh._move_coarse_levels_with_the_finest()
q = []
for dm in mesh.dm_hierarchy:
    xyz = np.array(dm.getCoordinatesLocal().array, copy=True).reshape(-1, 3)
    cells = _owned_cells(dm)
    qq = _signed_quality(xyz[cells]) if len(cells) else np.zeros(0)
    q.append(round(comm.allreduce(float(qq.min(initial=np.inf)), op=MPI.MIN), 4))
if mode == "write":
    mesh.write_checkpoint(f"shell_{variant}", outputPath=str(D), meshVars=[v])
if uw.mpi.rank == 0:
    print(f"CK1438 np={uw.mpi.size} {variant} {mode}: levels {len(mesh.dm_hierarchy)} dropped-hierarchy warning {warned}; "
          f"velocity its {its} pc {pctype} reason {reason}; per-level min scaled Jacobian {q}", flush=True)
