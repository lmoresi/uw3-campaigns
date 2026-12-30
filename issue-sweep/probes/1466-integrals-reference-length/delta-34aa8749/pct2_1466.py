"""#1466 delta, second probe (C1's list): percent storage across snapshots, swarms,
masked and in-place writes, boundary conditions, parameters, stats helpers.
usage: pct2_1466.py <write|read|ops> <dir> <tag>
  write  (any build) save a snapshot and a checkpoint of a 50 percent mesh field and
         a 50 percent swarm field, with reference quantities
  read   load the snapshot and the checkpoint written by <tag> (old or new)
  ops    in-place, masked writes, BC, parameter and stats on this build
Serial; one CASE line per measurement."""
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
            return f"{m[:3].tolist()} [{x.units}]"
        a = np.asarray(x).ravel()
        return repr(a[:3].tolist()) if a.size > 1 else repr(x)
    except Exception as e:
        return f"show failed {type(e).__name__}: {e}"


def t(label, fn):
    try:
        out(what=label, got=show(fn()))
    except Exception as e:
        out(what=label, error=f"{type(e).__name__}: {str(e)[:240]}")


uw.reset_default_model()
model = uw.get_default_model()
model.set_reference_quantities(
    domain_depth=q(500, "km"), material_viscosity=q(1e21, "Pa*s"),
    plate_velocity=q(5, "cm/yr"), temperature_difference=q(1000, "K"))
mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(q(0, "km"), q(0, "km")),
                                         maxCoords=(q(500, "km"), q(500, "km")),
                                         cellSize=q(100, "km"), qdegree=3)
pc = uw.discretisation.MeshVariable("pc", mesh, 1, degree=1, units="percent")
sw = uw.swarm.Swarm(mesh)
sv = uw.swarm.SwarmVariable("spc", sw, 1, units="percent", proxy_degree=1)
sw.populate(fill_param=2)

if MODE == "write":
    pc.array[...] = q(50, "percent")
    sv.array[...] = q(50, "percent")
    out(what="written values", pc_data=show(pc.data), sv_data=show(sv.data))
    os.makedirs(DIR, exist_ok=True)
    snap = model.save_state(file=os.path.join(DIR, f"{TAG}.snap"))
    out(what="save_state", file=str(snap))
    mesh.write_checkpoint(f"{TAG}_ck", outputPath=DIR, meshVars=[pc], index=0)
    out(what="write_checkpoint", ok=True)

elif MODE == "read":
    try:
        model.load_state(os.path.join(DIR, f"{TAG}.snap"))
        out(what=f"load_state {TAG} snapshot: mesh field", data=show(pc.data), array=show(pc.array),
            expect="50 percent")
        try:
            sa = show(sv.array)
        except Exception as e:
            sa = f"{type(e).__name__}"
        out(what=f"load_state {TAG} snapshot: swarm field", data=show(sv.data), array=sa,
            expect="50 percent")
    except Exception as e:
        out(what=f"load_state {TAG} snapshot", error=f"{type(e).__name__}: {str(e)[:300]}")
    r = uw.discretisation.MeshVariable("r", mesh, 1, degree=1, units="percent")
    try:
        r.read_checkpoint(os.path.join(DIR, f"{TAG}_ck.pc.00000.h5"), data_name="pc")
        out(what=f"read_checkpoint {TAG} file", data=show(r.data), array=show(r.array), expect="50 percent")
    except Exception as e:
        out(what=f"read_checkpoint {TAG} file", error=f"{type(e).__name__}: {str(e)[:300]}")

elif MODE == "ops":
    pc.array[...] = q(50, "percent")
    X = np.asarray(pc.coords)
    x = np.asarray(getattr(X, "magnitude", X))[:, 0]
    mask = x < np.median(x)
    try:
        pc.array[mask] = q(20, "percent")
        out(what="masked write 20 percent", data_masked=show(pc.data[mask, 0]),
            data_rest=show(pc.data[~mask, 0]), expect="0.2 / 0.5")
    except Exception as e:
        out(what="masked write", error=f"{type(e).__name__}: {str(e)[:240]}")
    pc.array[...] = q(50, "percent")
    try:
        a = pc.array
        a += q(10, "percent")
        out(what="a = pc.array; a += 10 percent", data=show(pc.data), expect="0.6 if written through")
    except Exception as e:
        out(what="a += 10 percent", error=f"{type(e).__name__}: {str(e)[:240]}")
    pc.array[...] = q(50, "percent")
    try:
        pc.array += q(10, "percent")
        out(what="pc.array += 10 percent", data=show(pc.data), array=show(pc.array), expect="0.6 / 60 percent")
    except Exception as e:
        out(what="pc.array += 10 percent", error=f"{type(e).__name__}: {str(e)[:240]}")
    pc.array[...] = q(50, "percent")
    try:
        pc.array *= 2
        out(what="pc.array *= 2", data=show(pc.data), array=show(pc.array), expect="1.0 / 100 percent")
    except Exception as e:
        out(what="pc.array *= 2", error=f"{type(e).__name__}: {str(e)[:240]}")
    pc.array[...] = q(50, "percent")
    try:
        pc.array[...] = pc.array + q(10, "percent")
        out(what="pc.array[...] = pc.array + 10 percent", data=show(pc.data), expect="0.6")
    except Exception as e:
        out(what="pc.array[...] = pc.array + 10 percent", error=f"{type(e).__name__}: {str(e)[:240]}")
    pc.array[...] = q(50, "percent")
    for h in ("min", "max", "mean", "stats", "rms", "sum"):
        if hasattr(pc, h):
            t(f"pc.{h}() (field 50 percent)", getattr(pc, h))
    # swarm in-place and stats
    sv.array[...] = q(50, "percent")
    out(what="swarm 50 percent", data=show(sv.data))
    try:
        sv.array[...] = sv.array * 2
        out(what="swarm sv.array[...] = sv.array*2", data=show(sv.data), expect="1.0")
    except Exception as e:
        out(what="swarm sv.array*2", error=f"{type(e).__name__}: {str(e)[:240]}")
    # boundary condition: a percent field solved for, with percent boundary values
    try:
        u = uw.discretisation.MeshVariable("u_pc", mesh, 1, degree=1, units="percent")
        p = uw.systems.Poisson(mesh, u_Field=u)
        p.constitutive_model = uw.constitutive_models.DiffusionModel
        p.constitutive_model.Parameters.diffusivity = q(1, "m**2/s")
        p.f = 0.0
        p.add_dirichlet_bc(q(80, "percent"), "Top")
        p.add_dirichlet_bc(q(20, "percent"), "Bottom")
        p.solve()
        mid = q(np.array([[250.0, 250.0]]), "km")
        out(what="Poisson percent field, BCs 80/20 percent", mid=show(uw.function.evaluate(u.sym[0], mid)),
            umax=show(u.data.max()), expect="mid 0.5 (50 percent), max 0.8")
    except Exception as e:
        out(what="Poisson percent BC", error=f"{type(e).__name__}: {str(e)[:300]}")
    # parameter: a percent constant scaling a K boundary value and a diffusivity
    try:
        T = uw.discretisation.MeshVariable("T_bc", mesh, 1, degree=1, units="K")
        p = uw.systems.Poisson(mesh, u_Field=T)
        p.constitutive_model = uw.constitutive_models.DiffusionModel
        frac = uw.expression("frac", q(50, "percent"), "a percent parameter")
        p.constitutive_model.Parameters.diffusivity = frac * q(1e-6, "m**2/s")
        p.f = 0.0
        p.add_dirichlet_bc(frac * q(600, "K"), "Top")
        p.add_dirichlet_bc(q(0, "K"), "Bottom")
        p.solve()
        top = q(np.array([[250.0, 499.0]]), "km")
        out(what="Poisson T, top BC = 50 percent * 600 K", top=show(uw.function.evaluate(T.sym[0], top)),
            expect="~299 K near the top (300 K at it)")
    except Exception as e:
        out(what="Poisson percent parameter", error=f"{type(e).__name__}: {str(e)[:300]}")
print("done", flush=True)
