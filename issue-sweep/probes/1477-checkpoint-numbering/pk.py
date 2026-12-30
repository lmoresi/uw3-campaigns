"""#1477 review probe: checkpoint numbering digest.
usage: pk.py write DIR      write every scenario's checkpoint (and one disk snapshot)
       pk.py read DIR       in a new process: rebuild each mesh the ways a user would,
                            read each variable, report refused / warned / max error
       pk.py cost           digest cost on larger meshes (write and read timings)
Scenarios: simplex 2-D and 3-D (P1, P2, P3, P2 vector, discontinuous P1), structured
quads and hexes (P2), a refined box, a deformed box, an annulus, an NVB-adapted child,
an extracted region, a periodic box built from a PETSc DM.
Readers: 'ctor' the same constructor in the new process; 'meshfile' Mesh(saved mesh
file); 'direct' ctor + same_layout=True (what a disk snapshot does); 'perm' a mesh
with each cell's vertices permuted (only for gmsh boxes). Serial."""
import os, sys, json, time, warnings, shutil, numpy as np, sympy
import underworld3 as uw
MODE = sys.argv[1]
DIR = sys.argv[2] if len(sys.argv) > 2 else None
print("uw3:", uw.__file__, "mode", MODE, flush=True)


def out(**kw):
    print("CASE " + json.dumps(kw, default=str), flush=True)


def f(c):                       # quadratic: exact in P2 and P3
    c = np.asarray(c)
    x, y = c[:, 0], c[:, 1]
    z = c[:, 2] if c.shape[1] > 2 else 0.0
    return 1.0 + x + 2 * y + 3 * z + x * y + 0.5 * x * x


def lin(c):
    c = np.asarray(c)
    return 1.0 + c @ np.arange(1.0, c.shape[1] + 1.0)


def fx(c):                      # depends on x only (the deformed case moves y)
    c = np.asarray(c)
    return 1.0 + c[:, 0] + c[:, 0] ** 2


VARS = {  # name: (components, degree, continuous, function)
    "P1": (1, 1, True, lin), "P2": (1, 2, True, f), "P3": (1, 3, True, f),
    "V2": (2, 2, True, f), "D1": (1, 1, False, lin),
}


def box2(**kw):
    return uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=0.2, **kw)


def box3(**kw):
    return uw.meshing.UnstructuredSimplexBox(minCoords=(0.0,) * 3, maxCoords=(1.0,) * 3, cellSize=0.34, **kw)


def periodic():
    from petsc4py import PETSc
    dm = PETSc.DMPlex().createBoxMesh([6, 6], lower=(0, 0), upper=(1, 1), simplex=True,
                                      periodic=(True, False), interpolate=True)
    return uw.discretisation.Mesh(dm)


def adapted():
    base = box2(refinement=1)
    M = uw.discretisation.MeshVariable("Mnvb", base, 1, degree=1)
    c = np.asarray(M.coords)
    M.data[:, 0] = 1.0 / (0.05 + 0.15 * (1 - np.exp(-((c[:, 0] - 0.5) / 0.1) ** 2))) ** 2
    return base.adapt(M, max_levels=1, engine="nvb")


def extracted():
    m = uw.meshing.AnnulusInternalBoundary(radiusOuter=2.0, radiusInternal=1.5, radiusInner=1.0,
                                           cellSize_Inner=0.25, cellSize_Internal=0.25, cellSize_Outer=0.25)
    return m.extract_region("Inner") if "Inner" in [m.dm.getLabelName(i) for i in range(m.dm.getNumLabels())] else m.extract_region("Internal")


SCEN = {  # name: (builder, variables, field override)
    "s2": (lambda: box2(filename=os.path.join(DIR, "s2box.msh")), ["P1", "P2", "P3", "V2", "D1"], None),
    "s3": (box3, ["P1", "P2", "V2", "D1"], None),
    "q2": (lambda: uw.meshing.StructuredQuadBox(elementRes=(5, 5), minCoords=(0., 0.), maxCoords=(1., 1.)), ["P2", "V2", "D1"], None),
    "h3": (lambda: uw.meshing.StructuredQuadBox(elementRes=(3, 3, 3), minCoords=(0.,) * 3, maxCoords=(1.,) * 3), ["P2", "D1"], None),
    "ref": (lambda: box2(refinement=1), ["P2", "V2"], None),
    "def": (box2, ["P2"], fx),
    "ann": (lambda: uw.meshing.Annulus(radiusOuter=1.0, radiusInner=0.5, cellSize=0.15), ["P2", "V2"], None),
    "nvb": (adapted, ["P2"], None),
    "ext": (extracted, ["P2"], None),
    "per": (periodic, ["P1", "P2"], None),
}


def permuted(source, dim):
    import gmsh
    path = source.replace(".msh", "_perm.msh")
    if os.path.exists(path):
        return path
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Verbosity", 0)
        gmsh.open(source)
        for edim, tag in gmsh.model.getEntities(dim):
            types, tags, nodes = gmsh.model.mesh.getElements(edim, tag)
            cells = np.asarray(nodes[0]).reshape(len(tags[0]), -1)
            cells = cells[:, [1, 0, 3, 2]] if dim == 3 else cells[:, [1, 2, 0]]
            gmsh.model.mesh.removeElements(edim, tag)
            gmsh.model.mesh.addElements(edim, tag, [int(types[0])], [np.asarray(tags[0])], [cells.ravel()])
        gmsh.option.setNumber("Mesh.MshFileVersion", 4.1)
        gmsh.write(path)
    finally:
        gmsh.finalize()
    return path


def make_vars(mesh, names, tag=""):
    vs = {}
    for n in names:
        nc, deg, cont, fn = VARS[n]
        nc = mesh.dim if n == "V2" else nc
        vs[n] = uw.discretisation.MeshVariable(n + tag, mesh, nc, degree=deg, continuous=cont)
    return vs


def fill(vs, override):
    for n, v in vs.items():
        fn = override or VARS[n][3]
        vals = fn(v.coords)
        for k in range(v.num_components):
            v.data[:, k] = (k + 1) * vals


def err(v, fn):
    vals = fn(v.coords)
    return float(max(np.abs(np.asarray(v.data[:, k]) - (k + 1) * vals).max() for k in range(v.num_components)))


if MODE == "write":
    os.makedirs(DIR, exist_ok=True)
    for s, (build, names, ov) in SCEN.items():
        try:
            mesh = build()
            if s == "def":
                X = np.array(mesh.X.coords)
                X[:, 1] = X[:, 1] + 0.1 * np.sin(np.pi * X[:, 0]) * X[:, 1] * (1 - X[:, 1])
                mesh._deform_mesh(X)
            vs = make_vars(mesh, names)
            fill(vs, ov)
            t0 = time.perf_counter()
            mesh.write_checkpoint(s, outputPath=DIR, meshVars=list(vs.values()))
            tw = time.perf_counter() - t0
            same = {}
            for n, v in vs.items():          # the writing mesh reads its own file
                w = make_vars(mesh, [n], tag="_back")[n]
                try:
                    w.read_checkpoint(os.path.join(DIR, f"{s}.{n}.00000.h5"), data_name=n)
                    same[n] = err(w, ov or VARS[n][3]) if s != "def" else float(np.abs(np.asarray(w.data) - np.asarray(v.data)).max())
                except Exception as e:
                    same[n] = f"{type(e).__name__}: {str(e)[:120]}"
            out(scenario=s, written=True, write_s=round(tw, 3), same_run_read=same,
                points=int(mesh.dm.getChart()[1]))
            if s == "s2":
                snap = uw.get_default_model().save_state(file=os.path.join(DIR, "s2.snap"))
                out(scenario=s, snapshot=str(snap))
        except Exception as e:
            out(scenario=s, written=False, error=f"{type(e).__name__}: {str(e)[:300]}")

elif MODE == "read":
    from underworld3.discretisation import _point_numbering  # noqa: F401  (branch only)
elif MODE == "readany":
    pass

if MODE in ("read", "readany"):
    only = sys.argv[3].split(",") if len(sys.argv) > 3 else list(SCEN)
    for s in only:
        build, names, ov = SCEN[s]
        meshfile = os.path.join(DIR, f"{s}.mesh.00000.h5")
        readers = {"ctor": build, "meshfile": lambda: uw.discretisation.Mesh(meshfile), "direct": build}
        if s == "s2":
            readers["perm"] = lambda: uw.discretisation.Mesh(permuted(os.path.join(DIR, "s2box.msh"), 2))
            readers["perm_direct"] = readers["perm"]
        for r, mk in readers.items():
            try:
                mesh = mk()
            except Exception as e:
                out(scenario=s, reader=r, build_error=f"{type(e).__name__}: {str(e)[:200]}")
                continue
            for n in names:
                v = make_vars(mesh, [n], tag=f"_{r}")[n]
                fn = ov or VARS[n][3]
                with warnings.catch_warnings(record=True) as w:
                    warnings.simplefilter("always")
                    try:
                        t0 = time.perf_counter()
                        v.read_checkpoint(os.path.join(DIR, f"{s}.{n}.00000.h5"), data_name=n,
                                          same_layout=r.endswith("direct"))
                        tr = time.perf_counter() - t0
                        e = err(v, fn)
                        if s == "def" and r == "meshfile":
                            e = err(v, fx)
                        res = dict(err=e, read_s=round(tr, 3))
                    except Exception as ex:
                        res = dict(refused=f"{type(ex).__name__}: {str(ex)[:160]}")
                    msgs = [f"{m.category.__name__}: {str(m.message)[:400]}" for m in w
                            if not issubclass(m.category, (DeprecationWarning, PendingDeprecationWarning))]
                out(scenario=s, reader=r, var=n, warned=msgs[:2], **res)

if MODE == "snap":
    # in a new process: rebuild s2 by its constructor (or permuted), then load the snapshot
    which = sys.argv[3]
    if which == "ctor":
        mesh = SCEN["s2"][0]()          # the registered name: DIR/s2box.msh
    else:
        mesh = uw.discretisation.Mesh(which)   # loaded under the path given
    vs = make_vars(mesh, SCEN["s2"][1])
    back = make_vars(mesh, SCEN["s2"][1], tag="_back")   # the snapshot holds these too
    try:
        uw.get_default_model().load_state(os.path.join(DIR, "s2.snap"))
        out(snapshot_reader=which, errs={n: err(v, VARS[n][3]) for n, v in vs.items()})
    except Exception as e:
        out(snapshot_reader=which, refused=f"{type(e).__name__}: {str(e)[:300]}")

if MODE == "cost":
    for cell in (0.1, 0.06, 0.045):
        mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.,) * 3, maxCoords=(1.,) * 3, cellSize=cell)
        T = uw.discretisation.MeshVariable("T", mesh, 1, degree=2)
        T.data[:, 0] = f(T.coords)
        d = os.path.join(DIR, f"cost{cell}")
        os.makedirs(d, exist_ok=True)
        t0 = time.perf_counter(); mesh.write_checkpoint("c", outputPath=d, meshVars=[T]); tw = time.perf_counter() - t0
        m2 = uw.discretisation.Mesh(os.path.join(d, "c.mesh.00000.h5"))
        T2 = uw.discretisation.MeshVariable("T", m2, 1, degree=2)
        t0 = time.perf_counter(); T2.read_checkpoint(os.path.join(d, "c.T.00000.h5"), data_name="T"); tr = time.perf_counter() - t0
        dig = None
        if hasattr(mesh, "_numbering_digest"):
            t0 = time.perf_counter(); mesh._numbering_digest("own"); dig = time.perf_counter() - t0
        out(cell=cell, points=int(mesh.dm.getChart()[1]), write_s=round(tw, 3), read_s=round(tr, 3),
            digest_s=None if dig is None else round(dig, 3), err=err(T2, f))
