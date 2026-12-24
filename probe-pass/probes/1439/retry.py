"""#1439 efc4b6cb: the retry after a failed step against a run that never failed, per rank. argv: form"""
import sys, os, warnings, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "treeh", "tests"))
import underworld3 as uw
import test_1410_elastoplastic as T
from mpi4py import MPI
comm = MPI.COMM_WORLD
warnings.simplefilter("ignore")
form = sys.argv[1]

def run(fail):
    uw.reset_default_model()
    mesh, solver = T._solver(form, 2, cell=0.25)
    law = T._law(solver, 0.0, 0.1)
    half = T._traction(solver, "rt" + form[:3] + ("f" if fail else "n"))
    for frac in (0.5, 1.05):
        half.sym = frac * T.COHESION / 2
        solver.solve(timestep=1.0)
    out = "none"
    if fail:
        law.Parameters.hardening_modulus = 0.0
        half.sym = 3.0 * T.COHESION / 2
        try:
            solver.solve(timestep=1.0); out = "accepted"
        except Exception as e:
            out = f"raised reason {int(solver.snes.getConvergedReason())}"
        law.Parameters.hardening_modulus = 0.1
    half.sym = 1.1 * T.COHESION / 2
    solver.solve(timestep=1.0)
    nl = int(solver.solve_report.nl_its)
    u = np.asarray(solver.u.data).copy()
    st = [np.asarray(law.law_state[n].data).copy() for n in law.law_state.names]
    return out, nl, u, st, getattr(solver, "_has_solution", None)

a = run(True); b = run(False)
same_u = np.array_equal(a[2], b[2]); same_s = all(np.array_equal(x, y) for x, y in zip(a[3], b[3]))
du = comm.allreduce(float(np.abs(a[2] - b[2]).max(initial=0.0)), op=MPI.MAX)
r = comm.allgather((a[0], a[1], b[1], same_u, same_s))
if comm.rank == 0:
    print(f"RETRY np={comm.size} {form}: per rank (failed step, retry Newton, never-failed Newton, u bit-identical, state bit-identical) {r} | max |du| {du:.2e}", flush=True)
