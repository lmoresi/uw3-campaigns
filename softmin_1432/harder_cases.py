"""#1432, harder cases: a weak inclined band in a strong visco-elastic host.

argv: fixture strategy start [dt]
  fixture : band   - 2-D box 2 x 1, band half-width 0.08, wall-driven load, then held at yield
            wide   - the same with half-width 0.25 (a larger yielding zone)
            cycle  - band: load, hold (wall stopped), unload (wall reversed), reload
            band3d - 3-D box 1 x 1 x 1, inclined band, wall-driven, small, serial
            nofit  - a horizontal band across the whole box under a traction above its strength:
                     no equilibrium exists for an exact law, so every start must fail
  strategy: softmin (default law) | min | cap (exact below yield, rounded above, delta 0.01)
  start   : warm | cold | retry (warm, then once from zero if the warm solve failed)
Per step: Newton, Krylov, failed, retried, band stress, host stress. RES line totals."""
import os, sys, time, numpy as np, sympy, warnings, underworld3 as uw
warnings.simplefilter("ignore")
fixture, strategy, START = sys.argv[1], sys.argv[2], sys.argv[3]
dt = float(sys.argv[4]) if len(sys.argv) > 4 else 0.05
dim = 3 if fixture in ("band3d", "hsub3d") else 2
TAU_BAND, TAU_HOST = 0.3, 10.0


def cap_law(cm):
    def combine(eta_ve, eta_pl):
        delta = cm._get_yield_softness()
        f = eta_ve / eta_pl
        h = 1 + (delta / 2) * (1 - sympy.exp(-2 * (f - 1) / delta))
        g = sympy.Piecewise((1, f <= 1), (f / h, True))
        return eta_ve / g
    cm._combine_yield = combine


if dim == 2:
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0, 0), maxCoords=(2, 1), cellSize=0.05,
                                             regular=False, qdegree=3)
else:
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0, 0, 0), maxCoords=(1, 1, 1),
                                             cellSize=float(os.environ.get("CELL", "0.2")),
                                             regular=False, qdegree=3)
v = uw.discretisation.MeshVariable("v", mesh, dim, degree=2)
p = uw.discretisation.MeshVariable("p", mesh, 1, degree=1)
s = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
s.constitutive_model = uw.constitutive_models.ViscoElasticPlasticFlowModel(s.Unknowns, order=1)
cm = s.constitutive_model
P = cm.Parameters
P.shear_viscosity_0 = float(os.environ.get("ETA", "1.0e4"))
P.shear_modulus = 1.0
P.dt_elastic = dt
X = mesh.X
x, y = X[0], X[1]
if fixture in ("nofit", "hsub", "hcycle", "usub"):
    dist = sympy.Abs(y - 0.5) if fixture != "usub" else sympy.Integer(0)
    half = 0.08
elif dim == 2:
    th = sympy.pi / 6
    dist = sympy.Abs(-(x - 1) * sympy.sin(th) + (y - 0.5) * sympy.cos(th))
    half = 0.25 if fixture == "wide" else 0.08
elif fixture == "hsub3d":
    dist = sympy.Abs(X[2] - 0.5)
    half = 0.08
else:
    z = X[2]
    th = sympy.pi / 6
    dist = sympy.Abs(-(x - 0.5) * sympy.sin(th) + (z - 0.5) * sympy.cos(th))
    half = 0.12
P.yield_stress = sympy.Piecewise((TAU_BAND, dist < half), (TAU_HOST, True))
if strategy == "min":
    cm.yield_mode = "min"
elif strategy == "cap":
    cm.yield_softness = 0.01
    cap_law(cm)
s.tolerance = 1.0e-8
if fixture == "nofit":
    s.petsc_options["snes_max_it"] = 20

wall = uw.expression(r"V_{wall}", 1.0, "wall speed")
TRACTION = {"tband": 0.35, "tsub": 0.25, "tcycle": 0.35, "hsub": 0.25, "hcycle": 0.25, "usub": 0.25}
if "TRAC" in os.environ:  # the traction as a fraction of the band's yield stress
    TRACTION = {k: float(os.environ["TRAC"]) * TAU_BAND for k in TRACTION}
if fixture == "hsub3d":
    # the spanning band in 3-D: a horizontal band across the box, held in simple
    # shear by a traction at 0.83 of its yield stress
    t0 = float(os.environ.get("TRAC", 0.25 / TAU_BAND)) * TAU_BAND * wall
    s.add_natural_bc(sympy.Matrix([[t0, 0.0, 0.0]]), "Top")
    s.add_natural_bc(sympy.Matrix([[0.0, 0.0, -t0]]), "Left")
    s.add_natural_bc(sympy.Matrix([[0.0, 0.0, t0]]), "Right")
    s.add_dirichlet_bc((0.0, 0.0, 0.0), "Bottom")
elif fixture in TRACTION:
    # held by a traction, as the box in #1432: the loading step's elastic velocity
    # is ~1e5 times the creep that follows, so a warm start is far from its answer
    t0 = TRACTION[fixture] * wall
    s.add_natural_bc(sympy.Matrix([[t0, 0.0]]), "Top")
    s.add_natural_bc(sympy.Matrix([[0.0, -t0]]), "Left")
    s.add_natural_bc(sympy.Matrix([[0.0, t0]]), "Right")
    s.add_dirichlet_bc((0.0, 0.0), "Bottom")
elif fixture == "nofit":
    t0 = 0.5  # above the band's 0.3
    s.add_natural_bc(sympy.Matrix([[t0, 0.0]]), "Top")
    s.add_natural_bc(sympy.Matrix([[0.0, -t0]]), "Left")
    s.add_natural_bc(sympy.Matrix([[0.0, t0]]), "Right")
    s.add_dirichlet_bc((0.0, 0.0), "Bottom")
elif dim == 2:
    s.add_dirichlet_bc((wall, 0.0), "Top")
    s.add_dirichlet_bc((0.0, 0.0), "Bottom")
else:
    s.add_dirichlet_bc((wall, 0.0, 0.0), "Top")
    s.add_dirichlet_bc((0.0, 0.0, 0.0), "Bottom")

if fixture == "cycle":
    schedule = [1.0] * 10 + [0.0] * 4 + [-1.0] * 4 + [1.0] * 10
elif fixture == "nofit":
    schedule = [1.0] * 3
elif fixture in ("tcycle", "hcycle"):
    schedule = [1.0] * 6 + [0.0] * 3 + [-1.0] * 3 + [1.0] * 6
elif fixture in ("tband", "tsub", "hsub", "usub", "hsub3d"):
    schedule = [1.0] * 12
else:
    schedule = [1.0] * 20

band_pt = np.array([[1.0, 0.5]]) if dim == 2 else np.array([[0.5, 0.5, 0.5]])
host_pt = np.array([[0.3, 0.85]]) if dim == 2 else np.array([[0.15, 0.5, 0.85]])
comp = (0, 1) if dim == 2 else (0, 2)


def stress(pt):
    sym = s.Unknowns.DFDt.psi_star[0].sym[comp[0], comp[1]]
    # global_evaluate: a rank-local evaluate misreads points another rank owns (np 4)
    return float(np.asarray(uw.function.global_evaluate(sym, pt)).squeeze())


def its():
    r = s.solve_report
    return int(r.nl_its), int(r.ksp_its), bool(r.converged)


tot = [0, 0, 0, 0]
maxnl = 0
for k, w in enumerate(schedule):
    wall.sym = w
    starts = [True] if (k == 0 or START == "cold") else ([False, True] if START == "retry" else [False])
    nl = kr = retried = 0
    t0 = time.time()
    s._stress_history_prepare(dt)
    s._build(False)
    s._stress_history_advance(dt)
    for attempt, cold in enumerate(starts):
        try:
            s.solve(zero_init_guess=cold, _skip_stress_history=True)
            a, b, ok = its()
        except Exception as e:  # a hard error counts as a failure
            uw.pprint(f"  EXC step {k}: {type(e).__name__}: {str(e)[:120]}")
            a, b, ok = 0, 0, False
        nl += a; kr += b
        if ok:
            break
        if attempt + 1 < len(starts):
            retried += 1
    s._stress_history_post_solve(dt)
    fail = int(not ok)
    tot[0] += nl; tot[1] += kr; tot[2] += fail; tot[3] += retried
    maxnl = max(maxnl, nl)
    uw.pprint(f"STEP {fixture} {strategy} {START} k={k} wall={w:+.0f}: newton {nl} krylov {kr} "
          f"failed {fail} retried {retried} wall {time.time()-t0:.0f}s band {stress(band_pt):+.5f} host {stress(host_pt):+.5f}")
uw.pprint(f"RES {fixture} {strategy} {START} dt={dt:g} eta={P.shear_viscosity_0.sym}: newton {tot[0]} (max/step {maxnl}) krylov {tot[1]} "
      f"failed {tot[2]} retries {tot[3]} band {stress(band_pt):+.5f} host {stress(host_pt):+.5f}")
