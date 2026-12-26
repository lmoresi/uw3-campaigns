"""pytest plugin: mutants of a1214b72's three new pieces (H7_MUT selects one)."""
import os, sympy
from underworld3.utilities import pressure_error as pe
M = os.environ.get("H7_MUT", "")
if M == "no_tangent":            # the skip reads K only
    _h = pe._holds_a_gradient
    pe._holds_a_gradient = lambda e: False if isinstance(e, sympy.MatrixBase) else _h(e)
elif M == "missing_tangent_estimates":   # a missing tangent counts as no gradient
    _h = pe._holds_a_gradient
    pe._holds_a_gradient = lambda e: False if e is None else _h(e)
elif M == "reuse_always":         # reuse F whenever newtonls converged, solution moved or not
    _r = pe._residual_of_the_solve
    def r(solver, X):
        snes = solver.snes
        if snes.getType() != "newtonls" or snes.getConvergedReason() <= 0:
            return None
        return snes.getFunction()[0]
    pe._residual_of_the_solve = r
elif M == "reuse_any_type":       # reuse even after ksponly
    def r(solver, X):
        F = solver.snes.getFunction()[0]
        sol = solver.snes.getSolution()
        return F if (sol is not None and sol.equal(X)) else None
    pe._residual_of_the_solve = r
elif M == "mass_never_rebuilt":   # the cache key ignores every change
    pe._mesh_state = lambda solver: 0
elif M == "mass_key_topology_only":
    pe._mesh_state = lambda solver: solver.mesh._topology_version
