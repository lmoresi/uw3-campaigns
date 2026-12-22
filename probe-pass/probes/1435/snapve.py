"""H1 #1435: save/restore of a faulted viscoelastic run (test_1107's faulted shear, dt 0.01).
argv: mode DIR. write: 2 steps, save_state, 3rd step -> DIR/ref.npy (global_evaluate of v and of
the stress history's first field at fixed points). same: write then load then the 3rd step again,
compare. read: build the same model (this build), load the file in DIR, 3rd step, compare to
DIR/ref.npy. Prints what happened, gathered."""
import sys
from pathlib import Path
import numpy as np
import underworld3 as uw
sys.path.insert(0, "tests")
from test_1107_stress_history_fault_guard import faulted_box, ve_stokes  # noqa: E402

mode, D = sys.argv[1], Path(sys.argv[2])
P = np.array([[0.3, 0.3], [0.7, 0.6], [0.45, 0.8]])
uw.reset_default_model()
stokes = ve_stokes(faulted_box())
model = uw.get_default_model()
path = str(D / "ve.snap.h5")


def vals():
    a = np.asarray(uw.function.global_evaluate(stokes.u.sym, P), dtype=float).ravel()
    hist = stokes.Unknowns.DFDt.psi_star[0]
    b = np.asarray(uw.function.global_evaluate(hist.sym, P), dtype=float).ravel()
    return np.concatenate([a, b]), f"{type(stokes.Unknowns.DFDt).__name__} store continuous={getattr(hist, 'continuous', '?')} degree={getattr(hist, 'degree', '?')} transport={stokes.stress_transport}"


try:
    if mode in ("write", "same"):
        for _ in range(2):
            stokes.solve(timestep=0.01)
        model.save_state(file=path)
        stokes.solve(timestep=0.01)
        A, desc = vals()
        if mode == "write":
            if uw.mpi.rank == 0:
                np.save(D / "ref.npy", A)
            msg = f"write: saved ({desc})"
        else:
            model.load_state(path)
            stokes.solve(timestep=0.01)
            B, _ = vals()
            msg = f"same: ({desc}) third step after load vs before: max rel diff {np.abs(A - B).max() / np.abs(A).max():.1e}"
    else:
        model.load_state(path)
        stokes.solve(timestep=0.01)
        B, desc = vals()
        ref = np.load(D / "ref.npy")
        msg = f"read: loaded into ({desc}); third step vs writer max rel diff {np.abs(B - ref).max() / np.abs(ref).max():.1e}"
except Exception as e:  # noqa
    msg = f"{mode}: {type(e).__name__}: {str(e)[:200]}"
allm = uw.mpi.comm.allgather(msg)
if uw.mpi.rank == 0:
    print(f"SNAPVE np={uw.mpi.size} {allm[0]} | same on every rank: {all(m == allm[0] for m in allm)}", flush=True)
