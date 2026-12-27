"""#1463: a constant viscosity changed between solves of one Stokes solver.
No reference quantities. For each route: Newton steps of the solve after the change,
and the stale part of the Jacobian (amat and pmat separately) against a fresh solver
on the same fields at the same state.
usage: j1463.py <route>   route = standard | lu | rotated | mg"""
import sys, json, warnings
import numpy as np, sympy
import underworld3 as uw
import os as _os, sys as _sys
if _os.environ.get("H7_PLUG"):
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "plug")); __import__(_os.environ["H7_PLUG"]); print("H7 plugin", _os.environ["H7_PLUG"], flush=True)
from underworld3.utilities import _jitextension as J
from underworld3.utilities.rotated_bc import _gather_fields_to_global

warnings.simplefilter("ignore")
print("uw3:", uw.__file__, flush=True)
ROUTE = sys.argv[1]
UNITS = len(sys.argv) > 2 and sys.argv[2] == "units"
q = uw.quantity
if UNITS:
    uw.reset_default_model()
    uw.get_default_model().set_reference_quantities(length=q(1000, "km"), velocity=q(1, "cm/year"),
                                                    viscosity=q(1e21, "Pa*s"), temperature=q(1000, "K"))
SRC = []
_agree = J._agree_source_across_ranks
def _log(*a, **k):
    out = _agree(*a, **k)
    SRC.append(out[1])
    return out
J._agree_source_across_ranks = _log

L = q(1000, "km") if UNITS else 1.0
if ROUTE == "rotated":
    m = uw.meshing.Annulus(radiusOuter=1.0 * L, radiusInner=0.5 * L, cellSize=0.15 * L, qdegree=3)
elif ROUTE == "mg":
    m = uw.meshing.UnstructuredSimplexBox(minCoords=(0. * L, 0. * L), maxCoords=(L, L), cellSize=0.25 * L, refinement=2, qdegree=3)
else:
    m = uw.meshing.UnstructuredSimplexBox(minCoords=(0. * L, 0. * L), maxCoords=(L, L), cellSize=0.15 * L, qdegree=3)
Lx = uw.function.expression("L_h7", L, "length") if UNITS else 1.0
RG = (uw.function.expression("rho_h7", q(3300, "kg/m**3"), "rho") * uw.function.expression("g_h7", q(9.81, "m/s**2"), "g")) if UNITS else 1.0
x, y = m.X
v = uw.discretisation.MeshVariable("V", m, 2, degree=2, units="cm/year" if UNITS else None)
p = uw.discretisation.MeshVariable("P", m, 1, degree=1, units="MPa" if UNITS else None)


def make(eta_value, tag):
    eta = uw.function.expression(rf"\eta_{{{tag}}}", q(eta_value * 1e21, "Pa*s") if UNITS else sympy.Float(eta_value), "viscosity")
    st = uw.systems.Stokes(m, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = eta
    if ROUTE == "rotated":
        r = sympy.sqrt(x**2 + y**2)
        st.bodyforce = RG * sympy.Matrix([x / r, y / r]) * sympy.cos(2 * sympy.atan2(y, x))
        st.add_dirichlet_bc((0.0, 0.0), "Lower")
        st.add_rotated_freeslip_bc(0.0, "Upper")
    else:
        st.bodyforce = sympy.Matrix([[0, -RG * sympy.sin(sympy.pi * x / Lx) * sympy.cos(sympy.pi * y / Lx)]])
        for w, c in (("Left", (0.0, None)), ("Right", (0.0, None)), ("Bottom", (None, 0.0)), ("Top", (None, 0.0))):
            st.add_dirichlet_bc(c, w)
    st.petsc_use_pressure_nullspace = True
    st.tolerance = 1e-8
    if ROUTE == "lu":
        st.petsc_options["pc_type"] = "lu"
        st.petsc_options["pc_factor_mat_solver_type"] = "mumps"
        st.petsc_options.delValue("pc_fieldsplit_type") if "pc_fieldsplit_type" in st.petsc_options.getAll() else None
    if hasattr(st, "check_pressure_error"):
        st.check_pressure_error = False
    return st, eta


def dense(M):
    C = M.copy(); A = np.asarray(C.convert("dense").getDenseArray()).copy(); C.destroy(); return A


def jac_at(st, X):
    Jm, Pm, _ = st.snes.getJacobian()
    st.snes.computeJacobian(X, Jm, Pm)
    a = dense(Jm)
    pmat = dense(Pm) if Pm.handle != Jm.handle else None
    return a, pmat


def run():
    st, eta = make(1.0, "a")
    st.solve(zero_init_guess=True)
    out = dict(route=ROUTE, first=dict(its=st.snes.getIterationNumber(), reason=st.snes.getConvergedReason()))
    eta.sym = q(2e21, "Pa*s") if UNITS else sympy.Float(2.0)
    st.solve()
    out["after_change"] = dict(its=st.snes.getIterationNumber(), reason=st.snes.getConvergedReason(),
                               lin=st.snes.getLinearSolveIterations())
    st.solve()
    out["again"] = dict(its=st.snes.getIterationNumber(), reason=st.snes.getConvergedReason())
    # Jacobians at one state: the old solver (eta changed to 2) against a fresh one at 2
    X = _gather_fields_to_global(st)
    st._update_constants()
    a_old, p_old = jac_at(st, X)
    n_src = len(SRC)
    fresh, _ = make(2.0, "b")
    fresh.petsc_options["snes_max_it"] = 0
    try:
        fresh.solve()
    except Exception:
        pass
    X2 = _gather_fields_to_global(fresh)
    X2.array[...] = X.array
    a_new, p_new = jac_at(fresh, X2)
    nrm = np.linalg.norm(a_new)
    out["amat_rel_diff"] = float(np.linalg.norm(a_old - a_new) / nrm) if a_old.shape == a_new.shape else f"shape {a_old.shape} {a_new.shape}"
    if p_old is not None and p_new is not None:
        out["pmat_rel_diff"] = float(np.linalg.norm(p_old - p_new) / np.linalg.norm(p_new))
    out["pmat_separate"] = p_old is not None
    # is the old Jacobian the eta=1 one? compare with a fresh solver at 1
    one, _ = make(1.0, "c")
    one.petsc_options["snes_max_it"] = 0
    try:
        one.solve()
    except Exception:
        pass
    X3 = _gather_fields_to_global(one); X3.array[...] = X.array
    a_one, _ = jac_at(one, X3)
    out["amat_old_vs_eta1"] = float(np.linalg.norm(a_old - a_one) / np.linalg.norm(a_one))
    # residual at the same state
    F1 = X.duplicate(); st.snes.computeFunction(X, F1)
    F2 = X2.duplicate(); fresh.snes.computeFunction(X2, F2)
    out["residual_rel_diff"] = float(np.linalg.norm(F1.array - F2.array) / max(np.linalg.norm(F2.array), 1e-300))
    # the compiled sources: are the Jacobian functions reading constants[]?
    src = "\n".join(SRC[:n_src])
    import re
    fns = re.split(r"\n(?=void )", src)
    jac = [f for f in fns if "petsc_g" in f[:200] or "_g0" in f[:200] or "_g1" in f[:200] or "_g3" in f[:200]]
    res = [f for f in fns if "_f0" in f[:200] or "_f1" in f[:200]]
    out["src_fns"] = len(fns)
    out["jac_fns_reading_constants"] = sum("constants[" in f for f in jac), len(jac)
    out["res_fns_reading_constants"] = sum("constants[" in f for f in res), len(res)
    out["solver_state"] = {k: getattr(st, k, None) for k in ("is_setup", "_rebuild_after_mesh_update")
                           if not callable(getattr(st, k, None))}
    print("RESULT", json.dumps(out, default=str), flush=True)
    return src


src = run()
open(f"j1463_{ROUTE}_{'units' if UNITS else 'nd'}_src.c", "w").write(src)
