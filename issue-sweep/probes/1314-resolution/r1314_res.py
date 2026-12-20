"""#1314, Louis's question: is the time-step dependence of Salam's slip a matter of resolution?
Salam's configuration (frictionless split-node fault, eta = 1000, G = 1) at refinement r of the
cellSize-0.2 box (h ~ 0.2 / 2^r), with the default continuous store or the discontinuous store
with "none". Per save: the stress the store fails to keep, ||sigma - committed|| / ||sigma||,
over the whole domain and in a disc of radius 0.1 around each fault tip.
Usage: r1314_res.py <cont|dgrid> <refinement> <dt> [t_end]"""
import sys, json, time, warnings; warnings.filterwarnings("ignore")
import numpy as np, sympy, underworld3 as uw
from underworld3.utilities import fault_contact as FC
print("UNDERWORLD3", uw.__file__, file=sys.stderr)

history, refinement, dt = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
t_end = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
G, ETA, TAUS, TAUN, RAMP = 1.0, 1000.0, 0.0118, 0.02, 0.1
TIP_R = 0.1

t0 = time.time()
base = uw.meshing.UnstructuredSimplexBox(minCoords=(-2.0, -1.0), maxCoords=(2.0, 1.0),
                                         cellSize=0.2, regular=False, qdegree=3, refinement=refinement)
mesh = base.add_fault(("Fault", np.array([[-0.5, 0.0], [0.5, 0.0]])))
x, y = mesh.X
v = uw.discretisation.MeshVariable("U", mesh, 2, degree=2)
p = uw.discretisation.MeshVariable("P", mesh, 1, degree=0, continuous=False)
ts_f = uw.discretisation.MeshVariable("ts", mesh, 1, degree=1)
tn_f = uw.discretisation.MeshVariable("tn", mesh, 1, degree=1)
dfdt = None
if history == "dgrid":
    dfdt = uw.systems.ddt.EulerianSUPG(
        mesh, sympy.Matrix.zeros(2, 2), v.sym, vtype=uw.VarType.SYM_TENSOR,
        degree=1, continuous=False, order=1, varsymbol=r"{F[ u ] }",
        smoothing=0.0, transport_on_update=False, units=uw.units.Pa)
st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p, DFDt=dfdt)
st.constitutive_model = uw.constitutive_models.ViscoElasticPlasticFlowModel(st.Unknowns, order=1)
cm = st.constitutive_model
cm.Parameters.shear_viscosity_0 = ETA; cm.Parameters.shear_modulus = G; cm.Parameters.dt_elastic = dt
st.tolerance = 1e-6
st._rotated_use_lu = True
s, n_ = ts_f.sym[0], tn_f.sym[0]
st.add_natural_bc(-sympy.Matrix([[s, -n_]]), "Top")
st.add_natural_bc(-sympy.Matrix([[n_, -s]]), "Left")
st.add_natural_bc(-sympy.Matrix([[-n_, s]]), "Right")
st.add_dirichlet_bc((0.0, 0.0), "Bottom")
st.add_fault_bc(0, boundary="Fault")
ddt = st.Unknowns.DFDt

# per-save loss: the stress snapshotted onto discontinuous P1 before the commit (the flux reads
# the history the commit overwrites), against what the store holds after it
S = [uw.discretisation.MeshVariable(f"S{c}", mesh, 1, degree=1, continuous=False) for c in ("xx", "xy", "yy")]
SP = [uw.systems.Projection(mesh, w) for w in S]
for pr in SP:
    pr.smoothing = 0.0
in_tips = sympy.Piecewise((1.0, ((x - 0.5) ** 2 + y ** 2 < TIP_R ** 2) | ((x + 0.5) ** 2 + y ** 2 < TIP_R ** 2)), (0.0, True))
losses = []
orig = ddt.commit_flux_to_history
def commit(flux, verbose=False):
    F = sympy.Matrix(flux)
    for pr, (i, j) in zip(SP, ((0, 0), (0, 1), (1, 1))):
        pr.uw_function = F[i, j]; pr.solve()
    orig(flux, verbose=verbose)
    Sm = sympy.Matrix([[S[0].sym[0], S[1].sym[0]], [S[1].sym[0], S[2].sym[0]]])
    D = Sm - sympy.Matrix(ddt.psi_star[0].sym)
    d2 = sum(D[i, j] ** 2 for i in range(2) for j in range(2))
    s2 = sum(Sm[i, j] ** 2 for i in range(2) for j in range(2))
    I = lambda e: float(uw.maths.Integral(mesh, e).evaluate())
    dg, sg, dt_, st_ = I(d2), I(s2), I(d2 * in_tips), I(s2 * in_tips)
    losses.append((np.sqrt(dg / sg), np.sqrt(dt_ / st_), dt_ / dg if dg > 0 else 0.0))
ddt.commit_flux_to_history = commit

def centre_slip_rate():
    coords, jumps, normals = FC.fault_pair_jumps(st, "Fault", st._rotated_freeslip_info)
    tang = np.column_stack([-normals[:, 1], normals[:, 0]])
    V = np.einsum("ij,ij->i", jumps, tang)
    return float(V[np.argmin(np.abs(coords[:, 0]))])

t, slip, nstep = 0.0, 0.0, int(round(t_end / dt))
for k in range(1, nstep + 1):
    t += dt
    r = min(1.0, t / RAMP); ramp = r * r * (3 - 2 * r)
    ts_f.data[:, 0] = ramp * TAUS; tn_f.data[:, 0] = ramp * TAUN
    st.solve(timestep=dt, zero_init_guess=(k == 1))
    V = centre_slip_rate(); slip += V * dt
held = [l for (kk, l) in enumerate(losses) if (kk + 1) * dt > RAMP + 1e-9]
nverts = mesh.dm.getDepthStratum(0)[1] - mesh.dm.getDepthStratum(0)[0]
print(json.dumps(dict(history=history, refinement=refinement, h=0.2 / 2 ** refinement, vertices=int(nverts), dt=dt,
                      t_end=t_end, slip=slip, V_end=V, Vdt=V * dt,
                      loss_global=float(np.mean([l[0] for l in held])), loss_tips=float(np.mean([l[1] for l in held])),
                      tip_share_of_loss_sq=float(np.mean([l[2] for l in held])), seconds=round(time.time() - t0))), flush=True)
