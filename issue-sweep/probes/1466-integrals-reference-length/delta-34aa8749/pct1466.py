"""#1466 delta (08d132e1) probe: percent and ppm stored as their fraction.
usage: pct1466.py <mode> <dir>   mode: ref | noref ; dir holds checkpoints
Writes <dir>/<tag>_<mode>.* on every run; reads any old_<mode>.* present.
Serial. One CASE line per measurement; run on the old build (tag old) and
on the branch (tag new) and compare."""
import sys, os, json, numpy as np, sympy
import underworld3 as uw
q = uw.quantity
MODE, DIR, TAG = sys.argv[1], sys.argv[2], sys.argv[3]
print("uw3:", uw.__file__, "mode", MODE, "tag", TAG, flush=True)


def out(**kw):
    print("CASE " + json.dumps(kw, default=str), flush=True)


def show(x):
    try:
        if hasattr(x, "units") and hasattr(x, "magnitude"):
            m = np.asarray(x.magnitude).ravel()
            return f"{m[:2].tolist()} [{x.units}]"
        return repr(np.asarray(x).ravel()[:2].tolist()) if np.ndim(x) else repr(x)
    except Exception as e:
        return f"show failed {type(e).__name__}: {e}"


def t(label, fn):
    try:
        out(what=label, got=show(fn()))
    except Exception as e:
        out(what=label, error=f"{type(e).__name__}: {str(e)[:240]}")


if MODE == "ref":
    uw.reset_default_model()
    uw.get_default_model().set_reference_quantities(
        domain_depth=q(500, "km"), material_viscosity=q(1e21, "Pa*s"),
        plate_velocity=q(5, "cm/yr"), temperature_difference=q(1000, "K"))
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(q(0, "km"), q(0, "km")),
                                             maxCoords=(q(500, "km"), q(500, "km")),
                                             cellSize=q(100, "km"), qdegree=3)
    area = "km**2"
else:
    uw.reset_default_model()
    uw.use_strict_units(False)
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0),
                                             cellSize=0.2, qdegree=3)
    area = None

T = uw.discretisation.MeshVariable("T", mesh, 1, degree=1, units="K")
T.array[...] = q(300, "K")
pc = uw.discretisation.MeshVariable("pc", mesh, 1, degree=1, units="percent")
pm = uw.discretisation.MeshVariable("pm", mesh, 1, degree=1, units="ppm")
pl = uw.discretisation.MeshVariable("pl", mesh, 1, degree=1, units="dimensionless")


def assign(var, value, label):
    try:
        var.array[...] = value
        out(what=f"assign {label}", ok=True, array=show(var.array), data=show(var.data))
    except Exception as e:
        out(what=f"assign {label}", error=f"{type(e).__name__}: {str(e)[:240]}")


# storage and read-back, every kind of value written to a percent field
assign(pc, q(50, "percent"), "50 percent -> percent field")
assign(pc, 50.0, "bare 50 -> percent field")
assign(pc, 0.5, "bare 0.5 -> percent field")
assign(pc, q(0.5, "dimensionless"), "0.5 dimensionless -> percent field")
assign(pc, q(5000, "ppm"), "5000 ppm -> percent field")
assign(pc, q(5, "km"), "5 km -> percent field (wrong dimension)")
assign(pc, q(300, "K"), "300 K -> percent field (wrong dimension)")
assign(pm, q(200, "ppm"), "200 ppm -> ppm field")
assign(pl, q(50, "percent"), "50 percent -> dimensionless field")
assign(T, q(50, "percent"), "50 percent -> K field (wrong dimension)")
T.array[...] = q(300, "K")
# slice fill and single-entry writes
try:
    pc.array[0] = q(25, "percent")
    out(what="slice pc.array[0] = 25 percent", got=show(pc.array[0]), data0=float(pc.data[0, 0]))
except Exception as e:
    out(what="slice pc.array[0] = 25 percent", error=f"{type(e).__name__}: {str(e)[:240]}")
pc.array[...] = q(50, "percent")

t("non_dimensionalise(50 percent)", lambda: uw.non_dimensionalise(q(50, "percent")))
t("non_dimensionalise(200 ppm)", lambda: uw.non_dimensionalise(q(200, "ppm")))
t("non_dimensionalise(0.3 dimensionless)", lambda: uw.non_dimensionalise(q(0.3, "dimensionless")))
t("non_dimensionalise(3 * 50 percent)", lambda: uw.non_dimensionalise(3 * q(50, "percent")))
t("non_dimensionalise(50 percent * 300 K)", lambda: uw.non_dimensionalise(q(50, "percent") * q(300, "K")))
t("dimensionalise(nd(50 percent), percent?)", lambda: uw.dimensionalise(uw.non_dimensionalise(q(50, "percent")), q(1, "percent")))

e_pc = uw.expression("phi_pc", q(50, "percent"), "a percent constant")
pt = np.array([[0.3, 0.3]]) if MODE == "noref" else q(np.array([[150.0, 150.0]]), "km")
t("evaluate pc", lambda: uw.function.evaluate(pc.sym[0], pt))
t("evaluate pc*T (expect 150 K)", lambda: uw.function.evaluate(pc.sym[0] * T.sym[0], pt))
t("evaluate expr(50 percent)*T (expect 150 K)", lambda: uw.function.evaluate(e_pc * T.sym[0], pt))
t("evaluate pm*T (expect 0.06 K)", lambda: uw.function.evaluate(pm.sym[0] * T.sym[0], pt))
t("Integral pc (expect 0.5*area)", lambda: uw.maths.Integral(mesh, pc.sym[0]).evaluate())
t("Integral expr(50 percent) (expect 0.5*area)", lambda: uw.maths.Integral(mesh, e_pc).evaluate())
t("Integral pc*T (expect 150*area)", lambda: uw.maths.Integral(mesh, pc.sym[0] * T.sym[0]).evaluate())
t("Integral pm (expect 2e-4*area)", lambda: uw.maths.Integral(mesh, pm.sym[0]).evaluate())
t("Integral pc + pl (expect 1.0*area)", lambda: uw.maths.Integral(mesh, pc.sym[0] + pl.sym[0]).evaluate())
t("min/max pc", lambda: (pc.min(), pc.max()))

# swarm variable in percent
try:
    sw = uw.swarm.Swarm(mesh)
    sv = uw.swarm.SwarmVariable("spc", sw, 1, units="percent", proxy_degree=1)
    sw.populate(fill_param=2)
    sv.array[...] = q(50, "percent")
    out(what="swarm percent", array=show(sv.array), data=show(sv.data))
    t("swarm percent Integral proxy (expect 0.5*area)", lambda: uw.maths.Integral(mesh, sv.sym[0]).evaluate())
except Exception as e:
    out(what="swarm percent", error=f"{type(e).__name__}: {str(e)[:240]}")

# checkpoint: write ours, read the old build's file if any
os.makedirs(DIR, exist_ok=True)
base = os.path.join(DIR, f"{TAG}_{MODE}")
try:
    mesh.write_timestep(f"{TAG}_{MODE}", index=0, outputPath=DIR, meshVars=[pc, pm])
    out(what="write_timestep", ok=True)
except Exception as e:
    out(what="write_timestep", error=f"{type(e).__name__}: {str(e)[:240]}")
try:
    mesh.write_checkpoint(f"{TAG}_{MODE}_ck", outputPath=DIR, meshVars=[pc, pm], index=0)
    out(what="write_checkpoint", ok=True)
except Exception as e:
    out(what="write_checkpoint", error=f"{type(e).__name__}: {str(e)[:240]}")
for src in ("old", "new"):
    f = os.path.join(DIR, f"{src}_{MODE}.mesh.pc.00000.h5")
    if not os.path.exists(f):
        continue
    r = uw.discretisation.MeshVariable(f"r_{src}", mesh, 1, degree=1, units="percent")
    try:
        r.read_timestep(f"{src}_{MODE}", "pc", 0, outputPath=DIR)
        out(what=f"read_timestep {src}-build pc file", array=show(r.array), data=show(r.data))
    except Exception as e:
        out(what=f"read_timestep {src}-build pc file", error=f"{type(e).__name__}: {str(e)[:240]}")
print("done", flush=True)
