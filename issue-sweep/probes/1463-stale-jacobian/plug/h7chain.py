"""pytest plugin / import: emulate the follow-up to #1465 for #1463. An operand
counts as a held named quantity when a chain of named expressions ends in a
quantity (a constitutive Parameter wraps the user's expression one level down)."""
from underworld3.function import expressions as E
from underworld3.function.quantities import UWQuantity
def _held(x):
    seen = 0
    while isinstance(x, E.UWexpression) and seen < 64:
        if isinstance(x, E._NamedProduct) or isinstance(x._sym, UWQuantity):
            return True
        x = x._sym
        seen += 1
    return False
E._a_held_named_quantity = _held


def _leaf(x):
    """The held value at the end of a chain of named expressions."""
    seen = 0
    while isinstance(x, E.UWexpression) and not isinstance(x, E._NamedProduct) and seen < 64:
        nxt = x._sym
        if not isinstance(nxt, E.UWexpression):
            return nxt
        x = nxt
        seen += 1
    return x


def _held_values(self):
    method, a, b = self._recipe
    held = []
    for operand in (a, b):
        if isinstance(operand, E._NamedProduct) and operand._recipe is not None:
            held.extend(operand._held_values())
        elif isinstance(operand, E.UWexpression):
            leaf = _leaf(operand)
            if isinstance(leaf, E._NamedProduct) and leaf._recipe is not None:
                held.extend(leaf._held_values())
            else:
                held.append(leaf)
    return held


E._NamedProduct._held_values = _held_values
