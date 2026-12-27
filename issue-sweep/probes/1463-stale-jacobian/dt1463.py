"""For H8, via C1: when the viscoelastic step size changes, does the Jacobian get the
new value today, and is that only because of a rebuild?

One VE solver, several steps with a changing dt. Per step: rewires (calls of
_setup_pointwise_functions), effective order, Newton steps, PETSc's
-snes_test_jacobian ratio at the converged state, and the frozen (snapshot)
constants in the manifest with their values.

mode today   : as the library does it
mode norewire: H8's change emulated -- after the first rewire at each order, later
               rewires are skipped (the kernels stay; constants[] still refresh)
usage: dt1463.py <units|nd> <order> <today|norewire> [model]
model = vep (default) | maxwell_exp (if present)
"""
import os, sys, io, re, json, warnings, contextlib, tempfile
import numpy as np, sympy
import underworld3 as uw
from underworld3.utilities._jitextension import _pack_constants

warnings.simplefilter("ignore")
print("uw3:", uw.__file__, flush=True)
UNITS, ORDER, MODE = sys.argv[1] == "units", int(sys.argv[2]), sys.argv[3]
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
Lx = uw.expression("Lx", q(1000, "km"), "width") if UNITS else 1.0


def Q(value, unit):
    return q(value, unit) if UNITS else sympy.Float(value)


# values chosen so that the Maxwell time (eta/G) is comparable to dt: units 1e21/1e10 s = 3.2 kyr
ETA, G = (1e21, 1e10) if UNITS else (1.0, 1.0)
DT0 = 1e3 if UNITS else 0.3          # years / nondimensional
DTS = [1.0, 1.0, 1.0, 2.0, 0.5, 3.0, 3.0, 1.0]   # multiples of DT0, step by step

st = uw.systems.Stokes(m, velocityField=v, pressureField=p)
cm = uw.constitutive_models.ViscoElasticPlasticFlowModel(st.Unknowns, order=ORDER)
cm.Parameters.shear_viscosity_0 = uw.expression("eta", Q(ETA, "Pa*s"), "visc")
cm.Parameters.shear_modulus = uw.expression("G", Q(G, "Pa"), "modulus")
st.constitutive_model = cm
g = uw.expression("g", q(9.81, "m/s**2"), "g") if UNITS else 1.0
rho = uw.expression("rho", Q(3300.0, "kg/m**3"), "rho")
st.bodyforce = sympy.Matrix([[0, -rho * g * sympy.sin(sympy.pi * x / Lx) * sympy.cos(sympy.pi * y / Lx)]])
for w, c in (("Left", (0.0, None)), ("Right", (0.0, None)), ("Bottom", (0.0, 0.0)), ("Top", (0.0, 0.0))):
    st.add_dirichlet_bc(c, w)
st.petsc_use_pressure_nullspace = False
st.tolerance = 1e-7
st.petsc_options["snes_max_it"] = 40
if hasattr(st, "check_pressure_error"):
    st.check_pressure_error = False

cls = type(st)
_orig = cls._setup_pointwise_functions
COUNT = dict(calls=0, skipped=0)
STATE = dict(order_built=None)


def wrapped(self, *a, **k):
    if self is st:
        order = cm.effective_order
        if MODE == "norewire" and STATE["order_built"] == order:
            COUNT["skipped"] += 1
            return None if not hasattr(self, "_h7_last") else self._h7_last
        COUNT["calls"] += 1
        STATE["order_built"] = order
        out = _orig(self, *a, **k)
        self._h7_last = out
        return out
    return _orig(self, *a, **k)


cls._setup_pointwise_functions = wrapped


def frozen():
    vals = _pack_constants(st.constants_manifest)
    out = []
    for i, e in st.constants_manifest:
        name = str(getattr(e, "name", e))
        if name.startswith("("):
            out.append((name[:30], float(vals[i])))
    return out


def fd_test():
    """snes_test_jacobian at the converged state: ratio ||J - Jfd|| / ||J||."""
    from petsc4py import PETSc
    X = st.snes.getSolution().copy()
    J, P, _ = st.snes.getJacobian()
    st.snes.computeJacobian(X, J, P)
    # finite-difference Jacobian by columns of the residual, dense (small mesh)
    n = X.getSize()
    F0 = X.duplicate(); st.snes.computeFunction(X, F0)
    f0 = F0.getArray().copy()
    A = np.asarray(J.copy().convert("dense").getDenseArray()).copy()
    Xa = X.getArray().copy()
    h = 1e-7 * max(1.0, np.abs(Xa).max())
    Fd = np.zeros_like(A)
    Xp = X.duplicate(); Fp = X.duplicate()
    for j in range(n):
        xp = Xa.copy(); xp[j] += h
        Xp.setArray(xp); st.snes.computeFunction(Xp, Fp)
        Fd[:, j] = (Fp.getArray() - f0) / h
    for o in (X, F0, Xp, Fp):
        o.destroy()
    return float(np.linalg.norm(A - Fd) / np.linalg.norm(A))


rows = []
for k, mult in enumerate(DTS):
    dt = Q(DT0 * mult, "year")
    before = dict(COUNT)
    st.solve(timestep=dt, zero_init_guess=(k == 0))
    row = dict(step=k, dt_mult=mult, eff_order=cm.effective_order,
               rewires=COUNT["calls"] - before["calls"], skipped=COUNT["skipped"] - before["skipped"],
               its=st.snes.getIterationNumber(), reason=st.snes.getConvergedReason(),
               fd_rel=fd_test(), dt_slot=float(_pack_constants(st.constants_manifest)[
                   [i for i, e in st.constants_manifest if e is cm.Parameters.dt_elastic][0]])
               if any(e is cm.Parameters.dt_elastic for i, e in st.constants_manifest) else None,
               frozen=frozen())
    rows.append(row)
    print("ROW", json.dumps(row, default=str), flush=True)
print("SUMMARY", json.dumps(dict(units=UNITS, order=ORDER, mode=MODE, rows=rows), default=str), flush=True)
