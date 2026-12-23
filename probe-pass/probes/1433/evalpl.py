"""#1430 delta (reused for #1433): evaluate (and global_evaluate) of every public stress property, in a units
model (1 km, 10 GPa, 1 kyr), before any step, after a step, and after a second step, for
MaxwellViscoelastic on Elasticity and Elasticity_Mixed (and LinearElastic as a control).
Each result: units and the value at one point, gathered with per-rank agreement. Expected
for simple shear held, g = 1e-3, mu = 30 GPa: s_xy = mu g / (1 + x) per step (x = dt/tau_M)."""
import numpy as np
import underworld3 as uw

q = uw.quantity
GAM = 1.0e-3
OUT = []
P = np.array([[0.5, 0.5]])


def note(label, fn):
    try:
        r = fn()
        u = getattr(r, "units", None)
        m = np.asarray(getattr(r, "magnitude", r), dtype=float).ravel()
        out = f"{u} {m[:4].round(6).tolist()}"
    except Exception as e:  # noqa
        out = f"{type(e).__name__}: {str(e)[:90]}"
    allout = uw.mpi.comm.allgather(out)
    OUT.append((label, allout[0], all(a == allout[0] for a in allout)))


def build(law_name, mixed):
    uw.reset_default_model()
    uw.get_default_model().set_reference_quantities(domain_size=q(1, "km"), rock_rigidity=q(10, "GPa"), loading_time=q(1, "kyr"))
    uw.use_nondimensional_scaling(True)
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(q(0, "km"), q(0, "km")), maxCoords=(q(1, "km"), q(1, "km")), cellSize=0.25, qdegree=3)
    u = uw.discretisation.MeshVariable("u", mesh, 2, degree=2, units="m")
    s = (uw.systems.Elasticity_Mixed if mixed else uw.systems.Elasticity)(mesh, displacementField=u)
    s.constitutive_model = getattr(uw.constitutive_models.solid, law_name)
    law = s.constitutive_model
    law.Parameters.shear_modulus = q(30, "GPa")
    law.Parameters.bulk_modulus = q(50, "GPa")
    if law_name in ("MaxwellViscoelastic", "PowerLawViscoelastic"):
        law.Parameters.shear_viscosity = q(30, "GPa") * q(1, "kyr")
    if law_name == "PowerLawViscoelastic":
        law.Parameters.reference_stress = q(30, "MPa")
        law.stress_exponent = 3
    x, y = mesh.X
    for w in ("Top", "Bottom", "Left", "Right"):
        s.add_essential_bc((GAM * y, 0.0), w)
    s.tolerance = 1e-10
    return s, law


def props(tag, s, law):
    for name, getter in (("stress", lambda: s.stress), ("stress_deviator", lambda: s.stress_deviator),
                         ("pressure", lambda: s.pressure), ("strain", lambda: s.strain), ("law.flux", lambda: law.flux)):
        note(f"{tag} evaluate({name})", lambda g=getter: uw.function.evaluate(g(), P))
        note(f"{tag} global_evaluate({name})", lambda g=getter: uw.function.global_evaluate(g(), P))


for law_name, mixed in (("LinearElastic", False), ("PowerLawViscoelastic", False), ("PowerLawViscoelastic", True)):
    s, law = build(law_name, mixed)
    tag = f"{law_name[:8]}{'/mixed' if mixed else ''}"
    props(f"{tag} before", s, law)
    s.solve(timestep=q(100, "year")) if law_name != "LinearElastic" else s.solve()
    props(f"{tag} step1", s, law)
    s.solve(timestep=q(100, "year")) if law_name != "LinearElastic" else s.solve()
    props(f"{tag} step2", s, law)
if uw.mpi.rank == 0:
    for label, out, same in OUT:
        print(f"EVALP np={uw.mpi.size} {label:46s}: {out} | same on every rank: {same}", flush=True)


def refuse(what):
    s, law = build("PowerLawViscoelastic", False)
    if what == "exponent 2":
        law.stress_exponent = 2
    elif what == "exponent as a string":
        law.stress_exponent = "3"
    elif what == "exponent inf":
        law.stress_exponent = float("inf")
    elif what == "reference stress in Pa s":
        law.Parameters.reference_stress = q(1, "Pa*s")
    elif what == "negative reference stress":
        law.Parameters.reference_stress = q(-1, "MPa")
    return "ACCEPTED"


for w in ("exponent 2", "exponent as a string", "exponent inf", "reference stress in Pa s", "negative reference stress"):
    note(f"refuse? {w}", lambda w=w: refuse(w))
if uw.mpi.rank == 0:
    for label, out, same in OUT[-5:]:
        print(f"EVALP np={uw.mpi.size} {label:46s}: {out} | same on every rank: {same}", flush=True)
