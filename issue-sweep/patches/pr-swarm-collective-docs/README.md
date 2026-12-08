# UNFILED 167: say which public swarm methods are collective

Branch `docs/swarm-collective-methods` (pushed), head a26b97c9, on #1349's f722cdd9; opens against development after #1349 merges.
Three commits: test_0119 (fails 12/13 on the base), the docstrings and marks, the review fixes (functools.update_wrapper in mpi.py; signature case fails before it).
Serial: swarm + snapshot + test_0119 197 passed; decorator/selective_ranks tests 129 passed; 54 swarm-using files 454 passed, 8 skipped, 5 xfailed (regression_wide.log).
Side finding from the review = UNFILED 168 (rank-local raises before collectives), routed by C1.
