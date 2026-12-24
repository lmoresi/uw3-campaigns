"""The repeat-past-the-apex gap at efc4b6cb, per rank: displacement form, cell 0.25, DP phi 0.4, H 0, all walls imposed;
strain A, then B, then B again."""
import sys, os, warnings, numpy as np, sympy
import underworld3 as uw
from mpi4py import MPI
comm = MPI.COMM_WORLD
warnings.simplefilter("ignore")
mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=0.25)
s = uw.systems.Elasticity(mesh)
s.constitutive_model = uw.constitutive_models.solid.ElastoPlastic
P = s.constitutive_model.Parameters
P.shear_modulus, P.bulk_modulus, P.cohesion, P.friction_angle, P.hardening_modulus = 1.0, 5.0 / 3.0, 0.01, 0.4, 0.0
a, b, c = (uw.function.expression(rf"e_{{{n}}}", 0.0, n) for n in ("gxx", "gxy", "gyy"))
E = sympy.Matrix([[a, b], [b, c]])
for wall in ("Left", "Right", "Bottom", "Top"):
    s.add_essential_bc((E * sympy.Matrix(mesh.X).reshape(2, 1)).T, wall)
for k, (xx, xy, yy) in enumerate([(0.004, 0.012, -0.010), (0.020, 0.012, 0.008), (0.020, 0.012, 0.008)]):
    a.sym, b.sym, c.sym = xx, xy, yy
    try:
        s.solve(timestep=1.0); out = f"stepped reason {int(s.snes.getConvergedReason())}"
    except Exception as e:
        out = f"raised {type(e).__name__}"
    st = np.asarray(s.law_state["plastic_strain"].data)
    mx = comm.allreduce(float(np.abs(st).max(initial=0.0)), op=MPI.MAX)
    r = comm.allgather(out)
    if comm.rank == 0:
        print(f"GAP np={comm.size} step {k}: {r} max |plastic strain| {mx:.3g}", flush=True)
