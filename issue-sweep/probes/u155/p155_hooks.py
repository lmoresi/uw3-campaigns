"""UNFILED 155 probe: a partition-independent mesh signature at each stage of
the 2-D ribbon placement, so runs at np 1, 2 and 3 can be compared stage by
stage. The first stage whose output differs between rank counts is the step
that depends on the partition.

Use it in front of any driver, unchanged:

    P155_OUT=<dir> P155_TAG=np2 mpirun -n 2 python -c \
        "import p155_hooks, runpy, sys; sys.argv = ['driver.py', *ARGS]; \
         runpy.run_path('driver.py', run_name='__main__')"

(with this directory on PYTHONPATH). Environment:

- P155_OUT   output directory (one file per stage, written by rank 0)
- P155_TAG   run tag, e.g. np1 / np2 / np3
- P155_STOP  if "1", stop the job after the first add_fault returns

Each stage writes ``<OUT>/<TAG>/<NN>_<stage>.npz`` holding, for every DM of
the stage (the finest mesh and each level of its tail):

- ``verts``: every vertex, rounded to 1e-9 of the coordinate extent, unique
  and sorted (ghost copies collapse);
- ``cells``: each cell as the sorted indices of its vertices in ``verts``,
  unique and sorted;
- ``sha``: sha256 of both.

Nothing here depends on the partition or the numbering, so equal stages
give equal files at every rank count. ``p155_compare.py`` diffs two tags.
The gmsh fills also record their inputs and outputs (``fill_*`` files, one
per call, from the rank that runs it).
"""
import hashlib
import os

import numpy as np

import underworld3 as uw
from underworld3.discretisation import Mesh
from underworld3.utilities import addon_partition, place_surface

OUT = os.path.join(os.environ.get("P155_OUT", "p155_out"),
                   os.environ.get("P155_TAG", f"np{uw.mpi.size}"))
STOP = os.environ.get("P155_STOP", "0") == "1"
_count = [0]


def _dm_signature(dm):
    """(verts, cells) gathered to rank 0, partition- and numbering-free."""
    comm = dm.getComm().tompi4py()
    vS, vE = dm.getDepthStratum(0)
    cS, cE = dm.getHeightStratum(0)
    dim = dm.getCoordinateDim()
    X = dm.getCoordinatesLocal().array.reshape(-1, dim)[: vE - vS]
    cells = []
    for c in range(cS, cE):
        pts = dm.getTransitiveClosure(c)[0]
        cells.append(sorted(int(p - vS) for p in pts if vS <= p < vE))
    cell_xy = [X[c] for c in cells]
    gathered = comm.gather((X, cell_xy), root=0)
    if comm.rank != 0:
        return None
    allX = np.vstack([g[0] for g in gathered if len(g[0])])
    extent = float(np.ptp(allX, axis=0).max()) or 1.0
    q = 1e-9 * extent

    def key(P):
        return np.round(np.asarray(P) / q).astype(np.int64)

    verts = np.unique(key(allX), axis=0)
    index = {tuple(v): k for k, v in enumerate(verts)}
    cell_set = set()
    for _X, cxy in gathered:
        for P in cxy:
            cell_set.add(tuple(sorted(index[tuple(v)] for v in key(P))))
    cells_arr = np.array(sorted(cell_set), dtype=np.int64)
    sha = hashlib.sha256(verts.tobytes() + cells_arr.tobytes()).hexdigest()
    return verts * q, cells_arr, sha


def _mesh_dms(obj):
    """[(name, dm)] for a Mesh (finest plus its tail levels) or a bare DM."""
    if not isinstance(obj, Mesh):
        return [("dm", obj)]
    out = [("finest", obj.dm)]
    try:
        _base, static, addon = addon_partition._levels_of(obj)
        out += [(f"static{k}", m.dm) for k, m in enumerate(static)]
        out += [(f"addon{k}", m.dm) for k, m in enumerate(addon)]
    except Exception as err:          # a level list that is not there yet
        uw.pprint(f"[p155] levels unavailable: {err}")
    return out


def record(stage, obj):
    _count[0] += 1
    name = f"{_count[0]:02d}_{stage}"
    data, lines = {}, []
    for part, dm in _mesh_dms(obj):
        sig = _dm_signature(dm)
        if sig is not None:
            verts, cells, sha = sig
            data[f"{part}_verts"] = verts
            data[f"{part}_cells"] = cells
            lines.append(f"{part}: {len(verts)} verts {len(cells)} cells {sha[:16]}")
    if uw.mpi.rank == 0:
        os.makedirs(OUT, exist_ok=True)
        np.savez_compressed(os.path.join(OUT, name + ".npz"), **data)
        print(f"[p155] {name}: " + "; ".join(lines), flush=True)


def _wrap(module, fname, stage, out_of=lambda r: r):
    real = getattr(module, fname)

    def wrapped(*args, **kwargs):
        record(f"{stage}_in", args[0])
        result = real(*args, **kwargs)
        record(f"{stage}_out", out_of(result))
        return result

    setattr(module, fname, wrapped)


_wrap(addon_partition, "partition_addon", "partition_addon")
_wrap(place_surface, "place_thin_volume", "place_thin_volume", out_of=lambda r: r[0])

_real_add_fault = Mesh.add_fault


def _add_fault(self, *args, **kwargs):
    record("add_fault_in", self)
    result = _real_add_fault(self, *args, **kwargs)
    record("add_fault_out", result)
    if STOP:
        uw.pprint("[p155] stopping after add_fault (P155_STOP=1)")
        raise SystemExit(0)
    return result


Mesh.add_fault = _add_fault

_real_fill = place_surface._gmsh_fill_2d
_fills = [0]


def _fill(Xall, ring, chain, *args, **kwargs):
    # rank-local: the rank that runs the fill writes its inputs and outputs
    _fills[0] += 1
    os.makedirs(OUT, exist_ok=True)
    result = _real_fill(Xall, ring, chain, *args, **kwargs)
    try:
        tris, extra = result
        Xa = np.asarray(Xall)
        np.savez_compressed(
            os.path.join(OUT, f"fill_{_fills[0]:02d}_r{uw.mpi.rank}.npz"),
            ring_xy=Xa[np.asarray(ring, dtype=int)],
            chain_xy=(Xa[np.asarray(chain, dtype=int)] if chain is not None and len(chain)
                      else np.zeros((0, Xa.shape[1]))),
            extra=(np.asarray(extra) if extra is not None else np.zeros((0, Xa.shape[1]))),
            n_tris=(len(tris) if tris is not None else -1))
    except Exception as err:          # the record must never change the run
        print(f"[p155] fill record skipped on rank {uw.mpi.rank}: {err}", flush=True)
    return result


place_surface._gmsh_fill_2d = _fill
uw.pprint(f"[p155] hooks installed; writing to {OUT}")
