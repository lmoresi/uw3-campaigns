"""#1439 dcdb63b6: past the apex with no hardening, a second step at the same strain (H6's M-B), per rank."""
import sys, os, warnings, sympy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "treeh", "tests"))
import underworld3 as uw
import test_1410_elastoplastic as T
from mpi4py import MPI
comm = MPI.COMM_WORLD
warnings.simplefilter("ignore")
mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=0.25)
s = uw.systems.Elasticity(mesh)
s.constitutive_model = uw.constitutive_models.solid.ElastoPlastic
P = s.constitutive_model.Parameters
P.shear_modulus, P.bulk_modulus, P.cohesion, P.friction_angle = 1.0, 5.0 / 3.0, T.COHESION, 0.4
ex = sympy.Matrix(T.APEX) * sympy.Matrix(mesh.X).reshape(2, 1)
for wall in ("Left", "Right", "Bottom", "Top"):
    s.add_essential_bc(ex.T, wall)
for k in range(2):
    try:
        s.solve(timestep=1.0); out = f"stepped reason {int(s.snes.getConvergedReason())}"
    except Exception as e:
        out = f"raised {type(e).__name__}: {str(e)[:70]}"
    r = comm.allgather(out)
    if comm.rank == 0:
        print(f"APEXREP np={comm.size} step {k}: {r}", flush=True)
