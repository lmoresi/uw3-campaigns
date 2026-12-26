"""Independent probe of the rotated loop's absolute floor (#1423 review).

Each case compares a default solve with a tight reference solve (snes_atol 0,
tolerance 1e-11) of the same problem, and prints converged, iterations, the
floor and its scale, and the relative velocity error against the reference.
Run on the branch and on development; same script.
usage: python probe_1423.py <case> [out.jsonl]
cases: contrast, sweep, timeload, moved, vedrop
"""
import json
import sys

import numpy as np
import sympy

import underworld3 as uw

print("uw3:", uw.__file__, flush=True)
CASE = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else None
_K = [0]


def emit(**kw):
    print(json.dumps(kw), flush=True)
    if OUT:
        with open(OUT, "a") as f:
            f.write(json.dumps(kw) + "\n")


def annulus(cs=0.1):
    return uw.meshing.Annulus(radiusOuter=1.0, radiusInner=0.5, cellSize=cs)


def stokes(mesh, load, contrast=1.0, tol=None, atol=None, datum=None, phase=0.0, lu=False):
    _K[0] += 1
    k = _K[0]
    x, y = mesh.X
    v = uw.discretisation.MeshVariable(f"V{k}", mesh, 2, degree=2)
    p = uw.discretisation.MeshVariable(f"P{k}", mesh, 1, degree=1)
    st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    r = sympy.sqrt(x**2 + y**2)
    th = sympy.atan2(y, x)
    # a smooth radial viscosity step at r = 0.75, contrast between the walls
    eta = 1 + (contrast - 1) * (1 + sympy.tanh((r - 0.75) / 0.03)) / 2
    st.constitutive_model.Parameters.shear_viscosity_0 = eta
    st.petsc_use_pressure_nullspace = True
    st.bodyforce = load * sympy.Matrix([x / r, y / r]) * sympy.cos(2 * th + phase)
    st.add_dirichlet_bc((0.0, 0.0), "Lower")
    st.add_rotated_freeslip_bc(0.0 if datum is None else datum * sympy.cos(2 * th), "Upper")
    if tol is not None:
        st.tolerance = tol
    if atol is not None:
        st.petsc_options["snes_atol"] = atol
    if lu:
        st._rotated_use_lu = True
    return st, v


def vel(v):
    return np.asarray(v.array).ravel().copy()


def rel(a, b):
    nb = np.linalg.norm(b)
    return float(np.linalg.norm(a - b) / nb) if nb > 0 else float(np.linalg.norm(a))


def info_of(st):
    i = st._rotated_freeslip_info
    return dict(conv=bool(i["converged"]), its=int(i["nonlinear_iterations"]),
                rnorm=float(i["rnorm"]), ref=float(i["ref"] or 0.0),
                floor=i.get("atol_floor"), S=i.get("floor_scale"))


def solve_pair(mesh, load, contrast, **kw):
    st, v = stokes(mesh, load, contrast, **kw)
    st.solve()
    a = info_of(st)
    u = vel(v)
    sr, vr = stokes(mesh, load, contrast, tol=1e-11, atol=0.0,
                    **{k: w for k, w in kw.items() if k not in ("tol", "atol")})
    sr.solve()
    b = info_of(sr)
    return a, b, u, vel(vr)


if CASE == "contrast":
    mesh = annulus(0.1)
    for c in (1.0, 1e4, 1e6, 1e8):
        for load in (1.0, 1e-10):
            lu = c >= 1e6
            a, b, u, ur = solve_pair(mesh, load, c, lu=lu)
            emit(case=CASE, contrast=c, load=load, lu=lu, err=rel(u, ur), run=a, ref_run=b,
                 umax=float(np.abs(u).max()))

elif CASE == "sweep":
    mesh = annulus(0.1)
    for c in (1e4,):
        for load in (1.0, 1e-3, 1e-6, 1e-8, 1e-10, 1e-12, 1e-14):
            a, b, u, ur = solve_pair(mesh, load, c)
            emit(case=CASE, contrast=c, load=load, err=rel(u, ur), run=a, ref_run=b)

elif CASE == "timeload":
    # stationary warm starts through a time-dependent load: amplitude and phase
    # change each step; the last steps fall to 1e-12 after a load of 1.
    mesh = annulus(0.1)
    st, v = stokes(mesh, 1.0, 1e4)
    loads = [1.0, 0.8, 0.5, 1.0, 1e-12, 1e-12, 0.0]
    phases = [0.0, 0.3, 0.6, 0.9, 0.9, 1.2, 0.0]
    for k, (L, ph) in enumerate(zip(loads, phases)):
        x, y = mesh.X
        r = sympy.sqrt(x**2 + y**2)
        th = sympy.atan2(y, x)
        st.bodyforce = L * sympy.Matrix([x / r, y / r]) * sympy.cos(2 * th + ph)
        st.solve(zero_init_guess=(k == 0))
        a = info_of(st)
        u = vel(v)
        sr, vr = stokes(mesh, L, 1e4, tol=1e-11, atol=0.0, phase=ph)
        sr.solve()
        ur = vel(vr)
        emit(case=CASE, step=k, load=L, phase=ph, run=a,
             err=rel(u, ur), abs_u=float(np.abs(u).max()), abs_uref=float(np.abs(ur).max()))

elif CASE == "moved":
    # warm start after the mesh moves (a radial stretch of the interior nodes),
    # at loads 1 and 1e-10; S must be measured on the moved mesh.
    for load in (1.0, 1e-10):
        uw.reset_default_model()
        mesh = annulus(0.1)
        st, v = stokes(mesh, load, 1e4)
        st.solve()
        X = np.asarray(mesh.X.coords).copy()
        R = np.sqrt((X**2).sum(1))
        f = 1 + 0.05 * np.sin(np.pi * (R - 0.5) / 0.5) * np.cos(3 * np.arctan2(X[:, 1], X[:, 0]))
        with mesh._coord_mutation():
            mesh._deform_mesh(X * f[:, None])
        st.solve(zero_init_guess=False)
        a = info_of(st)
        u = vel(v)
        sr, vr = stokes(mesh, load, 1e4, tol=1e-11, atol=0.0)
        sr.solve()
        sc, vc = stokes(mesh, load, 1e4)
        sc.solve()
        st.solve(zero_init_guess=True)
        emit(case=CASE, load=load, run=a, err=rel(u, vel(vr)),
             err_fresh_cold=rel(vel(vc), vel(vr)), err_same_solver_cold=rel(vel(v), vel(vr)))

elif CASE == "vedrop":
    # Maxwell host with a viscous split fault (the test's repro), the load held
    # 10 steps, then removed for 10 steps; at scales 1 and 1e-6 and a tight
    # reference at scale 1. Slip at the fault centre per step, divided by scale.
    from underworld3.utilities import fault_contact as FC

    def run(scale, tight):
        uw.reset_default_model()
        dt = 0.5
        base = uw.meshing.UnstructuredSimplexBox(minCoords=(-2.0, -1.0), maxCoords=(2.0, 1.0),
                                                 cellSize=0.25, regular=False, qdegree=3,
                                                 refinement=1)
        mesh = base.add_fault(("Fault", np.array([[-0.5, 0.0], [0.5, 0.0]])))
        v = uw.discretisation.MeshVariable("U", mesh, 2, degree=2)
        p = uw.discretisation.MeshVariable("P", mesh, 1, degree=0, continuous=False)
        st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
        st.constitutive_model = uw.constitutive_models.ViscoElasticPlasticFlowModel(
            st.Unknowns, order=1)
        st.constitutive_model.Parameters.shear_viscosity_0 = 1.0
        st.constitutive_model.Parameters.shear_modulus = 1.0
        st.constitutive_model.Parameters.dt_elastic = dt
        ts, tn = 0.0118 * scale, 0.02 * scale
        A = uw.function.expression(r"A_{load}", 1.0, "load on/off")
        st.add_natural_bc(-A * sympy.Matrix([[ts, -tn]]), "Top")
        st.add_natural_bc(-A * sympy.Matrix([[tn, -ts]]), "Left")
        st.add_natural_bc(-A * sympy.Matrix([[-tn, ts]]), "Right")
        st.add_dirichlet_bc((0.0, 0.0), "Bottom")
        st.add_fault_bc(0.5, "Fault")
        if tight:
            st.tolerance = 1e-10
            st.petsc_options["snes_atol"] = 0.0
        out, slip = [], 0.0
        for k in range(45):
            A.sym = sympy.Float(1.0 if k < 30 else 0.0)
            st.solve(timestep=dt, zero_init_guess=(k == 0))
            i = st._rotated_freeslip_info
            c, j, n = FC.fault_pair_jumps(st, "Fault", i)
            tangent = np.column_stack([-n[:, 1], n[:, 0]])
            V = float(np.einsum("ij,ij->i", j, tangent)[np.argmin(np.abs(c[:, 0]))])
            slip += V * dt
            out.append(dict(k=k, slip=slip / scale, V=V / scale, conv=bool(i["converged"]),
                            its=int(i["nonlinear_iterations"]), floor=i.get("atol_floor"),
                            S=i.get("floor_scale"), ref=float(i["ref"] or 0), rnorm=float(i["rnorm"])))
        return out

    ref = run(1.0, True)
    for scale in (1.0, 1e-6):
        r = run(scale, False)
        for a, b in zip(r, ref):
            emit(case=CASE, scale=scale, k=a["k"], slip=a["slip"], slip_ref=b["slip"],
                 V=a["V"], V_ref=b["V"],
                 errV=abs(a["V"] - b["V"]) / max(abs(b["V"]), 1e-300),
                 conv=a["conv"], its=a["its"], floor=a["floor"], S=a["S"],
                 ref=a["ref"], rnorm=a["rnorm"])

if CASE == "datum":
    # a wall datum with a body force beside it, cold and then warm-started to a
    # 10% larger datum, at scales 1, 1e-6 and 1e-12; contrast 1e4
    mesh = annulus(0.1)
    for sc in (1.0, 1e-6, 1e-12):
        st, v = stokes(mesh, 0.3 * sc, 1e4, datum=0.1 * sc)
        st.solve()
        a = info_of(st)
        u = vel(v)
        sr, vr = stokes(mesh, 0.3 * sc, 1e4, datum=0.1 * sc, tol=1e-11, atol=0.0)
        sr.solve()
        emit(case=CASE, phase="cold", scale=sc, run=a, err=rel(u, vel(vr)))
        st2, v2 = stokes(mesh, 0.3 * sc, 1e4, datum=0.11 * sc)
        v2.array[...] = v.array[...]
        st2.solve(zero_init_guess=False)
        a2 = info_of(st2)
        sr2, vr2 = stokes(mesh, 0.3 * sc, 1e4, datum=0.11 * sc, tol=1e-11, atol=0.0)
        sr2.solve()
        emit(case=CASE, phase="warm", scale=sc, run=a2, err=rel(vel(v2), vel(vr2)))
