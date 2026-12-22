**Parallel review (np 2/3/4) of 8f9d3095 — ready to merge on green from this review.**

Python only on development 026a3ac8's compiled sources, so run as an overlay on a build with matching compiled sources; development 026a3ac8 for comparison. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- `tests/test_1403` serial: 20/20. `tests/parallel/test_1403`: 9/9 at np 2, 3 and 4, three runs each. This includes the two 4-particle clusters, smaller than the stencil (which the rank-independent stencil size fixes), and the isolated-particle case.
- Nodal proxy with `proxy_empty` against np 1, node by node: 18 random-band settings (Poisson scatter, three densities down to about 0.5 particles per triangle, two band widths, radius 0.08). Every node is bit-identical at np 2, 3 and 4.
- Default proxies (no `proxy_empty`), nodes and cells, degree 1 and 2, populated and sparse swarms: SHA-256 identical to development at np 1, 2 and 3.
- 27 parallel test files touching swarms and proxies at np 2: 27/27 on the head and on development.
