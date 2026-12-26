"""#1463 reach: change one parameter between solves of one solver; compare against a
fresh solver built at the new value, at the same state.
usage: r1463.py <case> <units|nd>
case = visc | ve_dt | yield | buoy | adjoint
Prints Newton steps after the change, the Jacobian (amat, pmat) difference, the
frozen constants in the manifest, and for adjoint the gradient difference."""
import sys, json, warnings
import numpy as np, sympy
import underworld3 as uw
from underworld3.utilities.rotated_bc import _gather_fields_to_global
from underworld3.utilities._jitextension import _pack_constants

warnings.simplefilter("ignore")
print("uw3:", uw.__file__, flush=True)
CASE, UNITS = sys.argv[1], sys.argv[2] == "units"
q = uw.quantity
if UNITS:
    uw.reset_default_model()
    uw.get_default_model().set_reference_quantities(length=q(1000, "km"), velocity=q(1, "cm/year"),
                                                    viscosity=q(1e21, "Pa*s"), temperature=q(1000, "K"))
L = q(1000, "km") if UNITS else 1.0
m = uw.meshing.UnstructuredSimplexBox(minCoords=(0. * L, 0. * L), maxCoords=(L, L), cellSize=0.15 * L, qdegree=3)
x, y = m.X
v = uw.discretisation.MeshVariable("V", m, 2, degree=2, units="cm/year" if UNITS else None)
p = uw.discretisation.MeshVariable("P", m, 1, degree=1, units="MPa" if UNITS else None)
_K = [0]


def Q(value, unit):
    return q(value, unit) if UNITS else sympy.Float(value)


def ex(name, value, unit):
    _K[0] += 1
    return uw.function.expression(rf"{name}_{{{_K[0]}}}", Q(value, unit), name)


Lx = ex("Lx", 1000, "km") if UNITS else 1.0
# values: (UNITS value, ND value) chosen so the ND model is the same problem
BASE = dict(eta=(1e21, 1.0), rho=(3300.0, 1.0), dt=(1e4, 1.0), G=(1e10, 1.0), tau=(1e6, 0.05))
NEW = dict(visc=("eta", 2.0), ve_dt=("dt", 3.0), yield_=("tau", 0.5), buoy=("rho", 2.0), adjoint=("eta", 2.0))
UNIT = dict(eta="Pa*s", rho="kg/m**3", dt="year", G="Pa", tau="Pa")


def val(k, factor=1.0):
    return BASE[k][0 if UNITS else 1] * factor


def make(factors):
    P = {k: ex(k, val(k, factors.get(k, 1.0)), UNIT[k]) for k in BASE}
    st = uw.systems.Stokes(m, velocityField=v, pressureField=p)
    if CASE == "ve_dt":
        cm = uw.constitutive_models.ViscoElasticPlasticFlowModel(st.Unknowns, order=1)
        cm.Parameters.shear_viscosity_0 = P["eta"]
        cm.Parameters.shear_modulus = P["G"]
        cm.Parameters.dt_elastic = P["dt"]
        st.constitutive_model = cm
    elif CASE == "yield":
        st.constitutive_model = uw.constitutive_models.ViscoPlasticFlowModel
        st.constitutive_model.Parameters.shear_viscosity_0 = P["eta"]
        st.constitutive_model.Parameters.yield_stress = P["tau"]
    else:
        st.constitutive_model = uw.constitutive_models.ViscousFlowModel
        st.constitutive_model.Parameters.shear_viscosity_0 = P["eta"]
    g = ex("g", 9.81, "m/s**2") if UNITS else 1.0
    st.bodyforce = sympy.Matrix([[0, -P["rho"] * g * sympy.sin(sympy.pi * x / Lx) * sympy.cos(sympy.pi * y / Lx)]])
    for w, c in (("Left", (0.0, None)), ("Right", (0.0, None)), ("Bottom", (0.0, 0.0)), ("Top", (0.0, 0.0))):
        st.add_dirichlet_bc(c, w)
    st.petsc_use_pressure_nullspace = False
    st.tolerance = 1e-6
    st.petsc_options["snes_max_it"] = 60
    if hasattr(st, "check_pressure_error"):
        st.check_pressure_error = False
    return st, P


def kw():
    return dict(timestep=Q(val("dt"), "year")) if CASE == "ve_dt" else {}


def dense(M):
    return np.asarray(M.convert("dense").getDenseArray()).copy()


def jac_at(st, X):
    Jm, Pm, _ = st.snes.getJacobian()
    st.snes.computeJacobian(X, Jm, Pm)
    return dense(Jm), (dense(Pm) if Pm.handle != Jm.handle else None)


def frozen(st):
    vals = _pack_constants(st.constants_manifest)
    return [(str(getattr(e, "name", e))[:24], float(vals[i])) for i, e in st.constants_manifest
            if str(getattr(e, "name", "")).startswith("(")]


def prime(st, X):
    """build a solver's operators without solving, and set its state to X"""
    st.petsc_options["snes_max_it"] = 0
    try:
        st.solve(**kw())
    except Exception:
        pass
    Y = _gather_fields_to_global(st)
    Y.array[...] = X.array
    return Y



J = v.sym[0] ** 2 + v.sym[1] ** 2
def num(d):
    return {str(getattr(k, "name", k))[:14]: float(np.asarray(getattr(vv, "magnitude", vv), dtype=float))
            for k, vv in d["parameters"].items()}
out = dict(case="adjoint", units=UNITS)
st, P = make({})
st.petsc_options["snes_max_it"] = 1000
st.solve(zero_init_guess=True)
P["eta"].sym = Q(val("eta", 2.0), UNIT["eta"])
st.solve()
out["old_after_change"] = (st.snes.getIterationNumber(), st.snes.getConvergedReason())
g_old = st.gradient(J, parameters=(P["eta"], P["rho"]))
fresh, P2 = make({"eta": 2.0})
fresh.solve(zero_init_guess=True)
out["fresh"] = (fresh.snes.getIterationNumber(), fresh.snes.getConvergedReason())
out["state_rel_diff"] = float(np.linalg.norm(np.asarray(st.u.array) - np.asarray(fresh.u.array)) / np.linalg.norm(np.asarray(fresh.u.array)))
g_new = fresh.gradient(J, parameters=(P2["eta"], P2["rho"]))
go, gn = num(g_old), num(g_new)
out["grad_old"], out["grad_fresh"] = go, gn
out["grad_rel_diff"] = [abs(a - b) / max(abs(b), 1e-300) for a, b in zip(go.values(), gn.values())]
jo = float(np.asarray(getattr(g_old["J"], "magnitude", g_old["J"]))); jn = float(np.asarray(getattr(g_new["J"], "magnitude", g_new["J"])))
out["J_rel_diff"] = abs(jo - jn) / abs(jn)
print("RESULT", json.dumps(out, default=str), flush=True)
