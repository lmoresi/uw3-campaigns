"""Item 2 (C1): in an ordinary nonlinear time loop, how often does a warm ||F(x0)||
exceed ||F(0)||, and what would the proposed reference (||F(0)|| alone) cost?
Viscoplastic convection in an annulus: eta = 1 / (1/eta_T + 2 edot_II / tau_y),
eta_T = exp(-ln(1e3) T), buoyancy Ra T r_hat, T advected each step (default solver
settings, warm Stokes every step). On a step where F_x0 > F_0 the same step is
re-solved from the same warm guess at tolerance 1e-4 * F_0 / F_x0 (the proposal's
target), the iterations and the answer difference recorded, and the loop goes on
with today's answer.
usage: vp.py <rotated|standard> [steps] [tau_y]"""
import sys, json, time
import numpy as np, sympy, underworld3 as uw

print("uw3:", uw.__file__, flush=True)
ROUTE = sys.argv[1]
NSTEP = int(sys.argv[2]) if len(sys.argv) > 2 else 40
TAUY = float(sys.argv[3]) if len(sys.argv) > 3 else 1e4
RA = float(sys.argv[4]) if len(sys.argv) > 4 else 1e6

mesh = uw.meshing.Annulus(radiusOuter=1.0, radiusInner=0.55, cellSize=0.06)
x, y = mesh.X
r = sympy.sqrt(x**2 + y**2)
th = sympy.atan2(y, x)
v = uw.discretisation.MeshVariable("V", mesh, 2, degree=2)
p = uw.discretisation.MeshVariable("P", mesh, 1, degree=1)
T = uw.discretisation.MeshVariable("T", mesh, 1, degree=2)
st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
st.constitutive_model = uw.constitutive_models.ViscousFlowModel
e = st.strainrate
edot = sympy.sqrt(sum(e[i, j] ** 2 for i in range(2) for j in range(2)) / 2 + 1e-12)
etaT = sympy.exp(-sympy.log(1e3) * T.sym[0])
st.constitutive_model.Parameters.shear_viscosity_0 = 1 / (1 / etaT + 2 * edot / TAUY)
st.petsc_use_pressure_nullspace = True
st.bodyforce = RA * T.sym[0] * sympy.Matrix([x / r, y / r])
if ROUTE == "rotated":
    st._rotated_use_lu = True        # the iterative route ground for 20 min at step 5 (no hierarchy)
    st.add_rotated_freeslip_bc(0.0, "Upper")
    st.add_rotated_freeslip_bc(0.0, "Lower")
else:
    st.add_dirichlet_bc((0.0, 0.0), "Upper")
    st.add_dirichlet_bc((0.0, 0.0), "Lower")

adv = uw.systems.AdvDiffusion(mesh, u_Field=T, V_fn=v.sym)
adv.constitutive_model = uw.constitutive_models.DiffusionModel
adv.constitutive_model.Parameters.diffusivity = 1.0
adv.add_dirichlet_bc(1.0, "Lower")
adv.add_dirichlet_bc(0.0, "Upper")
X = np.asarray(T.coords)
R = np.sqrt((X**2).sum(1))
TH = np.arctan2(X[:, 1], X[:, 0])
s = (R - 0.55) / 0.45
T.array[:, 0, 0] = np.clip(1 - s + 0.05 * np.sin(np.pi * s) * np.cos(5 * TH), 0, 1)


def measure():
    if ROUTE == "rotated":
        i = st._rotated_freeslip_info
        return float(i["rnorm0"]), float(i["fnorm_rest"] or 0.0), int(i["nonlinear_iterations"]), bool(i["converged"])
    c = st._convergence_reference
    return (float(c["F_x0"]), float(c["F_0"]), int(st.snes.getIterationNumber()),
            bool(st.snes.getConvergedReason() > 0))


rows = []
for k in range(NSTEP):
    U0, P0 = np.asarray(v.array).copy(), np.asarray(p.array).copy()
    t0 = time.perf_counter()
    st.tolerance = 1e-4
    st.solve(zero_init_guess=(k == 0))
    t_today = time.perf_counter() - t0
    Fx0, F0, its, conv = measure()
    row = dict(route=ROUTE, step=k, Fx0=Fx0, F0=F0, its=its, conv=conv, t=t_today)
    if k > 0 and F0 > 0 and Fx0 > F0:
        U1, P1 = np.asarray(v.array).copy(), np.asarray(p.array).copy()
        v.array[...] = U0
        p.array[...] = P0
        st.tolerance = 1e-4 * F0 / Fx0
        t0 = time.perf_counter()
        st.solve(zero_init_guess=False)
        row.update(t_prop=time.perf_counter() - t0)
        _, _, its2, conv2 = measure()
        U2 = np.asarray(v.array).ravel()
        row.update(its_prop=its2, conv_prop=conv2,
                   du=float(np.linalg.norm(U2 - U1.ravel()) / np.linalg.norm(U2)))
        v.array[...] = U1
        p.array[...] = P1
        st.tolerance = 1e-4
    print(json.dumps(row), flush=True)
    rows.append(row)
    dt = adv.estimate_dt()
    adv.solve(timestep=float(dt))

w = [q for q in rows if q["step"] > 0]
hit = [q for q in w if q["Fx0"] > q["F0"]]
print(json.dumps(dict(summary=ROUTE, warm_steps=len(w), exceed=len(hit),
                      its_today=sum(q["its"] for q in hit), its_prop=sum(q.get("its_prop", 0) for q in hit),
                      t_today=sum(q["t"] for q in hit), t_prop=sum(q.get("t_prop", 0) for q in hit),
                      max_du=max([q["du"] for q in hit], default=0.0),
                      ratio_max=max(q["Fx0"] / q["F0"] for q in w), ratio_median=float(np.median([q["Fx0"] / q["F0"] for q in w])))),
      flush=True)
