"""#1368: the cost of one distance fill, now paid at every geometry change.

Times Surface._compute_distance_field (the fill made at discretize(),
set_control_points, deform_vertices and a mesh change) on 2-D and 3-D meshes.
Params: -uw_dim 2|3, -uw_cell (cellSize), -uw_repeats.
"""
import time
import numpy as np
import underworld3 as uw

params = uw.Params(uw_dim=2, uw_cell=0.02, uw_repeats=5)
dim, cell, repeats = int(params.uw_dim), float(params.uw_cell), int(params.uw_repeats)

if dim == 2:
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0., 0.), maxCoords=(1., 1.), cellSize=cell)
    trace = np.array([[0.1, 0.2], [0.35, 0.45], [0.6, 0.55], [0.9, 0.8]])
else:
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0., 0., 0.), maxCoords=(1., 1., 1.), cellSize=cell)
    xs, ys = np.meshgrid(np.linspace(0.1, 0.9, 6), np.linspace(0.1, 0.9, 6))
    trace = np.column_stack([xs.ravel(), ys.ravel(), 0.5 + 0.1 * xs.ravel() - 0.05 * ys.ravel()])

fault = uw.meshing.Surface("fill_cost", mesh, trace)
t0 = time.perf_counter(); fault.discretize(); t_first = time.perf_counter() - t0
times = []
for k in range(repeats):
    t0 = time.perf_counter(); fault._compute_distance_field(); times.append(time.perf_counter() - t0)
nodes = uw.mpi.comm.allreduce(mesh.X.coords.shape[0])
t_med = uw.mpi.comm.allreduce(float(np.median(times)), op=uw.MPI.MAX)
uw.pprint(f"RES dim {dim} cell {cell} nodes(sum over ranks) {nodes} surface vertices {fault.n_vertices} "
          f"first discretize+fill {t_first:.4f} s, refill median {t_med:.4f} s (max over ranks), np {uw.mpi.size}")
