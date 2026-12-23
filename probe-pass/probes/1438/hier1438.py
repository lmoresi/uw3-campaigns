"""H1 for Louis (#1438): the coarse hierarchy after the finest level of a SphericalShell is
smoothed. argv: variant (plain|smooth|graded) [cell=4].
After a scalar Poisson solve with preconditioner="fmg" (which takes the coordinate-built
transfers and moves the coarse levels: _move_coarse_levels_with_the_finest), for EVERY level:
min signed scaled Jacobian (over owned cells, global), number of inverted cells, max |r - wall|
over vertices that lay on a wall (within 1e-6 of r = 0.5 or 1 in the as-built coarse level), and
max distance from each coarse vertex to its finest vertex (via the refinement's inherited map).
Also the Poisson iteration count and the fallbacks."""
import sys
import numpy as np
import sympy
import underworld3 as uw
from mpi4py import MPI
from underworld3.meshing._spherical_quality import _signed_quality, _owned_cells

variant = sys.argv[1]
cell = float(sys.argv[2]) if len(sys.argv) > 2 else 4.0
kw = dict(smooth_refinement=(variant != "plain"), radial_grading=(variant == "graded"))
mesh = uw.meshing.SphericalShell(radiusInner=0.5, radiusOuter=1.0, cellSize=1.0 / cell, refinement=2, **kw)
comm = uw.mpi.comm
# the as-built coarse coordinates (before any move), for the wall test
built = [np.array(dm.getCoordinatesLocal().array, copy=True).reshape(-1, 3) for dm in mesh.dm_hierarchy[:-1]]
T = uw.discretisation.MeshVariable("T", mesh, 1, degree=1)
po = uw.systems.Poisson(mesh, u_Field=T)
po.constitutive_model = uw.constitutive_models.DiffusionModel
po.constitutive_model.Parameters.diffusivity = 1.0
x, y, z = mesh.X
po.f = sympy.sin(3 * x) * sympy.cos(2 * y) * z
po.add_dirichlet_bc(0.0, "Lower"); po.add_dirichlet_bc(1.0, "Upper")
po.preconditioner = "fmg"
po.solve()
its = po.snes.getLinearSolveIterations(); reason = po.snes.getConvergedReason()
pctype = po.snes.getKSP().getPC().getType()
mesh._move_coarse_levels_with_the_finest()
out = [f"Poisson fmg: ksp its {its} reason {reason} pc {pctype} fallbacks {getattr(po, 'pc_fallbacks', None)}"]
nlev = len(mesh.dm_hierarchy)
fine_xyz = np.array(mesh.dm.getCoordinatesLocal().array, copy=True).reshape(-1, 3)
for k, dm in enumerate(mesh.dm_hierarchy):
    xyz = np.array(dm.getCoordinatesLocal().array, copy=True).reshape(-1, 3)
    cells = _owned_cells(dm)
    q = _signed_quality(xyz[cells]) if len(cells) else np.zeros(0)
    qmin = comm.allreduce(float(q.min(initial=np.inf)), op=MPI.MIN)
    inv = comm.allreduce(int(np.count_nonzero(q <= 0)))
    line = f"level {k}/{nlev - 1}: cells {comm.allreduce(len(cells))} min scaled Jacobian {qmin:.4f} inverted {inv}"
    if k < nlev - 1:
        rb = np.linalg.norm(built[k], axis=1)
        on = (np.abs(rb - 0.5) < 1e-6) | (np.abs(rb - 1.0) < 1e-6)
        rn = np.linalg.norm(xyz, axis=1)
        wall = np.where(np.abs(rb - 0.5) < 1e-6, 0.5, 1.0)
        werr = comm.allreduce(float(np.abs(rn[on] - wall[on]).max(initial=0)), op=MPI.MAX)
        # coarse vertex vs its finest vertex: the refinement keeps coarse vertices first in each finer level's
        # vertex numbering only within a rank's local plex; match by nearest finest vertex instead
        from scipy.spatial import cKDTree
        d, _ = cKDTree(fine_xyz).query(xyz) if len(xyz) and len(fine_xyz) else (np.zeros(0), None)
        cmatch = comm.allreduce(float(np.max(d, initial=0)), op=MPI.MAX)
        line += f"; wall vertices off their sphere max {werr:.2e}; coarse vertex to nearest finest vertex max {cmatch:.2e}"
    out.append(line)
if uw.mpi.rank == 0:
    for l in out:
        print(f"HIER np={uw.mpi.size} {variant} cell=1/{cell:g}: {l}", flush=True)
