"""pytest plugin: emulate the wider #1463 fix. scalar (op) UWexpression and
UWQuantity (op) UWexpression stay lazy SymPy expressions that reference the
expression; a quantity operand is wrapped as its own named constant."""
import sympy
from underworld3.function import expressions as E
from underworld3.function import quantities as Qm
X, Qt = E.UWexpression, Qm.UWQuantity
_n = [0]
def wrapq(qv):
    _n[0] += 1
    return X(f"q_{{{_n[0]}}}", qv, "wrapped quantity (#1463 emulation)", _unique_name_generation=True)
S = sympy.Symbol
def lazy(a, b, op):
    a = wrapq(a) if isinstance(a, Qt) else a
    b = wrapq(b) if isinstance(b, Qt) else b
    return {"mul": S.__mul__, "div": S.__truediv__}[op](a, b) if isinstance(a, S) else \
        {"mul": S.__rmul__, "div": S.__rtruediv__}[op](b, a)
o = {k: getattr(X, k) for k in ("__mul__", "__rmul__", "__truediv__", "__rtruediv__")}
num = (int, float, Qt)
X.__mul__ = lambda s, b: lazy(s, b, "mul") if isinstance(b, num) else o["__mul__"](s, b)
X.__rmul__ = lambda s, a: lazy(a, s, "mul") if isinstance(a, num) else o["__rmul__"](s, a)
X.__truediv__ = lambda s, b: lazy(s, b, "div") if isinstance(b, num) else o["__truediv__"](s, b)
X.__rtruediv__ = lambda s, a: lazy(a, s, "div") if isinstance(a, num) else o["__rtruediv__"](s, a)
qo = {k: getattr(Qt, k) for k in ("__mul__", "__rmul__", "__truediv__", "__rtruediv__") if hasattr(Qt, k)}
Qt.__mul__ = lambda s, b: lazy(s, b, "mul") if isinstance(b, X) else qo["__mul__"](s, b)
Qt.__rmul__ = lambda s, a: lazy(a, s, "mul") if isinstance(a, X) else qo["__rmul__"](s, a)
Qt.__truediv__ = lambda s, b: lazy(s, b, "div") if isinstance(b, X) else qo["__truediv__"](s, b)
Qt.__rtruediv__ = lambda s, a: lazy(a, s, "div") if isinstance(a, X) else qo["__rtruediv__"](s, a)
