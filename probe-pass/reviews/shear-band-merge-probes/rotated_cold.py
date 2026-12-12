"""H1 cold-start Picard on the rotated loop: anything np-dependent?
Annulus (0.5..1, cellSize 0.125), rotated free slip on both walls, a cos(3 theta) radial
body force, visco-plastic (vp) or Drucker-Prager (vp_dp) as in test_1018. Cold solve
(zero_init_guess) with picard left to its default (the automatic cold-start step) and
with picard=2. Prints, per case: SNES iterations, linear iterations, reason, the Picard
records, and the L2 norms of u and p over the domain to 12 significant digits.
argv: kind (vp | vp_dp)   rtol (e.g. 1e-6 or 1e-10)"""
import sys
import numpy as np
import sympy
import underworld3 as uw

kind, rtol = sys.argv[1], float(sys.argv[2])


def case(picard):
    uw.reset_default_model()
    mesh = uw.meshing.Annulus(radiusOuter=1.0, radiusInner=0.5, cellSize=0.125, qdegree=3)
    v = uw.discretisation.MeshVariable("U", mesh, 2, degree=2)
    p = uw.discretisation.MeshVariable("P", mesh, 1, degree=1, continuous=True)
    s = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
    s.constitutive_model = uw.constitutive_models.ViscoPlasticFlowModel
    cm = s.constitutive_model
    cm.Parameters.shear_viscosity_0 = 1.0
    if kind == "vp":
        cm.Parameters.yield_stress = 0.2
    else:
        cm.Parameters.yield_stress = 0.2 + 0.3 * s.p.sym[0]
        cm.Parameters.yield_stress_min = 0.02
    cm.Parameters.strainrate_inv_II_min = 1.0e-6
    x, y = mesh.X
    r = sympy.sqrt(x**2 + y**2)
    s.bodyforce = sympy.Matrix([[x / r, y / r]]) * sympy.cos(3 * sympy.atan2(y, x))
    for wall in ("Upper", "Lower"):
        s.add_rotated_freeslip_bc(0, wall)
    s.petsc_options["snes_rtol"] = rtol
    kw = {} if picard is None else {"picard": picard}
    s.solve(zero_init_guess=True, **kw)
    un = float(np.sqrt(uw.maths.Integral(mesh, v.sym.dot(v.sym)).evaluate()))
    area = float(uw.maths.Integral(mesh, 1.0).evaluate())
    pm = float(uw.maths.Integral(mesh, p.sym[0]).evaluate()) / area
    pn = float(np.sqrt(uw.maths.Integral(mesh, (p.sym[0] - pm) ** 2).evaluate()))   # p up to a constant
    info = getattr(s, "_rotated_freeslip_info", None) or {}
    rec = dict(its=info.get("nonlinear_iterations"), ksp=info.get("linear_iterations", int(s.snes.getLinearSolveIterations())),
               reason=info.get("converged"), switch=info.get("continuation_switch_iteration"),
               picard_steps=info.get("picard_steps"),
               picard_stages=getattr(s, "_picard_stages", None),
               warmup=getattr(s, "_picard_warmup_record", None))
    return rec, un, pn


rows = []
for pic in (None, 2):
    rec, un, pn = case(pic)
    rows.append(f"kind={kind} rtol={rtol:g} picard={'default' if pic is None else pic}: "
                f"its {rec['its']} converged {rec['reason']} switch {rec['switch']} picard_steps {rec['picard_steps']} "
                f"| |u| {un:.12e} |p-mean| {pn:.12e}")
if uw.mpi.rank == 0:
    print(f"np={uw.mpi.size}")
    print("\n".join(rows))
