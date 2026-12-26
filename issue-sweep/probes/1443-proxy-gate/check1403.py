"""In test_1403's sparse-band fixture: the gated nodes (whole 6-stencil inside the radius,
amplification past 10), how many still reproduce the linear field (widened fit), and do the
rest lie within their own 6 particles' range?"""
import sys, numpy as np
sys.path.insert(0, sys.argv[1] + "/tests")
import underworld3 as uw
from underworld3.utilities import rbf_stencil
import test_1403_swarm_proxy_empty as t
print("uw3:", uw.__file__)
uw.reset_default_model()
mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=1.0 / 16, regular=False)
points, _ = t.band_points(mesh, t.diagonal_band)
swarm, var = t.nodal_swarm(mesh, points, proxy_empty=t.EMPTY, proxy_empty_radius=t.RADIUS)
nodes, values = t.proxy_by_node(var)
d = np.linalg.norm(nodes[:, None, :] - points[None, :, :], axis=2)
ds = np.sort(d, axis=1)
full = ds[:, 5] <= t.RADIUS
nb = np.argsort(d, axis=1)[:, :6]
w, _ = rbf_stencil.linear_exact_weights(nodes, points[nb])
gated = full & (np.abs(w).sum(axis=1) > rbf_stencil.PROXY_AMPLIFICATION_LIMIT)
fp = t.field(points)
exact = np.abs(values - t.field(nodes)) < 1e-8
lo, hi = fp[nb].min(axis=1), fp[nb].max(axis=1)
inown = (values >= lo - 1e-12) & (values <= hi + 1e-12)
print("full", int(full.sum()), "gated", int(gated.sum()), "gated exact", int((gated & exact).sum()),
      "gated not exact but within own 6", int((gated & ~exact & inown).sum()),
      "gated neither", int((gated & ~exact & ~inown).sum()))
