"""Compare two p155 runs stage by stage: python p155_compare.py <OUT> np1 np2

For each stage file present in both, and each DM part in it, reports whether
the vertex and cell sets agree, and if not: the counts, how many vertices of
each run have no partner in the other, the largest distance from such a
vertex to the other run's nearest vertex, and where they are (radius range,
for the annulus). The first stage that differs is printed last as the answer.
The fill files are compared by their ring start and order and their extra points.
"""
import glob
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

out, a, b = sys.argv[1], sys.argv[2], sys.argv[3]
first = None
for fa in sorted(glob.glob(os.path.join(out, a, "[0-9]*.npz"))):
    name = os.path.basename(fa)
    fb = os.path.join(out, b, name)
    if not os.path.exists(fb):
        print(f"{name}: missing in {b}")
        continue
    A, B = np.load(fa), np.load(fb)
    parts = sorted({k.rsplit("_", 1)[0] for k in A.files})
    for part in parts:
        va, vb = A[f"{part}_verts"], B[f"{part}_verts"]
        ca, cb = A[f"{part}_cells"], B[f"{part}_cells"]
        same_v = va.shape == vb.shape and np.array_equal(va, vb)
        same_c = ca.shape == cb.shape and np.array_equal(ca, cb)
        if same_v and same_c:
            print(f"{name} {part}: same ({len(va)} verts, {len(ca)} cells)")
            continue
        da, _ = cKDTree(vb).query(va)
        db, _ = cKDTree(va).query(vb)
        tol = 1e-9 * float(np.ptp(np.vstack([va, vb]), axis=0).max())
        only_a, only_b = va[da > tol], vb[db > tol]
        r = np.hypot(*np.vstack([only_a, only_b]).T) if len(only_a) + len(only_b) else []
        print(f"{name} {part}: DIFFERS verts {len(va)}/{len(vb)} cells {len(ca)}/{len(cb)}; "
              f"unpartnered {len(only_a)} in {a}, {len(only_b)} in {b}; "
              f"max move {max(da.max(initial=0), db.max(initial=0)):.6g}; "
              + (f"radius {np.min(r):.6g}-{np.max(r):.6g}" if len(r) else "same vertices, cells differ"))
        if first is None:
            first = (name, part)
for fa in sorted(glob.glob(os.path.join(out, a, "fill_*.npz"))):
    stem = os.path.basename(fa).split("_r")[0]
    fbs = glob.glob(os.path.join(out, b, stem + "_r*.npz"))
    if not fbs:
        continue
    A, B = np.load(fa), np.load(fbs[0])
    same_ring = np.array_equal(A["ring_xy"], B["ring_xy"])
    same_set = (A["ring_xy"].shape == B["ring_xy"].shape and np.array_equal(
        np.unique(A["ring_xy"], axis=0), np.unique(B["ring_xy"], axis=0)))
    same_extra = A["extra"].shape == B["extra"].shape and np.allclose(A["extra"], B["extra"])
    print(f"{stem}: ring order {'same' if same_ring else 'DIFFERS'}, ring set "
          f"{'same' if same_set else 'DIFFERS'}, extra points "
          f"{'same' if same_extra else 'DIFFER'} ({len(A['extra'])}/{len(B['extra'])})")
print("FIRST DIFFERENCE:", first)
