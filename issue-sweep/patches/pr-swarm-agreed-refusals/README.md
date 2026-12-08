# UNFILED 168: swarm and checkpoint refusals agreed across ranks = PR #1356

Branch `bugfix/swarm-refusals-agreed-across-ranks`, head fbc1579c, merged with development at 17205183 (after #1351, #1353).
Patches: tests first (f736d122), the fix (ba8d25de), review round 1 (0a485602), fixture faults from the np 2/3 run (913ea4fa), review round 2 (fbc1579c).
`collective_raise` moved from fault_contact to underworld3.mpi (C1's ruling).
H1 np 2/3: test_0120 16/16 at fbc1579c; every case fails alone on e5fee280 (13 hang, 3 wrong raise); case 13 fails on ba8d25de; test_0874 np 2: 69 passed.
Serial: 263 passed (swarm + snapshot + 0003/0007/0010/0112/0119/0120); wide 536 passed, 8 skipped, 5 xfailed at 0a485602 (regression_wide.log).
Filed from the review: #1354 (refused in-memory restore leaves the swarm rebuilt), #1355 (flush pending set differs by rank).
