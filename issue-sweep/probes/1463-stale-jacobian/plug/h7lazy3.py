"""pytest plugin: emulate the #1463 fix, form 3.
scalar (op) UWexpression -> plain lazy SymPy expression (as h7lazy);
UWQuantity (op) UWexpression -> keep today's named UWexpression result (units,
.to_base_units, name), but make its .sym the lazy product, so its value
follows the operand."""
import sympy
from underworld3.function import expressions as E
from underworld3.function import quantities as Qm
X, Qt, S = E.UWexpression, Qm.UWQuantity, sympy.Symbol
_n = [0]
def wrapq(qv):
    _n[0] += 1
    return X(f"q_{{{_n[0]}}}", qv, "wrapped quantity (#1463 emulation)", _unique_name_generation=True)
def lazy(a, b, op):
    a = wrapq(a) if isinstance(a, Qt) else a
    b = wrapq(b) if isinstance(b, Qt) else b
    return (S.__mul__ if op == "mul" else S.__truediv__)(a, b) if isinstance(a, S) else \
        (S.__rmul__ if op == "mul" else S.__rtruediv__)(b, a)
def keep(out, a, b, op):
    if isinstance(out, X):
        out._sym = lazy(a, b, op)
        return out
    return lazy(a, b, op)
o = {k: getattr(X, k) for k in ("__mul__", "__rmul__", "__truediv__", "__rtruediv__")}
qo = {k: getattr(Qt, k) for k in ("__mul__", "__rmul__", "__truediv__", "__rtruediv__")}
sc = (int, float)
def xm(s, b):
    if isinstance(b, sc): return lazy(s, b, "mul")
    if isinstance(b, Qt): return keep(o["__mul__"](s, b), s, b, "mul")
    return o["__mul__"](s, b)
def xrm(s, a):
    if isinstance(a, sc): return lazy(a, s, "mul")
    if isinstance(a, Qt): return keep(o["__rmul__"](s, a), a, s, "mul")
    return o["__rmul__"](s, a)
def xd(s, b):
    if isinstance(b, sc): return lazy(s, b, "div")
    if isinstance(b, Qt): return keep(o["__truediv__"](s, b), s, b, "div")
    return o["__truediv__"](s, b)
def xrd(s, a):
    if isinstance(a, sc): return lazy(a, s, "div")
    if isinstance(a, Qt): return keep(o["__rtruediv__"](s, a), a, s, "div")
    return o["__rtruediv__"](s, a)
X.__mul__, X.__rmul__, X.__truediv__, X.__rtruediv__ = xm, xrm, xd, xrd
Qt.__mul__ = lambda s, b: keep(qo["__mul__"](s, b), s, b, "mul") if isinstance(b, X) else qo["__mul__"](s, b)
Qt.__rmul__ = lambda s, a: keep(qo["__rmul__"](s, a), a, s, "mul") if isinstance(a, X) else qo["__rmul__"](s, a)
Qt.__truediv__ = lambda s, b: keep(qo["__truediv__"](s, b), s, b, "div") if isinstance(b, X) else qo["__truediv__"](s, b)
Qt.__rtruediv__ = lambda s, a: keep(qo["__rtruediv__"](s, a), a, s, "div") if isinstance(a, X) else qo["__rtruediv__"](s, a)
# units of a wrapped lazy product: derive from the expression tree
from underworld3.units import get_units as _gu
def _units(self):
    u = getattr(self._sym, "units", None)
    if u is None and isinstance(self._sym, sympy.Basic) and not isinstance(self._sym, sympy.Number):
        u = _gu(self._sym)
        if isinstance(u, str):
            from underworld3.scaling import units as ureg
            u = ureg(u).units
    return u
X.units = property(_units)
