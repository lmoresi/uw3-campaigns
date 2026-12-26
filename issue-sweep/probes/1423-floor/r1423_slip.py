"""#1314 follow-up (C1): the elastic slip of the discontinuous store (#1435, the faulted default)
against an independent reference, the mode-II crack in an infinite incompressible plane:
    slip(x) = (tau / G) sqrt(a^2 - x^2),   a = 0.5,  nu = 1/2
Salam's configuration (frictionless split-node fault, eta = 1000, G = 1, shear traction 0.0118
ramped over t = 0.1), the box scaled by s (s = 1 is Salam's 4 x 2), at h = 0.2 / 2^refinement.
Slip profile read at t = 0.3, less the Maxwell creep since the ramp. Usage:
    r1314_elastic.py <s> <refinement> [dt]"""
import sys, json, time, warnings; warnings.filterwarnings("ignore")
import numpy as np, sympy, underworld3 as uw
from underworld3.utilities import fault_contact as FC
print("UNDERWORLD3", uw.__file__, file=sys.stderr)

s_box, refinement = float(sys.argv[1]), int(sys.argv[2])
dt = float(sys.argv[3]) if len(sys.argv) > 3 else 0.05
# #1423 review: the load scale, the solver tolerance (None = the default) and LU (1) or iterative (0)
SCALE = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
TOL = None if len(sys.argv) <= 5 or sys.argv[5] == "default" else float(sys.argv[5])
USE_LU = (sys.argv[6] == "1") if len(sys.argv) > 6 else True
G, ETA, TAUS, TAUN, RAMP, A = 1.0, 1000.0, 0.0118, 0.02, 0.1, 0.5
T_READ = 0.3

t0 = time.time()
base = uw.meshing.UnstructuredSimplexBox(minCoords=(-2.0 * s_box, -1.0 * s_box), maxCoords=(2.0 * s_box, 1.0 * s_box),
                                         cellSize=0.2, regular=False, qdegree=3, refinement=refinement)
mesh = base.add_fault(("Fault", np.array([[-A, 0.0], [A, 0.0]])))
v = uw.discretisation.MeshVariable("U", mesh, 2, degree=2)
p = uw.discretisation.MeshVariable("P", mesh, 1, degree=0, continuous=False)
ts_f = uw.discretisation.MeshVariable("ts", mesh, 1, degree=1)
tn_f = uw.discretisation.MeshVariable("tn", mesh, 1, degree=1)
st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)          # the faulted default store (#1435)
st.constitutive_model = uw.constitutive_models.ViscoElasticPlasticFlowModel(st.Unknowns, order=1)
cm = st.constitutive_model
cm.Parameters.shear_viscosity_0 = ETA; cm.Parameters.shear_modulus = G; cm.Parameters.dt_elastic = dt
if TOL is not None:
    st.tolerance = TOL
st._rotated_use_lu = USE_LU
s, n_ = ts_f.sym[0], tn_f.sym[0]
st.add_natural_bc(-sympy.Matrix([[s, -n_]]), "Top")
st.add_natural_bc(-sympy.Matrix([[n_, -s]]), "Left")
st.add_natural_bc(-sympy.Matrix([[-n_, s]]), "Right")
st.add_dirichlet_bc((0.0, 0.0), "Bottom")
st.add_fault_bc(0, boundary="Fault")

def jumps():
    coords, jmp, normals = FC.fault_pair_jumps(st, "Fault", st._rotated_freeslip_info)
    tang = np.column_stack([-normals[:, 1], normals[:, 0]])
    return np.asarray(coords)[:, 0], np.einsum("ij,ij->i", jmp, tang)

its, conv = [], []
t, slip, nstep = 0.0, None, int(round(T_READ / dt))
for k in range(1, nstep + 1):
    t += dt
    r = min(1.0, t / RAMP); ramp = r * r * (3 - 2 * r)
    ts_f.data[:, 0] = ramp * TAUS * SCALE; tn_f.data[:, 0] = ramp * TAUN * SCALE
    st.solve(timestep=dt, zero_init_guess=(k == 1))
    xs, V = jumps()
    V = V / SCALE
    info = st._rotated_freeslip_info
    its.append(int(info["nonlinear_iterations"])); conv.append(bool(info["converged"]))
    slip = V * dt if slip is None else slip + V * dt
ddt = st.Unknowns.DFDt
store = dict(degree=int(ddt.psi_star[0].degree), continuous=bool(ddt.psi_star[0].continuous))
# the Maxwell creep since the end of the ramp, at the final slip rate: removed to compare with elasticity
elastic = slip - V * (T_READ - RAMP)
order = np.argsort(xs); xs, elastic, V = xs[order], elastic[order], V[order]
ref = (TAUS / G) * np.sqrt(np.clip(A ** 2 - xs ** 2, 0.0, None))
inner = np.abs(xs) < 0.8 * A
centre = float(elastic[np.argmin(np.abs(xs))])
print(json.dumps(dict(scale=SCALE, tol=TOL, lu=USE_LU, its=its, all_conv=all(conv), s=s_box, refinement=refinement, h=0.2 / 2 ** refinement, dt=dt, store=store,
                      slip_centre=centre, slip_profile=[float(e) for e in elastic], ref_centre=(TAUS / G) * A, err_centre=centre / ((TAUS / G) * A) - 1.0,
                      err_profile_inner=float(np.sqrt(np.mean((elastic[inner] - ref[inner]) ** 2)) / ((TAUS / G) * A)),
                      V_end_centre=float(V[np.argmin(np.abs(xs))]), creep_removed=float(V[np.argmin(np.abs(xs))] * (T_READ - RAMP)),
                      n_pairs=int(len(xs)), seconds=round(time.time() - t0))), flush=True)
