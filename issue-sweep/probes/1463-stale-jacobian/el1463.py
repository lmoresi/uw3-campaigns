"""Elastic shear change: 2 Newton steps vs 1. Stale Jacobian, or the warm start?"""
import sys, warnings, numpy as np
sys.path.insert(0, "../../wt-h7-b90/tests")
import underworld3 as uw
warnings.simplefilter("ignore")
print("uw3:", uw.__file__, flush=True)
import test_1463_named_chain_follows_reassignment as T
from underworld3.utilities.rotated_bc import _gather_fields_to_global
units = sys.argv[1] == "units"; law = sys.argv[2]; form = sys.argv[3]
q = uw.quantity
uw.reset_default_model(); uw.use_nondimensional_scaling(False)
mesh, s, mu, K = T._block(units, form, law, T._MU, T._K)
s.solve()
r0 = s.snes.getIterationNumber()
mu.sym = q(3 * T._MU, "Pa") if units else 3 * T._MU
s.petsc_options["snes_monitor"] = None
s.petsc_options["ksp_converged_reason"] = None
import os
if os.environ.get("H7_NOREUSE"): s.petsc_options["pc_gamg_reuse_interpolation"] = False
s.solve()
print("old solver after change: steps", s.snes.getIterationNumber(), "reason", s.snes.getConvergedReason(), flush=True)
X = _gather_fields_to_global(s)
J, P, _ = s.snes.getJacobian(); s.snes.computeJacobian(X, J, P); A_old = T._dense(J)
_, f, _, _ = T._block(units, form, law, mesh=mesh, mu_value=3 * T._MU, K_value=T._K)
f.petsc_options["snes_monitor"] = None
f.solve()
print("fresh: steps", f.snes.getIterationNumber(), flush=True)
Y = _gather_fields_to_global(f); Y.array[...] = X.array
J2, P2, _ = f.snes.getJacobian(); f.snes.computeJacobian(Y, J2, P2); A_new = T._dense(J2)
P_old = T._dense(P); P_new = T._dense(P2)
print("pmat is amat (old, fresh):", P.handle == J.handle, P2.handle == J2.handle, "| pmat old vs fresh rel:", np.linalg.norm(P_old - P_new) / np.linalg.norm(P_new), flush=True)
k = s.snes.getKSP(); pc = k.getPC()
print("ksp", k.getType(), "pc", pc.getType(), "rtol", k.getTolerances()[0], flush=True)
try: print("pc reuse:", pc.getReusePreconditioner(), "| options:", {k_: v for k_, v in __import__("petsc4py").PETSc.Options().getAll().items() if "gamg" in k_ or "reuse" in k_ or "pc_type" in k_}, flush=True)
except Exception as e: print("pc reuse: n/a", e)
print("options with lag/reuse:", {k_: v for k_, v in s.petsc_options.getAll().items() if any(w in k_ for w in ("lag", "reuse", "near", "gamg", "pc_type", "ksp_type", "rtol"))} if hasattr(s.petsc_options, "getAll") else None, flush=True)
print("amat old vs fresh rel:", np.linalg.norm(A_old - A_new) / np.linalg.norm(A_new), flush=True)
# fresh solver warm-started from a neighbouring answer: the same 2 steps?
_, g, _, _ = T._block(units, form, law, mesh=mesh, mu_value=T._MU, K_value=T._K)
g.solve()
_, h, _, _ = T._block(units, form, law, mesh=mesh, mu_value=3 * T._MU, K_value=T._K)
h.u.array[...] = g.u.array
h.petsc_options["snes_monitor"] = None
try:
    h.solve(zero_init_guess=False)
except TypeError:
    h.solve()
print("fresh solver warm-started from the old answer: steps", h.snes.getIterationNumber(), flush=True)
