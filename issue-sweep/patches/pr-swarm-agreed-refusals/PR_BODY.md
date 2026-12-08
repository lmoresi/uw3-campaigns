Several swarm and checkpoint calls checked a condition that can differ from rank to rank, raised on the rank that saw it, and left the other ranks to go on into a collective step and hang. Each such check now computes its verdict on every rank and agrees it with `uw.mpi.collective_raise`, which raises the first failing rank's error, with the same class and text, on every rank. This is the pattern #1349 used for the never-populated swarm.

`collective_raise` moves from `utilities/fault_contact._collective_raise` to `underworld3/mpi.py`, beside `collective_operation`, as a public helper. `fault_contact` keeps the private name as an import, so its callers are unchanged. The verdict site string is now `mpi.collective_raise`.

## Sites swept

Agreed in this PR:

| Site | Condition that differs by rank |
|---|---|
| `SwarmVariable.__init__`, `Swarm.populate`, `Swarm.add_variable` | the swarm holds particles on some ranks only |
| `Swarm.add_particles_with_coordinates`; `add_particles_with_global_coordinates` with `migrate=True` | a rank's coordinate array is not `(n, cdim)`, e.g. `np.array([])`, of shape `(0,)` |
| `Swarm.write_timestep` | output directory missing or not writable (a file system that is not shared) |
| `SwarmVariable.read_timestep` | rank 0, which alone reads, cannot find or read the files; the check used to run on every rank and refused reads that need the files on rank 0 only |
| `Swarm.read_timestep` with `migrate=True` | the file is missing or unreadable on some ranks |
| `disk_snapshot.read_snapshot` | the wrapper is unreadable, or records a different rank count, or the bulk directory is missing, on some ranks |
| `Swarm.apply_snapshot_payload` | coordinate-field shape; variable extras, absent or shape mismatch, now all checked before any variable is written |
| `Mesh.apply_snapshot_payload` | coordinate shape, before the collective move; variable absent or gvec shape, with every variable synced and checked before any is written (after the coordinates have moved, as before) |
| `Swarm._flush_pending_petsc_sync` | cached rows no longer match the particle count; agreed when called from `migrate`, `repopulate` or a `migration_control` exit that migrates |

`Swarm.__init__` builds its own variables before any rank can hold a particle, so it skips the agreement: building a swarm stays free of communication. Creating a user `SwarmVariable` is now collective, and its docstring says so.

Uniform on every rank, so no change was needed:
- the weak-reference checks;
- the mesh-dimension and filename-suffix checks;
- the `snapshot.py` checks;
- `_read_state_bearer_into`;
- `extract_var_via_bridge`.

Already agreed before this PR: the disk sidecar checks (#974, `_agreed_problem`).

Left as they are:
- **A `migration_control(disable=True)` exit** still raises a flush mismatch on its own rank. That context need not be entered on every rank, so it cannot agree.
- **The duplicate-name `ValueError` in `SwarmVariable.__init__`** stays rank-local. It differs between ranks only if a variable held in a reference cycle is collected on some ranks.
- **Filed as #1355:** the flush's pending set can differ between ranks, and packing an `IndexSwarmVariable` updates its proxy collectively.
- **Filed as #1354:** the in-memory swarm restore refuses only after it has rebuilt the particles.

## Tests

`tests/parallel/test_0120_swarm_refusals_agreed_parallel.py` (np >= 2, tier B) has 16 cases: one or more per agreed site, plus one that a file missing on a rank that does not read it is no refusal. Each case fakes the condition on one rank and asserts that every rank raises one class with one text. At np 2 and 3 on a Linux server, at fbc1579c: 16 passed on every rank. On the code before this PR (e5fee280), each case run alone fails at np 2, and the first twelve also at np 3:
- 13 hang;
- 3 raise on some ranks only (`SwarmVariable` and `add_variable` raise a PETSc error 83 on the other ranks; the swarm payload case raises on one rank only).

The case for a file missing on a rank that does not read it also fails at ba8d25de, where every rank checked the files. `test_0874` (parallel, np 2) passes after the helper move: 69 passed, 1 skipped.

`tests/test_0120_building_a_swarm_needs_no_agreement.py` (serial, tier B) fails before the construction fix: `Swarm()` made a verdict exchange.

Serial on macOS: the swarm and snapshot set, `test_0003`/`0007`/`0010`, and the 54 swarm-using files plus the fault-contact files pass: 536 passed, 8 skipped, 5 xfailed, at 0a485602.

Tolerances and coordinate matches: none. The cases compare exception classes and message text only.

Underworld development team with AI support from [Claude Code](https://claude.com/claude-code)
