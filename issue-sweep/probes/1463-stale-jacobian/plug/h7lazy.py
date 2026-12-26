"""pytest plugin: emulate the #1463 fix (scalar * UWexpression stays a lazy product)."""
import sympy
from underworld3.function import expressions as E
_rmul, _mul, _rdiv = E.UWexpression.__rmul__, E.UWexpression.__mul__, E.UWexpression.__rtruediv__
def rmul(self, other):
    return sympy.Symbol.__rmul__(self, other) if isinstance(other, (int, float)) else _rmul(self, other)
def mul(self, other):
    return sympy.Symbol.__mul__(self, other) if isinstance(other, (int, float)) else _mul(self, other)
def rdiv(self, other):
    return sympy.Symbol.__rtruediv__(self, other) if isinstance(other, (int, float)) else _rdiv(self, other)
E.UWexpression.__rmul__, E.UWexpression.__mul__, E.UWexpression.__rtruediv__ = rmul, mul, rdiv
