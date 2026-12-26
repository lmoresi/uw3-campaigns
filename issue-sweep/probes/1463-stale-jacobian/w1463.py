"""#1463: workarounds, and an emulation of the proposed fix (no library change).
Units model, viscosity 1e21 -> 2e21 -> 3e21 between solves of one Stokes solver.
usage: w1463.py <mode>
mode = none | reassign | is_setup | rewire | lazy_patch | wrapped_patch"""
import sys, json, warnings
import numpy as np, sympy
import underworld3 as uw
from underworld3.function import expressions as E
from underworld3.utilities.rotated_bc import _gather_fields_to_global
from underworld3.utilities._jitextension import _pack_constants

warnings.simplefilter("ignore")
print("uw3:", uw.__file__, flush=True)
MODE = sys.argv[1]
q = uw.quantity

if MODE == "lazy_patch":           # scalar * expression stays a lazy SymPy product
    _rmul, _mul, _rdiv = E.UWexpression.__rmul__, E.UWexpression.__mul__, E.UWexpression.__rtruediv__
    def rmul(self, other):
        if isinstance(other, (int, float)):
            return sympy.Symbol.__rmul__(self, other)
        return _rmul(self, other)
    def mul(self, other):
        if isinstance(other, (int, float)):
            return sympy.Symbol.__mul__(self, other)
        return _mul(self, other)
    def rdiv(self, other):
        if isinstance(other, (int, float)):
            return sympy.Symbol.__rtruediv__(self, other)
        return _rdiv(self, other)
    E.UWexpression.__rmul__, E.UWexpression.__mul__, E.UWexpression.__rtruediv__ = rmul, mul, rdiv
elif MODE == "wrapped_patch":      # keep a named expression with units, but holding the product
    _rmul, _mul, _rdiv = E.UWexpression.__rmul__, E.UWexpression.__mul__, E.UWexpression.__rtruediv__
    def wrap(self, other, op, name):
        out = op(self, other)
        if isinstance(out, E.UWexpression) and out is not self and isinstance(other, (int, float)):
            lazy = {"rmul": sympy.Symbol.__rmul__, "mul": sympy.Symbol.__mul__, "rdiv": sympy.Symbol.__rtruediv__}[name](self, other)
            out._sym = lazy                 # the value follows the operand
        return out
    E.UWexpression.__rmul__ = lambda s, o: wrap(s, o, _rmul, "rmul")
    E.UWexpression.__mul__ = lambda s, o: wrap(s, o, _mul, "mul")
    E.UWexpression.__rtruediv__ = lambda s, o: wrap(s, o, _rdiv, "rdiv")

uw.reset_default_model()
uw.get_default_model().set_reference_quantities(length=q(1000, "km"), velocity=q(1, "cm/year"),
                                                viscosity=q(1e21, "Pa*s"), temperature=q(1000, "K"))
L = q(1000, "km")
m = uw.meshing.UnstructuredSimplexBox(minCoords=(0. * L, 0. * L), maxCoords=(L, L), cellSize=0.15 * L, qdegree=3)
x, y = m.X
v = uw.discretisation.MeshVariable("V", m, 2, degree=2, units="cm/year")
p = uw.discretisation.MeshVariable("P", m, 1, degree=1, units="MPa")
Lx = uw.function.expression("Lx", L, "length")
_K = [0]


def make(F):
    _K[0] += 1
    eta = uw.function.expression(rf"\eta_{{{_K[0]}}}", q(F * 1e21, "Pa*s"), "viscosity")
    st = uw.systems.Stokes(m, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = eta
    rho = uw.function.expression(rf"\rho_{{{_K[0]}}}", q(3300, "kg/m**3"), "rho")
    g = uw.function.expression(rf"g_{{{_K[0]}}}", q(9.81, "m/s**2"), "g")
    st.bodyforce = sympy.Matrix([[0, -rho * g * sympy.sin(sympy.pi * x / Lx) * sympy.cos(sympy.pi * y / Lx)]])
    for w, c in (("Left", (0.0, None)), ("Right", (0.0, None)), ("Bottom", (0.0, 0.0)), ("Top", (0.0, 0.0))):
        st.add_dirichlet_bc(c, w)
    st.petsc_use_pressure_nullspace = False
    st.tolerance = 1e-6
    st.petsc_options["snes_max_it"] = 60
    return st, eta


def dense(M):
    C = M.copy(); A = np.asarray(C.convert("dense").getDenseArray()).copy(); C.destroy(); return A


def jac_at(st, X):
    Jm, Pm, _ = st.snes.getJacobian()
    st.snes.computeJacobian(X, Jm, Pm)
    return dense(Jm), dense(Pm)


st, eta = make(1.0)
st.solve(zero_init_guess=True)
rows = [dict(F=1, its=st.snes.getIterationNumber(), reason=st.snes.getConvergedReason())]
for F in (2.0, 3.0):
    if MODE == "reassign":
        new = uw.function.expression(rf"\eta_{{r{F:g}}}", q(F * 1e21, "Pa*s"), "viscosity")
        st.constitutive_model.Parameters.shear_viscosity_0 = new
        eta = new
    else:
        eta.sym = q(F * 1e21, "Pa*s")
    if MODE == "reassign_same":
        st.constitutive_model.Parameters.shear_viscosity_0 = eta
    if MODE == "is_setup":
        st.is_setup = False
    elif MODE == "rewire":
        st._needs_function_rewire = True
    st.solve()
    X = _gather_fields_to_global(st)
    a_old, p_old = jac_at(st, X)
    vals = _pack_constants(st.constants_manifest)
    frozen = [(str(e.name)[:16], float(vals[i])) for i, e in st.constants_manifest if str(getattr(e, "name", "")).startswith("(")]
    fresh, _ = make(F)
    fresh.solve(zero_init_guess=True)
    Y = _gather_fields_to_global(fresh)
    sdiff = float(np.linalg.norm(X.array - Y.array) / np.linalg.norm(Y.array))
    Y.array[...] = X.array
    a_new, p_new = jac_at(fresh, Y)
    rows.append(dict(F=F, its=st.snes.getIterationNumber(), reason=st.snes.getConvergedReason(),
                     state_vs_fresh=sdiff, fresh_its=fresh.snes.getIterationNumber(),
                     amat=float(np.linalg.norm(a_old - a_new) / np.linalg.norm(a_new)),
                     pmat=float(np.linalg.norm(p_old - p_new) / np.linalg.norm(p_new)), frozen=frozen))
print("RESULT", json.dumps(dict(mode=MODE, rows=rows)), flush=True)
