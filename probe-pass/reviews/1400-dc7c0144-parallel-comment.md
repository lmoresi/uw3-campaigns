**Parallel review (np 2/3) of dc7c0144 — ready to merge on green from this review.**

Fresh build of dc7c0144, identity checked (the compiled solver module carries `_input_expressions` and the agreed proxy check; installed `swarm.py` matches the tree). Development 3e864c0c for comparison. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- The `.pyx` merge resolution keeps the check's reach: `_refuse_proxies_never_refreshed` sits at the end of `_check_expression_meshes` with no early return before it, the expressions now come from `_input_expressions()` (the same collection as the inline code at 8b598a50), and the function is still called once, from `_build`. Behaviourally the same on both heads: a Stokes body force reading an orphaned stale proxy is refused on every rank; a fresh-when-dropped proxy solves with its projection.
- `tests/parallel/test_1398`: 22/22 at np 2 and np 3, three runs each (including the new `swarm.coords =` cases with both evaluators). Serial `test_1398` under np 2: 24/24.
- Orphan/stale asymmetry cases (the swarm or the variable gone on some ranks, the proxy behind on some ranks; five layouts), through `global_evaluate` and through `evaluate` on every rank: refused on every rank at np 2 and np 3, no hang. A variable made in a function with its swarm alive: refused after a migration that moves particles or none; answers its projection when nothing migrated.
- 94 parallel files touching swarms, Stokes, rotated free slip or a body force, at np 2: 94/94 on the head and on development.

Not changed by this PR, as stated in its body: a Poisson source `f` or a projected function that reads an orphaned stale proxy still solves with the stale projection (the same at 8b598a50). A row, not a blocker.
