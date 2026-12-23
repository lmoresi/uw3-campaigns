"""#1440 in parallel: the #1432 notice per rank, per solver, and the fields' digest (to compare with development).
Builders are the PR's own test fixtures. argv: [steps]"""
import sys, os, hashlib, warnings, numpy as np, sympy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "treeh", "tests"))
import underworld3 as uw
import test_1432_softmin_elastic_notice as T
from mpi4py import MPI
comm = MPI.COMM_WORLD
steps = int(sys.argv[1]) if len(sys.argv) > 1 else 3

def build(name):
    if name in T.SOLVERS:
        return T.SOLVERS[name]()
    s = T._stokes()
    if name == "stokes_min":
        s.constitutive_model.yield_mode = "min"
    elif name == "multi_material_none":
        s = T._multi_material(yielding=False)
    elif name == "stokes_delta0":
        s.constitutive_model.yield_softness = 0.0
    elif name == "stokes_oo_expr":
        s.constitutive_model.Parameters.yield_stress = uw.expression(r"\tau_{y,p1440}", sympy.oo, "never")
    return s

CASES = list(T.SOLVERS) + ["stokes_min", "stokes_delta0", "stokes_oo_expr", "multi_material_none"]
for name in CASES:
    uw.reset_default_model()
    s = build(name)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for _ in range(steps):
            s.solve(timestep=0.1)
    n = sum("#1432" in str(w.message) for w in caught)
    counts = comm.allgather(n)
    u = s.Unknowns
    h = hashlib.sha256()
    for var in (u.u, u.p) if getattr(u, "p", None) is not None else (u.u,):
        h.update(np.ascontiguousarray(np.asarray(var.data, dtype=float)).tobytes())
    digs = comm.allgather(h.hexdigest()[:12])
    vloc = np.asarray(u.u.data, dtype=float)
    ss = comm.allreduce(float((vloc ** 2).sum()), op=MPI.SUM)
    mx = comm.allreduce(float(np.abs(vloc).max()) if vloc.size else 0.0, op=MPI.MAX)
    if comm.rank == 0:
        print(f"NORM np={comm.size} {name:20s} sumsq_v {ss:.15e} max_v {mx:.15e}", flush=True)
    if comm.rank == 0:
        print(f"NOTICE np={comm.size} {name:20s} per-rank {counts} digest {'/'.join(digs)}", flush=True)
