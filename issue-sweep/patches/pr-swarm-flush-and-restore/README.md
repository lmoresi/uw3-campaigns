# #1355 + #1354 = PR #1357

Branch `bugfix/swarm-flush-and-restore-agreed`, head 55d7c4e4, on development 4d5e2f93 (#1356 merged in).
#1355 ruling (a), C1: an index write is collective; migration_control() allows uneven writes (flush takes the union of pending names on agreed exits); migration_disabled() stays rank-local by design.
#1354: apply_snapshot_payload checks before the rebuild.
H1: test_0121 fail-first cases hang on development fc1ac1f5 (np 2/3); at the head 8/8, test_0120 16/16, test_0122 4/4 under np 2, test_0874 69 passed.
Serial: 267 passed; wide 540 passed, 8 skipped, 5 xfailed (regression_wide.log).
