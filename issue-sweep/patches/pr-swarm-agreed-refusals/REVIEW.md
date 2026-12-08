## Adversarial review record

Two rounds, each by a fresh reviewer given the diff, before this PR opened.

### Round 1 (on ba8d25de)

Fixed in 0a485602:
- **Swarm construction became collective.** `Swarm.__init__` builds its own variables through `SwarmVariable(_register=True)`, so every `Swarm(mesh)` made verdict exchanges. A swarm built on some ranks only would have waited for the others. It now skips the agreement for those variables, since no rank can hold a particle yet. `test_0120_building_a_swarm_needs_no_agreement` fails before the fix. A user's `SwarmVariable` stays agreed, and its docstring says it is collective.
- **Missed sites with the same shape, now agreed:**
  - the coordinate-array check in both add methods (`np.array([])` has shape `(0,)`);
  - `Swarm.read_timestep`'s read;
  - the snapshot wrapper read;
  - `Mesh.apply_snapshot_payload`'s shape checks.
- **`SwarmVariable.read_timestep` checked the files on every rank** although only rank 0 reads them. That refused reads that need the files on rank 0 only. Only rank 0 checks and reads now, and its read failures are agreed.
- **Test gaps:**
  - `_raised_everywhere` did not assert one class and one text on every rank;
  - the fixture's rank-0-only assertion was rank-local and could hang.

Filed, not fixed here:
- #1355: the flush's pending set differs by rank before a collective proxy update.
- #1354: a refused in-memory swarm restore leaves the swarm rebuilt.

Left as is, with the reasons given in the PR body:
- the `disable=True` exit's rank-local flush raise;
- the duplicate-name check.

### Round 2 (on 0a485602)

Fixed in 913ea4fa and fbc1579c:
- **Two fixture faults** (also found by the np 2/3 run):
  - a collective helper called on rank 0 only;
  - a mesh payload missing `captured_mesh_version`.
- **Test gaps, now covered by four new cases:**
  - nothing pinned the reader-only file check;
  - rank 0's read failing after the files are found;
  - the migrating global add;
  - the mesh coordinate-shape check.
- **The dtype-mismatch warning** was inside the read's `try`. Under an error filter, it was reported as a read failure on every rank.
- **The rank-count check in `read_snapshot`** reads the wrapper per rank. It is now agreed with the read.
- **The serial test's docstring** suggested a swarm built on some ranks only is safe to keep. It is registered with the model and numbered on those ranks only. The docstring now claims only that construction makes no exchange.

Not changed:
- A refused `Mesh.apply_snapshot_payload` still leaves the coordinates moved, as before this PR.
- Rebuilt `OSError` subclasses carry no `errno` or `filename`, and `_read_failure` names both files when only one failed. Both are cosmetic.

No rank-asymmetric path to a `collective_raise` was found in either round.

Underworld development team with AI support from Claude Code
