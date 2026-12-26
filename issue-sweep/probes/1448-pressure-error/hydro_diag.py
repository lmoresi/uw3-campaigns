import sys, json, numpy as np, sympy, warnings
sys.argv = ["acc1448.py", "hydro"]
src = open("acc1448.py").read()
src = src[:src.index("if CFG == \"cost\":")]
exec(src)
from underworld3.utilities import pressure_error as PE
mesh = mesh_for("hydro")
sr, vr, pr, ns = build(mesh, "hydro", 1e2, True); sr.solve(zero_init_guess=True)
pref = np.asarray(pr.array).ravel().copy()
depth = PE._depth_coordinate(mesh, np.asarray(pr.coords_nd).reshape(-1, 2))
q = pref - pref.mean(); dyn_ref = PE._depth_profile_removed(q, depth)
print("ref: total", np.linalg.norm(q), "dynamic", np.linalg.norm(dyn_ref))
for tol in (1e-3, 1e-4, 1e-5, 1e-6, 1e-7):
    st, v, p, _ = build(mesh, "hydro", 1e2, False); st.tolerance = tol
    with warnings.catch_warnings():
        warnings.simplefilter("ignore"); st.solve(zero_init_guess=True)
    pv = np.asarray(p.array).ravel(); e = (pv - pref); e -= e.mean()
    qd = PE._depth_profile_removed(pv - pv.mean(), depth)
    print(json.dumps(dict(tol=tol, ksp_its=st.snes.getKSP().getIterationNumber(), reason=st.snes.getConvergedReason(),
        e_total=float(np.linalg.norm(e)), e_dyn_part=float(np.linalg.norm(PE._depth_profile_removed(e, depth))),
        own_dynamic=float(np.linalg.norm(qd)), est=st.pressure_error_estimate,
        target=st._convergence_reference.get("target") if getattr(st, "_convergence_reference", None) else None,
        F0=st._convergence_reference.get("F_0") if getattr(st, "_convergence_reference", None) else None)), flush=True)
