"""#1439 delta (dcdb63b6) in parallel. argv: mode [args]
  splitp FORM PARAM : the PR's strain path with PARAM (cohesion|phi|H) a Piecewise: one value in the corner
                      x, y < 0.25, another elsewhere; each point against the nearer of the two scalar returns
  empty             : a mesh with an empty rank: Maxwell steps, a repeated solve, a step past the apex
  restore FORM      : a step that fails (tractions above the cohesion): u, p and the state bit for bit on every rank
  laws              : linear elastic, Maxwell, power law: a few steps, global norms and Newton counts"""
import sys, os, hashlib, warnings, numpy as np, sympy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "treeh", "tests"))
import underworld3 as uw
from mpi4py import MPI
comm = MPI.COMM_WORLD; rank, size = comm.rank, comm.size
gmax = lambda a: comm.allreduce(float(a), op=MPI.MAX)
gsum = lambda a: comm.allreduce(float(a), op=MPI.SUM)
mode = sys.argv[1]

def say(*a):
    if rank == 0:
        print(*a, flush=True)

def digest(arrs):
    h = hashlib.sha256()
    for a in arrs:
        h.update(np.ascontiguousarray(np.asarray(a, dtype=float)).tobytes())
    return h.hexdigest()[:12]

if mode == "splitp":
    import test_1410_elastoplastic as T
    form, param = sys.argv[2], sys.argv[3]
    phi, H = (0.3, 0.1)
    mesh, solver = T._solver(form, 2)
    law = T._law(solver, phi, H)
    X = mesh.X
    corner = sympy.And(X[0] < 0.25, X[1] < 0.25)
    vals = {"cohesion": (T.COHESION, 100 * T.COHESION), "phi": (0.1, 0.5), "H": (0.0, 0.5)}[param]
    pw = sympy.Piecewise((vals[0], corner), (vals[1], True))
    if param == "cohesion": law.Parameters.cohesion = pw
    elif param == "phi": law.Parameters.friction_angle = pw
    else: law.Parameters.hardening_modulus = pw
    scale = uw.function.expression(r"s_{\rm sp}", 0.0, "scale"); turn = uw.function.expression(r"t_{\rm sp}", 0.0, "turn")
    exact = ((scale * sympy.Matrix(T.STRAIN[2]) + turn * sympy.Matrix(T.TURN[2])) * sympy.Matrix(mesh.X).reshape(2, 1))
    for wall in ("Left", "Right", "Bottom", "Top"):
        solver.add_essential_bc(exact.T, wall)
    st = [[np.zeros((2, 2)), 0.0], [np.zeros((2, 2)), 0.0]]
    for k, (s, t) in enumerate(T.PATH):
        E = s * T.STRAIN[2] + t * T.TURN[2]
        scale.sym, turn.sym = s, t
        solver.solve(timestep=1.0)
        for i in (0, 1):
            kw = {"cohesion": dict(cohesion=vals[i]), "phi": dict(), "H": dict()}[param]
            ph = vals[i] if param == "phi" else phi
            hh = vals[i] if param == "H" else H
            st[i] = list(T._return(E, st[i][0], st[i][1], ph, hh, **kw))
        stored = T._stored(law.law_state["plastic_strain"]).reshape(-1, 4)
        sacc = np.asarray(law.law_state["accumulated_plastic_strain"].data).ravel()
        e = [np.abs(stored - st[i][0].reshape(1, 4)).max(axis=1) + np.abs(sacc - st[i][1]) for i in (0, 1)]
        err = np.minimum(e[0], e[1]).max(initial=0.0)
        nA = int(np.count_nonzero(e[0] < e[1]))
        per = comm.allgather((nA, sacc.size))
        say(f"SP np={size} {form} {param} k={k}: max err vs nearer return {gmax(err):.2e} | corner-return points per rank {per} | sum acc {gsum(sacc.sum()):.12e} | nl {solver.solve_report.nl_its}")

elif mode == "empty":
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=1.0)
    cs, ce = mesh.dm.getHeightStratum(0)
    say(f"EMPTY np={size} cells per rank {comm.allgather(ce - cs)}")
    exact_s = sympy.Matrix([[0.0, 0.002], [0.002, 0.0]])
    # 1. Maxwell, three steps then a repeated solve at its own answer
    s = uw.systems.Elasticity(mesh)
    s.constitutive_model = uw.constitutive_models.solid.MaxwellViscoelastic
    P = s.constitutive_model.Parameters; P.shear_modulus, P.bulk_modulus, P.shear_viscosity = 1.0, 5.0 / 3.0, 1.0
    for wall in ("Left", "Right", "Bottom", "Top"):
        s.add_essential_bc((exact_s * sympy.Matrix(mesh.X).reshape(2, 1)).T, wall)
    for k in range(3):
        s.solve(timestep=0.1)
    s.solve()
    say(f"EMPTY np={size} Maxwell 3 steps + a repeated solve: reason {comm.allgather(int(s.snes.getConvergedReason()))} nl {s.solve_report.nl_its}")
    # 2. ElastoPlastic DP, no hardening, pulled past the apex
    import test_1410_elastoplastic as T
    for form in ("Elasticity", "Elasticity_Mixed"):
        uw.reset_default_model()
        mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=1.0)
        s = getattr(uw.systems, form)(mesh)
        s.constitutive_model = uw.constitutive_models.solid.ElastoPlastic
        P = s.constitutive_model.Parameters
        P.shear_modulus, P.bulk_modulus, P.cohesion, P.friction_angle = 1.0, 5.0 / 3.0, T.COHESION, 0.4
        ex = sympy.Matrix(T.APEX) * sympy.Matrix(mesh.X).reshape(2, 1)
        for wall in ("Left", "Right", "Bottom", "Top"):
            s.add_essential_bc(ex.T, wall)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                s.solve(timestep=1.0); out = f"stepped reason {int(s.snes.getConvergedReason())}"
            except Exception as e:
                out = f"raised {type(e).__name__}"
        told = sum("past the apex" in str(w.message) for w in caught)
        say(f"EMPTY np={size} {form} past the apex: {comm.allgather(out)} warned per rank {comm.allgather(told)}")

elif mode == "restore":
    import test_1410_elastoplastic as T
    form = sys.argv[2]
    mesh, solver = T._solver(form, 2, cell=0.25)
    law = T._law(solver, 0.0, 0.1)
    half = T._traction(solver, "rs" + form[:3])
    for frac in (0.5, 1.05):          # a step that yields with hardening, then held
        half.sym = frac * T.COHESION / 2
        solver.solve(timestep=1.0)
    snap = lambda: digest([solver.u.data] + ([solver.p.data] if getattr(solver.Unknowns, "p", None) is not None else []) + [law.law_state[n].data for n in law.law_state.names])
    before = snap(); steps_before = getattr(solver, "_previous_time_step", None)
    # now remove the hardening's help: a load far above what hardening can hold in one step with a bad tangent
    law.Parameters.hardening_modulus = 0.0
    half.sym = 3.0 * T.COHESION / 2
    try:
        solver.solve(timestep=1.0); out = "accepted"
    except Exception as e:
        out = f"raised {type(e).__name__}"
    after = snap()
    allr = comm.allgather((out, before == after, int(solver.snes.getConvergedReason())))
    say(f"RESTORE np={size} {form}: per rank (decision, u/p/state bit-identical to before, reason) {allr}")
    law.Parameters.hardening_modulus = 0.1
    half.sym = 1.1 * T.COHESION / 2
    try:
        solver.solve(timestep=1.0); out2 = f"accepted reason {int(solver.snes.getConvergedReason())}"
    except Exception as e:
        out2 = f"raised {type(e).__name__}"
    say(f"RESTORE np={size} {form}: the next step at 1.1 C with H restored: {comm.allgather(out2)}")

elif mode == "laws":
    for lawname in ("LinearElastic", "MaxwellViscoelastic", "PowerLawViscoelastic"):
        for form in ("Elasticity", "Elasticity_Mixed"):
            uw.reset_default_model()
            mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=0.1, regular=True)
            s = getattr(uw.systems, form)(mesh)
            s.constitutive_model = getattr(uw.constitutive_models.solid, lawname)
            P = s.constitutive_model.Parameters
            P.shear_modulus, P.bulk_modulus = 1.0, 5.0 / 3.0
            if lawname != "LinearElastic":
                P.shear_viscosity = 1.0
            x, y = mesh.X
            s.add_essential_bc([0.0, 0.0], "Bottom")
            s.add_essential_bc([None, 0.0], "Top")
            s.add_natural_bc(sympy.Matrix([[-0.3 * (1 + x), 0.0]]) , "Top")
            s.add_natural_bc(sympy.Matrix([[0.0, 0.05 * sympy.sin(3 * y)]]), "Right")
            its, norms = [], []
            for k in range(4):
                if lawname == "LinearElastic":
                    s.solve()
                else:
                    s.solve(timestep=0.2)
                its.append(int(s.solve_report.nl_its))
                u = np.asarray(s.u.data)
                pts = np.array([[0.25, 0.3], [0.5, 0.5], [0.8, 0.9], [0.95, 0.1]])
                vals = np.asarray(uw.function.global_evaluate(s.u.sym, pts)).ravel()
                norms.append(gmax(np.abs(u).max(initial=0.0)))
                norms.extend(vals.tolist())
            say(f"LAWS np={size} {lawname:20s} {form:16s} newton {its} sumsq u " + " ".join(f"{n:.15e}" for n in norms[-9:]))
