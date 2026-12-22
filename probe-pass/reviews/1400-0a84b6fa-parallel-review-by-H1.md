# #1400 at 0a84b6fa (Fixes #1398): parallel review

Verdict: **CHANGES** (one Medium; the rest is better than development or unchanged).

Build: Python overlays on a build whose compiled sources match (0a84b6fa and development abbe2746 compile identically). Runs on a 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

## Results
- tests/parallel/test_1398: 4/4 at np 2 and np 3, 3 runs each. On the development library, the same file times out at np 2 and np 3 (the hang the PR describes).
- 25 other swarm/proxy parallel files at np 2: 25/25 on head and development.
- Asymmetry probe (runs/2026-12-11-pr1400/probe/asym.py). A nodal proxy is read fresh, then made stale on some ranks, and the swarm (or the variable) is dropped on some ranks. Each case was evaluated with global_evaluate on every rank, evaluate on every rank, and evaluate on rank 0 alone. Results at np 2; np 3 is the same on head.

| case | head global | head evaluate, all | head evaluate, rank 0 | dev global | dev evaluate, all | dev evaluate, rank 0 |
|---|---|---|---|---|---|---|
| A swarm gone on rank 0, stale everywhere | refused, all | hang | refused | hang | hang | hang |
| B swarm gone on rank 0, stale on rank 1 only | hang | hang | hang | hang | hang | hang |
| C swarm gone on rank 0, stale on rank 0 only | refused, all | hang | refused | hang | hang | hang |
| D variable gone on rank 0, stale everywhere | refused, all | hang | refused | hang | hang | hang |
| E swarm gone everywhere, stale on rank 1 only | refused, all | **hang** | hang | answers 1.0 (stale) | **answers 1.0 (stale)** | hang |

## Medium (the change needed)
- evaluate's refusal is rank-local, but evaluate itself is not rank-local once it reads a swarm proxy: it calls _sync_swarms_read_by ("on every rank together"), and _evaluate_nd waits on the other ranks. So where the orphan-and-stale state differs by rank, the refusing ranks stop and the others wait for ever.
- In case E this turns development's answer (stale, silently) into a hang. E is the ordinary way to drop a swarm (on every rank), with the particles changed on only some ranks before it went. The same holds at np 3.
- Suggested fix: agree the refusal in evaluate as global_evaluate does (gather the orphaned names), since evaluate already waits on every rank there. The "evaluate on the stale rank alone" contract then needs restating: on development, evaluate on one rank alone already hangs in every one of these cases.

## Rows (not this PR)
- Case B (the swarm gone on some ranks while the proxy is stale only on ranks where it is alive) hangs on development and on the head, with every call. The live ranks enter the agreed refresh and the others skip it.
- A solver reading an orphaned stale proxy: a Stokes body force rho*g with rho changed 1 -> 3 and the swarm then dropped solves silently with the last projection (|v| ratio 1.000 where 3.000 is meant; the control with the swarm kept gives 3.000). This is the same on development. Values are stale, not zero.

## Delta at d564a287: READY (ready to merge on green from this review)

Fresh build (the .pyx changed). Identity checked: the compiled solver module carries `_refuse_proxies_never_refreshed`, and the installed swarm.py matches the tree.

- tests/parallel/test_1398: 16/16 at np 2 (5 runs) and np 3 (4 runs).
- Serial test_1398 run under np 2: 12/12, including the two Stokes cases.
- Asymmetry probe: every case refused on every rank, no hang, at np 2 and np 3, through both global_evaluate and evaluate on every rank.

| case | global_evaluate | evaluate, every rank |
|---|---|---|
| A swarm gone on rank 0, stale everywhere | refused, all | refused, all |
| B swarm gone on rank 0, stale on rank 1 only | refused, all | refused, all |
| C swarm gone on rank 0, stale on rank 0 only | refused, all | refused, all |
| D variable gone on rank 0, stale everywhere | refused, all | refused, all |
| E swarm gone everywhere, stale on rank 1 only | refused, all | refused, all |

  The Medium (E) and the case-B row are fixed. evaluate on rank 0 alone is now documented as collective when it reads a proxy, so that call is no longer a case.
- Solver probe at np 2:
  - with the swarm kept, rho 1 -> 3 solves with a velocity ratio of 3.000;
  - with the swarm dropped while the proxy was up to date, it solves with that projection (ratio 1.000), as intended;
  - with rho changed and then the swarm dropped, the solve is refused on every rank.
  The solver row is fixed for body force, natural BCs and constitutive parameters; other solver terms are not checked, as the PR states.
- The new allgather runs on every solve that reads a swarm proxy. Parallel files touching swarms, Stokes, rotated free slip, Nitsche or a body force (94 files) at np 2: head 93/93 pass, development 93/93; test_1398 does not exist on development.

## Delta at 8b598a50: READY (ready to merge on green from this review)

Python-only change since d564a287, so this ran as an overlay of 8b598a50's swarm.py on the d564a287 fresh build.

- tests/parallel/test_1398: 20/20 at np 2 and np 3, 3 runs each. Serial test_1398 run under np 2: 16/16.
- New case F (the variable made inside a function, only its symbol kept, the swarm alive), at np 2 and np 3, through both evaluators:
  - particles mirrored across ranks in migration_control: refused on every rank;
  - a migration that moves nothing: refused on every rank (the documented side effect);
  - no migration: answers its fitted projection (global_evaluate gives exactly x = 0.2 and 0.8).
- Cases A–E: still refused on every rank at np 2 and np 3, through both evaluators.
- Swarm._population_generation is the same on every rank after each event, at np 2 and np 3: populate, migration_control with and without moves, add_particles_with_coordinates on one rank or all, and migrate(). So the agreed decision cannot split.
- Swarm and Stokes parallel set (93 files) at np 2: head 93/93, development 93/93.
