"""#1463 reach: change one parameter between solves of one solver; compare against a
fresh solver built at the new value, at the same state.
usage: r1463.py <case> <units|nd>
case = visc | ve_dt | yield | buoy | adjoint
Prints Newton steps after the change, the Jacobian (amat, pmat) difference, the
frozen constants in the manifest, and for adjoint the gradient difference."""
import sys, json, warnings
import numpy as np, sympy
import underworld3 as uw
import os as _os, sys as _sys
if _os.environ.get("H7_PLUG"):
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "plug")); __import__(_os.environ["H7_PLUG"]); print("H7 plugin", _os.environ["H7_PLUG"], flush=True)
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



import re, io, os
def test_jac(st, tag, **k):
    fn = f"tj1463_{CASE}_{'u' if UNITS else 'n'}_{tag}.txt"
    st.petsc_options["snes_test_jacobian"] = None
    st.petsc_options["snes_test_jacobian_view"] = None
    st.petsc_options["snes_max_it"] = 1
    st.petsc_options["snes_monitor"] = None
    import sys as _s
    st.solve(**k)
    return fn
key = {"visc": "eta", "ve_dt": "dt", "yield": "tau", "buoy": "rho"}[CASE]
factor = {"visc": 2.0, "ve_dt": 3.0, "yield": 0.5, "buoy": 2.0}[CASE]
st, P = make({})
st.solve(zero_init_guess=True, **kw())
print("PHASE cold-done", flush=True)
P[key].sym = Q(val(key, factor), UNIT[key])
print("PHASE test-after-change", flush=True)
test_jac(st, "after", **kw())
print("PHASE fresh-cold-test", flush=True)
fresh, _ = make({key: factor})
test_jac(fresh, "fresh", zero_init_guess=True, **kw())
