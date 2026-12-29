"""#1466 adversarial probe: integrals scale by the reference length.
usage: p1466.py <case>
  over      overdetermined reference set (#1468): Integral(1), Integral(x), Integral(T),
            BdIntegral(1) on a 500 km box, three quantities against three plus density
  mixed     integrands with mixed or missing units: T + 1, T + x, T*v, an unlabelled
            variable on a units mesh, a dimensionless-but-scaled unit (percent)
  plainmesh references set, mesh built from plain numbers (model units?): Integral(1), (T)
  noref     no references: mesh coords as quantities (km) and as plain numbers;
            integrand with and without units
  late      a mesh made before the references are set, and references changed after
  bitwise   no units anywhere: evaluate() is the raw _integrate() number, bit for bit
  callers   library callers with references: set_pressure_gauge, topography(mean),
            L2_norm, level-set volume, rotated_bc mean removal
Serial. Prints one CASE line per measurement."""
import sys, json, numpy as np, sympy
import underworld3 as uw
q = uw.quantity
CASE = sys.argv[1]
print("uw3:", uw.__file__, "case", CASE, flush=True)


def out(**kw):
    print("CASE " + json.dumps(kw, default=str), flush=True)


def val(x, unit=None):
    if hasattr(x, "to") and unit:
        try:
            return float(np.asarray(x.to(unit).magnitude))
        except Exception as e:
            return f"to({unit}) failed: {type(e).__name__}: {e}"
    if hasattr(x, "units"):
        return f"{float(np.asarray(getattr(x, 'magnitude', x)))} [{x.units}]"
    return repr(x)


def try_(label, fn, unit=None, expect=None):
    try:
        r = fn()
        v = val(r, unit)
        ok = (abs(v / expect - 1) < 1e-8) if isinstance(v, float) and expect else None
        out(what=label, got=v, unit=unit, expect=expect, ok=ok, type=type(r).__name__)
    except Exception as e:
        out(what=label, error=f"{type(e).__name__}: {str(e)[:300]}")


def refs(**extra):
    uw.reset_default_model()
    base = dict(domain_depth=q(500, "km"), material_viscosity=q(1e21, "Pa*s"),
                plate_velocity=q(5, "cm/yr"), temperature_difference=q(1000, "K"))
    base.update(extra)
    uw.get_default_model().set_reference_quantities(**base)


def noref():
    uw.reset_default_model()
    uw.use_strict_units(False)
    uw.use_nondimensional_scaling(False)
    import underworld3.scaling._scaling as _s
    _s.COEFFICIENTS = None


def box(side=q(500, "km"), n=4, tunits="K", name="T"):
    mesh = uw.meshing.StructuredQuadBox(elementRes=(n, n), minCoords=(0.0, 0.0),
                                        maxCoords=(side, side))
    T = uw.discretisation.MeshVariable(name, mesh, 1, degree=1, units=tunits)
    if tunits:
        T.array[...] = q(300, tunits)
    else:
        T.array[...] = 300.0
    return mesh, T


def one(mesh):
    return 1 + 0 * mesh.X[0]


if CASE == "over":
    for label, extra in (("three", {}), ("plus_density", dict(material_density=q(3300, "kg/m**3")))):
        refs(**extra)
        cs_len = None
        mesh, T = box()
        cs = mesh.CoordinateSystem
        out(what=f"{label}: length scales", cs_length_scale=float(getattr(cs, "_length_scale", float("nan"))),
            cs_scaled=getattr(cs, "_scaled", None),
            model_length=str(uw.get_default_model().get_scale_for_dimensionality(
                (1.0 * uw.scaling.units.m).dimensionality)))
        x = mesh.X[0]
        try_(f"{label}: Integral(1)", lambda: uw.maths.Integral(mesh, one(mesh)).evaluate(), "km**2", 2.5e5)
        try_(f"{label}: Integral(x)", lambda: uw.maths.Integral(mesh, x).evaluate(), "km**3", 500**3 / 2)
        try_(f"{label}: Integral(T)", lambda: uw.maths.Integral(mesh, T.sym[0]).evaluate(), "K*km**2", 300 * 2.5e5)
        try_(f"{label}: BdIntegral(1, Top)", lambda: uw.maths.BdIntegral(mesh, one(mesh), "Top").evaluate(), "km", 500.0)
        try_(f"{label}: BdIntegral(x, Top)", lambda: uw.maths.BdIntegral(mesh, x, "Top").evaluate(), "km**2", 500**2 / 2)
        try_(f"{label}: CellWise sum(1)", lambda: uw.maths.CellWiseIntegral(mesh, one(mesh)).evaluate().sum(), "km**2", 2.5e5)

elif CASE == "mixed":
    refs()
    mesh, T = box()
    x = mesh.X[0]
    U = uw.discretisation.MeshVariable("U_nounits", mesh, 1, degree=1)
    U.array[...] = 2.0
    v = uw.expression("v_m", q(5, "cm/yr"), "v")
    pc = uw.discretisation.MeshVariable("Ppc", mesh, 1, degree=1, units="percent")
    try:
        pc.array[...] = q(50, "percent")
    except Exception as e:
        out(what="percent assign", error=str(e)[:200])
    try_("T + 1 (K plus a bare number)", lambda: uw.maths.Integral(mesh, T.sym[0] + 1).evaluate(), "K*km**2")
    try_("T + x (K plus km)", lambda: uw.maths.Integral(mesh, T.sym[0] + x).evaluate(), "K*km**2")
    try_("T * v", lambda: uw.maths.Integral(mesh, T.sym[0] * v).evaluate(), "K*cm/yr*km**2", 300 * 5 * 2.5e5)
    try_("unlabelled variable U=2", lambda: uw.maths.Integral(mesh, U.sym[0]).evaluate(), "km**2", 2 * 2.5e5)
    try_("percent variable 50%", lambda: uw.maths.Integral(mesh, pc.sym[0]).evaluate(), "km**2", 0.5 * 2.5e5)
    try_("T in degC-labelled? exp(T/T)", lambda: uw.maths.Integral(mesh, sympy.exp(T.sym[0] / T.sym[0])).evaluate(), "km**2", np.e * 2.5e5)
    try_("BdIntegral T + 1", lambda: uw.maths.BdIntegral(mesh, T.sym[0] + 1, "Top").evaluate(), "K*km")
    try_("CellWise T + x", lambda: uw.maths.CellWiseIntegral(mesh, T.sym[0] + x).evaluate().sum(), "K*km**2")

elif CASE == "plainmesh":
    refs()
    mesh, T = box(side=1.0)
    cs = mesh.CoordinateSystem
    out(what="plain mesh under references", cs_scaled=getattr(cs, "_scaled", None),
        cs_length_scale=float(getattr(cs, "_length_scale", float("nan"))),
        x_units=str(uw.get_units(mesh.X[0])))
    try_("plain mesh: Integral(1)", lambda: uw.maths.Integral(mesh, one(mesh)).evaluate(), "km**2")
    try_("plain mesh: Integral(T)", lambda: uw.maths.Integral(mesh, T.sym[0]).evaluate(), "K*km**2")
    try_("plain mesh: raw _integrate(T)", lambda: uw.maths.Integral(mesh, T.sym[0])._integrate())

elif CASE == "noref":
    noref()
    mesh, T = box()
    out(what="noref, km coords", x_units=str(uw.get_units(mesh.X[0])),
        xmax=float(np.asarray(mesh.data)[:, 0].max()) if hasattr(mesh, "data") else None)
    try_("noref km mesh: Integral(1)", lambda: uw.maths.Integral(mesh, one(mesh)).evaluate(), None, 2.5e11)
    try_("noref km mesh: Integral(T)", lambda: uw.maths.Integral(mesh, T.sym[0]).evaluate(), "K*km**2", 300 * 2.5e5)
    noref()
    mesh, T = box(side=500.0, name="T2")
    out(what="noref, plain coords 0..500", x_units=str(uw.get_units(mesh.X[0])))
    try_("noref plain mesh: Integral(1)", lambda: uw.maths.Integral(mesh, one(mesh)).evaluate(), None, 2.5e5)
    try_("noref plain mesh: Integral(T) (coords taken as metres)", lambda: uw.maths.Integral(mesh, T.sym[0]).evaluate(), "K*m**2", 300 * 2.5e5)
    v = uw.expression("v_n", q(5, "cm/yr"), "v")
    try_("noref plain mesh: Integral(5 cm/yr)", lambda: uw.maths.Integral(mesh, v * one(mesh)).evaluate(), "cm/yr*m**2", 5 * 2.5e5)

elif CASE == "late":
    noref()
    mesh, T = box(side=500.0, tunits=None, name="Tl")
    try:
        uw.get_default_model().set_reference_quantities(
            domain_depth=q(500, "km"), material_viscosity=q(1e21, "Pa*s"),
            plate_velocity=q(5, "cm/yr"), temperature_difference=q(1000, "K"))
        out(what="references set after a plain mesh: accepted")
        try_("plain mesh made before references: Integral(1)", lambda: uw.maths.Integral(mesh, one(mesh)).evaluate(), "km**2")
    except Exception as e:
        out(what="references set after a plain mesh: refused", error=str(e)[:120])
    refs()
    mesh, T = box(name="Tm")
    try:
        uw.get_default_model().set_reference_quantities(
            domain_depth=q(2900, "km"), material_viscosity=q(1e21, "Pa*s"),
            plate_velocity=q(5, "cm/yr"), temperature_difference=q(1000, "K"))
        out(what="references changed after a mesh: accepted")
    except Exception as e:
        out(what="references changed after a mesh: refused", error=str(e)[:120])
    try_("references changed after mesh: Integral(1)", lambda: uw.maths.Integral(mesh, one(mesh)).evaluate(), "km**2", 2.5e5)
    try_("references changed after mesh: BdIntegral(1)", lambda: uw.maths.BdIntegral(mesh, one(mesh), "Top").evaluate(), "km", 500.0)

elif CASE == "bitwise":
    noref()
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 0.7), cellSize=0.13)
    U = uw.discretisation.MeshVariable("Ub", mesh, 1, degree=2)
    x, y = mesh.X
    U.array[:, 0, 0] = np.sin(3 * np.asarray(U.coords)[:, 0]) * np.asarray(U.coords)[:, 1]
    rows = []
    for label, fn in (("x*y", x * y), ("U", U.sym[0]), ("exp(U)", sympy.exp(U.sym[0])), ("1", sympy.Integer(1))):
        I = uw.maths.Integral(mesh, fn)
        a, b = I._integrate(), I.evaluate()
        B = uw.maths.BdIntegral(mesh, fn, "Top")
        c, d = B._integrate(), B.evaluate()
        C = uw.maths.CellWiseIntegral(mesh, fn).evaluate()
        out(what=f"bitwise {label}", integral=repr(b), same=(a == b and type(b) is type(a)),
            bd=repr(d), bd_same=(c == d), cell_type=type(C).__name__, cell_sum=repr(float(np.sum(C))))

elif CASE == "callers":
    refs()
    mesh = uw.meshing.StructuredQuadBox(elementRes=(8, 8), minCoords=(0.0, 0.0),
                                        maxCoords=(q(1000, "km"), q(500, "km")))
    v = uw.discretisation.MeshVariable("Vc", mesh, 2, degree=2, units="cm/yr")
    p = uw.discretisation.MeshVariable("Pc", mesh, 1, degree=1, units="MPa")
    st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = q(1e21, "Pa*s")
    x, y = mesh.X
    st.bodyforce = sympy.Matrix([0, -q(3300 * 10, "kg/m**2/s**2") * sympy.cos(sympy.pi * x / q(1000, "km"))])
    for w in ("Left", "Right"):
        st.add_dirichlet_bc((0.0, None), w)
    st.add_dirichlet_bc((None, 0.0), "Bottom")
    st.add_dirichlet_bc((None, 0.0), "Top")
    try:
        st.set_pressure_gauge("Top", reference=0.0)
        st.solve()
        A = uw.maths.BdIntegral(mesh, one(mesh), "Top").evaluate()
        Pm = uw.maths.BdIntegral(mesh, p.sym[0], "Top").evaluate()
        out(what="pressure gauge: mean p on Top after solve", got=val(Pm / A, "MPa"),
            p_range_MPa=[float(np.asarray(p.array.to("MPa")).min()), float(np.asarray(p.array.to("MPa")).max())])
    except Exception as e:
        out(what="pressure gauge", error=f"{type(e).__name__}: {str(e)[:300]}")
    try:
        from underworld3.maths.functions import L2_norm
        e = L2_norm(p.sym[0], 0 * p.sym[0] + q(1, "MPa"), mesh)
        out(what="L2_norm(p - 1 MPa)", got=val(e), type=type(e).__name__)
    except Exception as e:
        out(what="L2_norm", error=f"{type(e).__name__}: {str(e)[:300]}")
