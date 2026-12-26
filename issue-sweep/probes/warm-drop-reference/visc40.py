"""A warm start after the viscosity rises by f (load fixed) is judged against the old field's residual.
Annulus, no-slip inner wall; outer wall rotated free slip or no slip (standard route).
Error of the warm solve against a tight cold solve; then the proposal, emulated by
tolerance 1e-4*||F(0)||/ref, ref as today's solve measured it."""
import sys, time, numpy as np, sympy, underworld3 as uw
print("uw3:", uw.__file__)
mesh = uw.meshing.Annulus(radiusOuter=1.0, radiusInner=0.5, cellSize=0.1)
x, y = mesh.X; r = sympy.sqrt(x**2 + y**2); th = sympy.atan2(y, x)
for route in ("rotated", "standard"):
    v = uw.discretisation.MeshVariable(f"V{route}", mesh, 2, degree=2)
    p = uw.discretisation.MeshVariable(f"P{route}", mesh, 1, degree=1)
    st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    E = uw.function.expression(rf"E_{{{route}}}", sympy.Float(1.0), "visc"); st.constitutive_model.Parameters.shear_viscosity_0 = E
    st.petsc_use_pressure_nullspace = True
    A = sympy.Integer(1)
    st.bodyforce = A * sympy.Matrix([x / r, y / r]) * sympy.cos(2 * th)
    st.add_dirichlet_bc((0.0, 0.0), "Lower")
    st.add_rotated_freeslip_bc(0.0, "Upper") if route == "rotated" else st.add_dirichlet_bc((0.0, 0.0), "Upper")
    st.tolerance = 1e-10; st.solve(); uref = np.asarray(v.array).ravel().copy()  # tight, load 1
    st.tolerance = 1e-4; st.solve(); U0 = np.asarray(v.array).copy(); P0 = np.asarray(p.array).copy()    # the old field
    def its():
        i = getattr(st, "_rotated_freeslip_info", None) if route == "rotated" else None
        return sum(i["ksp_its"]) if i else st.snes.getLinearSolveIterations()
    def ratio():
        if route == "rotated":
            i = st._rotated_freeslip_info; return i["fnorm_rest"] / i["ref"], i["rnorm0"], i["fnorm_rest"]
        c = st._convergence_reference; return c["F_0"] / c["F_ref"], c["F_x0"], c["F_0"]
    for f in (1.1, 1e2, 1e4):
        out, tol = [], 1e-4
        for k in range(2):
            v.array[...] = U0; p.array[...] = P0; E.sym = sympy.Float(f); st.tolerance = tol
            t0 = time.perf_counter(); st.solve(zero_init_guess=False); dt = time.perf_counter() - t0
            err = np.linalg.norm(np.asarray(v.array).ravel() * f - uref) / np.linalg.norm(uref)
            q, Fx0, F0 = ratio(); out.append(f"err {err:.1e} {dt:5.2f}s Fx0/F0 {Fx0 / F0:.1e}"); tol = 1e-4 * q if k == 0 else tol
        E.sym = sympy.Float(1.0)
        print(f"{route:8s} viscosity x{f:8.3g}: today {out[0]}   proposal {out[1]}", flush=True)
