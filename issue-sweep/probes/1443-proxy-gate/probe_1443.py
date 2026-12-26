"""Independent probe of #1443 (the order-1 nodal proxy's amplification gate).
Baseline = the same build with rbf_stencil.PROXY_AMPLIFICATION_LIMIT = None, which passes
amplification_limit=None everywhere: the development code path (the diff is plumbing).
usage: probe_1443.py <case>   cases: identity, cache, edges, cost"""
import sys, json, time, warnings
import numpy as np
import underworld3 as uw
from underworld3.utilities import rbf_stencil

warnings.filterwarnings("ignore")
print("uw3:", uw.__file__, flush=True)
CASE = sys.argv[1]
LIM = rbf_stencil.PROXY_AMPLIFICATION_LIMIT


def emit(**kw):
    print(json.dumps(kw), flush=True)


def proxy_values(var):
    mv = var._meshVar
    return np.asarray(mv.data).copy()


def refresh(var, limit):
    rbf_stencil.PROXY_AMPLIFICATION_LIMIT = limit
    var._update()
    var._update_proxy_if_stale()
    out = proxy_values(var)
    rbf_stencil.PROXY_AMPLIFICATION_LIMIT = LIM
    return out


def row_A(swarm, var, limit):
    nnn, order = var._resolve_stencil(None, 1, swarm.local_size)
    T = swarm._get_kdtree().interpolation_matrix(var._meshVar.coords_nd, nnn=nnn, p=2, order=order,
                                                 amplification_limit=limit).tocsr()
    return T, np.asarray(abs(T).sum(axis=1)).ravel()


def emptied(dim, cell):
    if dim == 2:
        mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=cell, qdegree=3)
        vel = [0.7, -0.7]
    else:
        mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0, 0.0), maxCoords=(1.0, 1.0, 1.0), cellSize=cell, qdegree=3)
        vel = [0.7, -0.7, 0.5]
    v = uw.discretisation.MeshVariable("v", mesh, dim, degree=1)
    v.data[:, :] = vel
    swarm = uw.swarm.Swarm(mesh)
    return mesh, v, swarm


if CASE == "identity":
    # scalar, vector and tensor proxies, 2-D and 3-D, after a step that empties corners
    for dim, cell in ((2, 0.1), (3, 0.25)):
        uw.reset_default_model()
        mesh, v, swarm = emptied(dim, cell)
        S = uw.swarm.SwarmVariable("S", swarm, 1, proxy_degree=2)
        V = uw.swarm.SwarmVariable("V", swarm, dim, proxy_degree=2)
        Tn = uw.swarm.SwarmVariable("T", swarm, (dim, dim), vtype=uw.VarType.TENSOR, proxy_degree=1)
        Ts = uw.swarm.SwarmVariable("Ts", swarm, (dim, dim), vtype=uw.VarType.SYM_TENSOR, proxy_degree=1)
        swarm.populate(fill_param=3)
        xy = np.asarray(swarm._particle_coordinates.data)
        rng = np.random.default_rng(1)
        for var in (S, V, Tn, Ts):
            var.data[...] = 1.0 + 0.5 * np.tanh((xy[:, :1] - 0.85) / 0.05) + 0.1 * rng.standard_normal(var.data.shape)
        swarm.advection(v.sym, cell)
        for var in (S, V, Tn, Ts):
            _, A = row_A(swarm, var, None)
            within = A <= LIM
            g = refresh(var, LIM)
            b = refresh(var, None)
            same = np.all(g[within] == b[within])
            pr = np.asarray(var.data)
            span = pr.max() - pr.min()
            emit(case=CASE, dim=dim, var=var.name, ncomp=int(g.shape[1]), rows=int(A.size),
                 past=int((~within).sum()), within_bit_identical=bool(same),
                 changed_within=int((g[within] != b[within]).any(axis=1).sum()),
                 max_out_gated=float(max(np.max(g - pr.max()), np.max(pr.min() - g)) / span),
                 max_out_plain=float(max(np.max(b - pr.max()), np.max(pr.min() - b)) / span))

elif CASE == "cache":
    # the cached proxy operator against a fresh gated operator after a move, a repopulate
    # and a deform; and the cache key carries the limit
    mesh, v, swarm = emptied(2, 0.1)
    S = uw.swarm.SwarmVariable("S", swarm, 1, proxy_degree=2)
    swarm.populate(fill_param=3)

    def check(label):
        nnn, order = S._resolve_stencil(None, 1, swarm.local_size)
        cached = swarm._proxy_interpolation_operator(S._meshVar, nnn, 2, order).tocsr()
        fresh = uw.kdtree.KDTree(np.asarray(swarm._particle_coordinates.data)).interpolation_matrix(
            np.asarray(S._meshVar.coords_nd), nnn=nnn, p=2, order=order, amplification_limit=LIM).tocsr()
        A = np.asarray(abs(cached).sum(axis=1)).ravel()
        _, Ap = row_A(swarm, S, None)
        emit(case=CASE, after=label, shape_eq=cached.shape == fresh.shape,
             equal=bool(cached.shape == fresh.shape and abs(cached - fresh).max() == 0),
             A_max=float(A.max()), past_plain=int((Ap > LIM).sum()))

    check("populate")
    swarm.advection(v.sym, 0.1)
    check("advection")
    swarm.repopulate() if hasattr(swarm, "repopulate") else None
    check("repopulate")
    X = np.asarray(mesh.X.coords).copy()
    with mesh._coord_mutation():
        mesh._deform_mesh(X + 0.02 * np.sin(np.pi * X[:, ::-1]))
    check("deform")
    # the key: a changed limit must not reuse the operator built under the old one
    nnn, order = S._resolve_stencil(None, 1, swarm.local_size)
    a = swarm._proxy_interpolation_operator(S._meshVar, nnn, 2, order)
    rbf_stencil.PROXY_AMPLIFICATION_LIMIT = 3.0
    b = swarm._proxy_interpolation_operator(S._meshVar, nnn, 2, order)
    rbf_stencil.PROXY_AMPLIFICATION_LIMIT = LIM
    emit(case=CASE, after="limit-change", reused=bool(a is b),
         A3=float(np.asarray(abs(b).sum(axis=1)).max()))

elif CASE == "edges":
    kd_pts = None
    # (a) a row that falls back twice: target far off a thin cluster, wide stencil thin too
    rng = np.random.default_rng(3)
    x = np.linspace(0.0, 1.0, 30)
    pts = np.column_stack([x, 1e-3 * rng.standard_normal(30)])
    vals = rng.uniform(0.0, 1.0, 30)
    kd = uw.kdtree.KDTree(pts)
    tgt = np.array([[0.5, 0.4], [0.5, 0.05], [0.5, 0.0]])
    for lim in (None, LIM):
        T = kd.interpolation_matrix(tgt, nnn=6, p=2, order=1, amplification_limit=lim).tocsr()
        A = np.asarray(abs(T).sum(axis=1)).ravel()
        out = T @ vals
        emit(case="twice", limit=lim, A=[float(a) for a in A], value=[float(o) for o in out],
             nnz=[int(T.getrow(i).nnz) for i in range(3)], vrange=[float(vals.min()), float(vals.max())])
    # (b) fewer particles than the stencil, (c) coincident particles, in a swarm proxy
    for label, P in (("four", np.array([[0.2, 0.2], [0.8, 0.25], [0.5, 0.8], [0.45, 0.5]])),
                     ("three", np.array([[0.2, 0.2], [0.8, 0.25], [0.5, 0.8]])),
                     ("coincident", np.repeat(np.array([[0.3, 0.3], [0.31, 0.3], [0.3, 0.31], [0.7, 0.7], [0.71, 0.69]]), 3, axis=0)),
                     ("line", np.column_stack([np.linspace(0.1, 0.9, 12), 0.5 + 1e-6 * np.arange(12)]))):
        uw.reset_default_model()
        mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=0.2)
        swarm = uw.swarm.Swarm(mesh)
        S = uw.swarm.SwarmVariable("S", swarm, 1, proxy_degree=1)
        swarm.add_particles_with_coordinates(P)
        xy = np.asarray(swarm._particle_coordinates.data)
        S.data[:, 0] = np.where(np.arange(len(xy)) % 2 == 0, 0.0, 1.0)
        try:
            g = refresh(S, LIM)
            b = refresh(S, None)
            emit(case="swarm-edge", label=label, n=int(len(xy)), finite=bool(np.isfinite(g).all()),
                 gated_range=[float(g.min()), float(g.max())], plain_range=[float(b.min()), float(b.max())])
        except Exception as e:
            emit(case="swarm-edge", label=label, error=repr(e)[:300])

elif CASE == "cost":
    for dim, cell in ((2, 0.02), (3, 0.08)):
        uw.reset_default_model()
        mesh, v, swarm = emptied(dim, cell)
        S = uw.swarm.SwarmVariable("S", swarm, 1, proxy_degree=2)
        swarm.populate(fill_param=3)
        swarm.advection(v.sym, cell)
        nnn, order = S._resolve_stencil(None, 1, swarm.local_size)
        kd = swarm._get_kdtree()
        C = np.asarray(S._meshVar.coords_nd)
        t = {}
        for lim in (None, LIM, None, LIM):
            t0 = time.perf_counter()
            T = kd.interpolation_matrix(C, nnn=nnn, p=2, order=order, amplification_limit=lim)
            t[lim] = time.perf_counter() - t0
        A = np.asarray(abs(kd.interpolation_matrix(C, nnn=nnn, p=2, order=order, amplification_limit=None)).sum(axis=1)).ravel()
        emit(case=CASE, dim=dim, particles=int(swarm.local_size), nodes=int(C.shape[0]),
             t_plain=t[None], t_gated=t[LIM], past=int((A > LIM).sum()))

if CASE == "fresh":
    # freshly populated swarms (no advection): how many rows pass the limit, and how
    # gated rows reproduce a linear field (widened fit = exact; inverse distance = not)
    for dim, cell, fill, pdeg in ((2, 0.1, 3, 2), (2, 0.05, 2, 2), (3, 0.25, 3, 2), (3, 0.25, 3, 1), (3, 0.15, 2, 2), (3, 0.15, 4, 1)):
        uw.reset_default_model()
        mesh, v, swarm = emptied(dim, cell)
        S = uw.swarm.SwarmVariable("S", swarm, 1, proxy_degree=pdeg)
        swarm.populate(fill_param=fill)
        Tg, Ag = row_A(swarm, S, LIM)
        Tp, Ap = row_A(swarm, S, None)
        X = np.asarray(swarm._particle_coordinates.data)
        N = np.asarray(S._meshVar.coords_nd)
        c = np.arange(1, dim + 1)
        lin, exact = X @ c + 0.3, N @ c + 0.3
        past = Ap > LIM
        eg = np.abs(Tg @ lin - exact)
        # boundary nodes: on any face of the unit box
        onb = np.any((N < 1e-9) | (N > 1 - 1e-9), axis=1)
        emit(case="fresh", dim=dim, cell=cell, fill=fill, proxy_degree=pdeg, rows=int(Ap.size),
             past=int(past.sum()), past_on_boundary=int((past & onb).sum()),
             gated_linear_exact=int((eg[past] < 1e-9).sum()), gated_max_lin_err=float(eg[past].max()) if past.any() else 0.0,
             A_plain_max=float(Ap.max()), A_plain_p99=float(np.percentile(Ap, 99)))
