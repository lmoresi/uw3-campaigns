# Review: bugfix/unit-array-strict-offset at 2ab65959 (#1376 item 2, row 194)

Verdict: **ready to merge on green from this review**, with one Low.

Base for comparison: the branch's own base, e883f22f. Both trees are Python overlays on a build whose compiled sources and pixi.lock match 2ab65959. All runs on a 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

## Results
- test_0793 + test_1347: head 260 passed; base 26 failed, 234 passed (the 26 the commit names).
- Units test set (62 serial files + 2 parallel files, 1000+ tests), serial: head 984 passed, 0 failed; base 26 failed, all of them in test_0793/test_1347.
- Same set at np 2, file by file, head and base: the two parallel files pass on both. Every other non-zero exit (failures in test_0012, 0742, 0743, 0753, 0815; timeouts in 0114, 0760, 0805, 1064) is identical on head and base. Those are serial tests with no mpi marker, which are not built for np 2 (e.g. crossed collectives in test_0114's swarm save). There is no difference that this branch introduced.
- Units probe, 32 rows, no references and with references, np 1 and np 2. The outcome is the same on every rank:
  - plain 0: km + 0, 0 + km, km - 0.0, 0 - km, np.float64(0) - km, 0 - delta_degC are accepted with units kept. 0 - degC, km + 1, 1 - km, km + nan, degC + 1e-300 and km + zeros(2) are refused.
  - mixed unit, same dimension: km + q(500 m) gives 1.5 km. degF - q(20 degC) gives delta_degF [0, 18]. degC - q(68 degF) gives delta_degC [0, 10]. degC + q(9 delta_degF) gives 25 degC. K - q(68 degF) gives 12.33 delta_degF. degR - q(20 degC) gives 6.85 delta_degC. Point - absolute (degR), difference - point and point + point across scales are refused.
  - wrong dimension: degC -/+ km or m, K - km, delta_degC + s, km - q(20 degC), km + pint 20 degC, km + s-array and q(20 degC) - km-array are all refused.
  - base gets 12 of these wrong, among them K - q(68 degF) giving 6.85 labelled kelvin, degC - 5 degR giving 290.37 delta_degC, and delta_degF - q(20 degC) giving -526.67.

## Low
- A plain 0 beside an array on an offset scale is still refused: `degC_array + 0`, `0 + degC_array` and `degC_array - 0` raise "a sum of an array in degree_Celsius, an offset unit, is refused ...". This was the same before (not a regression). But the commit message says "A plain 0 is now accepted in + and - beside an array with units", and np.where/np.clip already read the same 0 as 0 degC. The message also reads as if every sum is refused, when degC + q(5 delta_degC) works. Either accept T +/- 0 as T (0 read as a zero difference, matching where/clip), or say in the message that 0 is accepted except beside a point, and that a difference must be given as delta_degC.

Logs: runs/2026-12-11-offset (H1, hyperion); probe probe/units_probe.py.
