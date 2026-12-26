"""A warm start after the load drops by d is judged against the old field's residual.
Annulus, no-slip inner wall; outer wall rotated free slip or no slip (standard route).
Error of the warm solve against a tight cold solve; then the proposal, emulated by
tolerance 1e-4/d (the target rtol*||F(0)|| of the present load; 1e-9 for a zero load)."""
import sys, time, numpy as np, sympy, underworld3 as uw
print("uw3:", uw.__file__)
mesh = uw.meshing.Annulus(radiusOuter=1.0, radiusInner=0.5, cellSize=0.1)
x, y = mesh.X; r = sympy.sqrt(x**2 + y**2); th = sympy.atan2(y, x)
for route in ("rotated", "standard"):
    v = uw.discretisation.MeshVariable(f"V{route}", mesh, 2, degree=2)
    p = uw.discretisation.MeshVariable(f"P{route}", mesh, 1, degree=1)
    st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = 1.0
    st.petsc_use_pressure_nullspace = True
    A = uw.function.expression(rf"A_{{{route}}}", sympy.Float(1.0), "load")
    st.bodyforce = A * sympy.Matrix([x / r, y / r]) * sympy.cos(2 * th)
    st.add_dirichlet_bc((0.0, 0.0), "Lower")
    st.add_rotated_freeslip_bc(0.0, "Upper") if route == "rotated" else st.add_dirichlet_bc((0.0, 0.0), "Upper")
    st.tolerance = 1e-10; st.solve(); uref = np.asarray(v.array).ravel().copy()  # tight, load 1
    st.tolerance = 1e-4; st.solve(); U0 = np.asarray(v.array).copy(); P0 = np.asarray(p.array).copy()    # the old field
    def its():
        i = getattr(st, "_rotated_freeslip_info", None) if route == "rotated" else None
        return sum(i["ksp_its"]) if i else st.snes.getLinearSolveIterations()
    for d in (1 / 1.1, 10.0, 1e2, 1e3, 1e4, np.inf):
        out = []
        for tol in (1e-4, 1e-9 if np.isinf(d) else 1e-4 / max(d, 1.0)):
            v.array[...] = U0; p.array[...] = P0
            A.sym = sympy.Float(0.0 if np.isinf(d) else 1.0 / d); st.tolerance = tol
            t0 = time.perf_counter(); st.solve(zero_init_guess=False); dt = time.perf_counter() - t0
            u = np.asarray(v.array).ravel()
            err = np.linalg.norm(u) / np.linalg.norm(uref) if np.isinf(d) else np.linalg.norm(u * d - uref) / np.linalg.norm(uref)
            out.append(f"err {err:.1e} ksp {its():3d} {dt:5.2f}s")
        print(f"{route:8s} drop {d:8.3g}: today {out[0]}   proposal {out[1]}", flush=True)
