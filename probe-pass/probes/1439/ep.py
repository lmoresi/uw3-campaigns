"""#1439 in parallel. argv: mode
  path    : the PR's strain path (load, unload, reverse, turn) for 4 law/form sets; per step the
            global max error against the scalar return, the global sum of accumulated plastic strain
  split   : the same path with a cohesion 100x higher outside a corner x,y < 0.25: per rank, points yielding
  nan     : the store's update of a value that is NaN on one rank only (rank 1)
  param   : a cohesion set to -1 through .sym on one rank only (rank 1), then a solve
  footing : Prandtl's strip footing, both forms, h = b/2: the level / C"""
import sys, os, numpy as np, sympy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "treeh", "tests"))
import underworld3 as uw
import test_1410_elastoplastic as T
from mpi4py import MPI
comm = MPI.COMM_WORLD; rank, size = comm.rank, comm.size
mode = sys.argv[1]
gmax = lambda a: comm.allreduce(float(a), op=MPI.MAX)
gsum = lambda a: comm.allreduce(float(a), op=MPI.SUM)

def say(*a):
    if rank == 0:
        print(*a, flush=True)

def path(form, dim, phi, H, penalty, split=False):
    uw.reset_default_model()
    mesh, solver = T._solver(form, dim)
    law = T._law(solver, phi, H)
    if penalty is not None:
        solver.penalty = penalty
    if split:
        X = mesh.X
        if split == "tanh":   # weak (C) in the corner x, y < 0.25, 100 C elsewhere, a steep smooth step
            w = (1 - sympy.tanh(200 * (X[0] - 0.25))) * (1 - sympy.tanh(200 * (X[1] - 0.25))) / 4
            law.Parameters.cohesion = T.COHESION * (100 - 99 * w)
        else:
            law.Parameters.cohesion = T.COHESION * sympy.Piecewise((1, sympy.And(X[0] < 0.25, X[1] < 0.25)), (100, True))
    scale = uw.function.expression(r"s_{\rm pp}", 0.0, "scale")
    turn = uw.function.expression(r"t_{\rm pp}", 0.0, "turn")
    exact = ((scale * sympy.Matrix(T.STRAIN[dim]) + turn * sympy.Matrix(T.TURN[dim])) * sympy.Matrix(mesh.X).reshape(dim, 1))
    for wall in ("Left", "Right", "Bottom", "Top") + (("Front", "Back") if dim == 3 else ()):
        solver.add_essential_bc(exact.T, wall)
    pl, acc = np.zeros((dim, dim)), 0.0
    plB, accB = np.zeros((dim, dim)), 0.0
    tag = f"{form} {dim}D phi={phi} H={H} pen={penalty}" + (" split" if split else "")
    for k, (s, t) in enumerate(T.PATH):
        E = s * T.STRAIN[dim] + t * T.TURN[dim]
        scale.sym, turn.sym = s, t
        solver.solve(timestep=1.0)
        nl = solver.solve_report.nl_its if hasattr(solver, "solve_report") else -1
        pl, acc = T._return(E, pl, acc, phi, H)
        stored = T._stored(law.law_state["plastic_strain"])
        sacc = np.asarray(law.law_state["accumulated_plastic_strain"].data).ravel()
        if split:
            plB, accB = T._return(E, plB, accB, phi, H, cohesion=100 * T.COHESION)
            eA = np.abs(stored - pl).reshape(len(stored), -1).max(axis=1) if len(stored) else np.zeros(0)
            eB = np.abs(stored - plB).reshape(len(stored), -1).max(axis=1) if len(stored) else np.zeros(0)
            err = np.minimum(eA, eB).max(initial=0.0)
            ny = int(np.count_nonzero(sacc > 0))
            per = comm.allgather((ny, sacc.size))
            say(f"EP np={size} {tag} k={k} s={s:+.1f} t={t:.1f}: max err (nearer of the two returns) {gmax(err):.2e} yielding per rank {per} (exact acc in/out {acc:.3e}/{accB:.3e}) nl {nl}")
        else:
            err = np.abs(stored - pl).max(initial=0.0)
            eacc = np.abs(sacc - acc).max(initial=0.0)
            say(f"EP np={size} {tag} k={k} s={s:+.1f} t={t:.1f}: err plastic {gmax(err):.2e} acc {gmax(eacc):.2e} sum acc {gsum(sacc.sum()):.12e} exact acc {acc:.6e} nl {nl}")

if mode == "path":
    for args in (("displacement", 2, 0.0, 0.0, None), ("mixed", 2, 0.5, 0.3, 0.0), ("mixed", 2, 0.5, 0.3, 1.0), ("mixed", 3, 0.5, 0.3, 0.0)):
        path(*args)
elif mode == "split":
    path("mixed", 2, 0.5, 0.3, 0.0, split=True)
    path("displacement", 2, 0.0, 0.0, None, split=True)
elif mode == "splitt":
    path("mixed", 2, 0.5, 0.3, 0.0, split="tanh")
    path("displacement", 2, 0.0, 0.0, None, split="tanh")
elif mode == "vary":
    kinds = sys.argv[2].split(",") if len(sys.argv) > 2 else ["smooth", "piecewise", "field", "phi_piecewise", "piecewise_H"]
    for kind in kinds:
        uw.reset_default_model()
        mesh, solver = T._solver("mixed", 2)
        law = T._law(solver, 0.3, 0.1)
        X = mesh.X
        if kind == "smooth":
            law.Parameters.cohesion = T.COHESION * (1 + 99 * X[0])
        elif kind == "piecewise":
            law.Parameters.cohesion = T.COHESION * sympy.Piecewise((1, X[0] < 0.5), (100, True))
        elif kind == "field":
            f = uw.discretisation.MeshVariable("cf", mesh, 1, degree=1)
            f.data[:, 0] = T.COHESION * (1 + 99 * np.asarray(f.coords)[:, 0])
            law.Parameters.cohesion = f.sym[0]
        elif kind == "phi_piecewise":
            law.Parameters.friction_angle = sympy.Piecewise((0.3, X[0] < 0.5), (0.1, True))
        elif kind == "phi_smooth":
            law.Parameters.friction_angle = 0.1 + 0.2 * X[0]
        elif kind == "H_smooth":
            law.Parameters.hardening_modulus = 0.1 + 0.4 * X[0]
        elif kind == "phi_field":
            f = uw.discretisation.MeshVariable("pf", mesh, 1, degree=1)
            f.data[:, 0] = 0.1 + 0.2 * np.asarray(f.coords)[:, 0]
            law.Parameters.friction_angle = f.sym[0]
        elif kind == "piecewise_N":
            N = mesh.CoordinateSystem.N
            law.Parameters.cohesion = T.COHESION * sympy.Piecewise((1, N[0] < 0.5), (100, True))
        elif kind == "piecewise_mesh_only":   # a Piecewise of a field, not of a coordinate
            f = uw.discretisation.MeshVariable("wf", mesh, 1, degree=1)
            f.data[:, 0] = np.asarray(f.coords)[:, 0]
            law.Parameters.cohesion = T.COHESION * sympy.Piecewise((1, f.sym[0] < 0.5), (100, True))
        elif kind == "piecewise_H":
            law.Parameters.hardening_modulus = sympy.Piecewise((0.1, X[0] < 0.5), (0.5, True))
        exact = sympy.Matrix(T.STRAIN[2]) * sympy.Matrix(mesh.X).reshape(2, 1) * 2.0
        for wall in ("Left", "Right", "Bottom", "Top"):
            solver.add_essential_bc(exact.T, wall)
        try:
            solver.solve(timestep=1.0)
            acc = np.asarray(law.law_state["accumulated_plastic_strain"].data).ravel()
            out = f"stepped; points yielding {comm.allreduce(int((acc > 0).sum()))} of {comm.allreduce(acc.size)}"
        except Exception as e:
            out = f"{type(e).__name__}: {str(e)[:100]}"
        say(f"VARY np={size} cohesion/phi/H {kind:14s}: {out}")
elif mode == "collapse":
    # past Prandtl's limit: the footing pushed in large steps; per step and rank, the SNES reason,
    # fnorm, Newton count, and whether solve raised or accepted
    for form in ("mixed", "displacement"):
        uw.reset_default_model()
        mesh, solver, settlement, pressure = T._footing(form, 0.5)
        for depth in (0.02, 0.1, 0.3, 0.6, 1.0, 1.5):
            settlement.sym = depth
            try:
                solver.solve(timestep=1.0)
                dec = "accepted"
            except Exception as e:
                dec = f"raised {type(e).__name__}"
            r = solver.solve_report
            mine = (dec, int(r.reason), int(r.nl_its), float(r.fnorm))
            allr = comm.allgather(mine)
            same = all(a == allr[0] for a in allr)
            lev = uw.maths.BdIntegral(mesh, pressure, "Top").evaluate() / T.COHESION
            say(f"COLL np={size} {form:12s} depth {depth:4.2f}: {allr[0][0]} reason {allr[0][1]} nl {allr[0][2]} fnorm {allr[0][3]:.3e} level {lev:.4f} C | same on every rank: {same}" + ("" if same else f" {allr}"))
elif mode == "nofit":
    # pure shear by tractions on a J2 box with no hardening: above the cohesion no equilibrium exists
    for form in ("mixed", "displacement"):
        uw.reset_default_model()
        mesh, solver = T._solver(form, 2, cell=0.25)
        law = T._law(solver, 0.0, 0.0)
        solver.tolerance = 1.0e-8
        half = T._traction(solver, "nf" + form[:3])
        for frac in (0.5, 0.9, 0.99, 1.02, 1.2, 2.0):
            half.sym = frac * T.COHESION / 2
            try:
                solver.solve(timestep=1.0)
                dec = "accepted"
            except Exception as e:
                dec = f"raised {type(e).__name__}"
            r = solver.solve_report
            allr = comm.allgather((dec, int(r.reason), int(r.nl_its), float(r.fnorm)))
            same = all(a == allr[0] for a in allr)
            umax = comm.allreduce(float(np.abs(np.asarray(solver.u.data)).max(initial=0.0)), op=MPI.MAX)
            say(f"NOFIT np={size} {form:12s} traction {frac:4.2f} C: {allr[0][0]} reason {allr[0][1]} nl {allr[0][2]} fnorm {allr[0][3]:.3e} max|u| {umax:.4e} | same on every rank: {same}" + ("" if same else f" {allr}"))
elif mode == "nan":
    from underworld3.systems._integration_point_state import IntegrationPointState
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=0.1, qdegree=2)
    st = IntegrationPointState(mesh, {"a": (uw.VarType.SCALAR, "a"), "b": (uw.VarType.SCALAR, "b")}, prefix="pn")
    d = st["a"].data                     # every rank touches the data (a write may be collective)
    d[...] = np.nan if rank == 1 % size else 0.0
    del d
    say("NAN data written")
    try:
        st.update({"b": 2 * st["a"].sym[0] + 1})
        out = "accepted"
    except Exception as e:
        out = f"{type(e).__name__}: {str(e)[:90]}"
    b = np.asarray(st["b"].data)
    res = comm.gather((rank, out, int(np.asarray(st['a'].data).size), float(np.abs(b).max(initial=0.0))), root=0)
    for r in (res or []):
        say(f"NAN np={size} rank {r[0]} ({r[2]} points): {r[1]} | b written max {r[3]}")
elif mode == "param":
    mesh, solver = T._solver("mixed", 2)
    law = T._law(solver)
    exact = sympy.Matrix(0.1 * T.STRAIN[2]) * sympy.Matrix(mesh.X).reshape(2, 1)
    for wall in ("Left", "Right", "Bottom", "Top"):
        solver.add_essential_bc(exact.T, wall)
    solver.solve(timestep=1.0)
    if rank == 1 % size:
        law.Parameters.cohesion.sym = -1.0
    try:
        solver.solve(timestep=1.0)
        out = "solved"
    except Exception as e:
        out = f"{type(e).__name__}: {str(e)[:90]}"
    print(f"PARAM np={size} rank {rank}: {out}", flush=True)
    comm.Barrier()
    say(f"PARAM np={size} all ranks returned")
elif mode == "footing":
    for form in ("mixed", "displacement"):
        uw.reset_default_model()
        mesh, solver, settlement, pressure = T._footing(form, 0.5)
        its = []
        for depth in (0.01, 0.02, 0.03, 0.05, 0.08, 0.12, 0.16):
            settlement.sym = depth
            solver.solve(timestep=1.0)
            its.append(solver.solve_report.nl_its)
        lev = uw.maths.BdIntegral(mesh, pressure, "Top").evaluate() / T.COHESION
        say(f"FOOT np={size} {form}: level {lev:.6f} C ({100*(lev/(2+np.pi)-1):+.2f}% vs Prandtl) newton {its}")
