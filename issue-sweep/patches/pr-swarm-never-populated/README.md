# UNFILED 165: Swarm.migrate on a never-populated swarm

Branch `bugfix/swarm-migrate-with-no-particles` = PR #1349, head f722cdd9 (review fixes), on development df079a50.
Three commits: test_0118 (947b0955, fails 4/4 on development), the fix (f88e1b02, H1 passed np 2/3), the review fixes (f722cdd9, np 2/3 rerun pending). Review record: REVIEW.md.

For H1 at np 2 and 3:
- `mpirun -n 2 python -m pytest --with-mpi tests/parallel/test_0118_swarm_populated_on_some_ranks_parallel.py` (and -n 3)
- the reductions reproducer cases A-F (repro_165_partial.py) on this head
- `tests/test_0116_swarm_never_populated.py` and `tests/test_0118_swarm_migrate_with_no_particles.py` under mpirun -n 2

Serial on the laptop: swarm files + snapshot files 159 passed; 54 other swarm-using files 454 passed, 8 skipped, 5 xfailed (regression_wide.log).
