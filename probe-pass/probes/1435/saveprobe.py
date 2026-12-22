"""H1: does model.save_state() refuse a model with an add_fault mesh? Two ways of building it
(argv: dropped | kept): the base mesh dropped (as test_1107's faulted_box(): base built inside a
function and only base.add_fault(...) returned), or kept alive by a reference. No mesh is named
by hand; nothing is deleted explicitly. Prints the live mesh names before the save and the result."""
import gc
import sys
from pathlib import Path
import numpy as np
import underworld3 as uw
sys.path.insert(0, "tests")
from test_1107_stress_history_fault_guard import faulted_box, ve_stokes, TIP_A, TIP_B  # noqa: E402

how, D = sys.argv[1], Path(sys.argv[2])
uw.reset_default_model()
if how == "dropped":
    mesh = faulted_box()
    keep = None
else:
    keep = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=1 / 16, regular=False, qdegree=2)
    mesh = keep.add_fault(("Flt", np.vstack([TIP_A, TIP_B])))
stokes = ve_stokes(mesh)
stokes.solve(timestep=0.01)
model = uw.get_default_model()
names_before_gc = [m.name for m in model._live_meshes()]
try:
    model.save_state(file=str(D / f"{how}.snap.h5"))
    res = "saved"
except Exception as e:  # noqa
    res = f"{type(e).__name__}: {str(e)[:160]}"
allr = uw.mpi.comm.allgather(res)
if uw.mpi.rank == 0:
    print(f"SAVEPROBE {how} np={uw.mpi.size}: live meshes before save {names_before_gc}; result {allr[0]} | same on every rank: {all(r == allr[0] for r in allr)}", flush=True)
