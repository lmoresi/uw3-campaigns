# UNFILED 107: rule (B) as a classifier, against the shift rule

UNFILED 107 (refuse an offset-temperature point used in a way that depends on the
temperature scale) went to six rounds on an algebraic shift test. The test passes
when shifting every temperature by s changes the expression by exactly 0 (a
difference) or s (a temperature). Each round's fix to the algebra opened a new
blow-up or budget edge. Before choosing between (A), merging UNFILED 74 alone and
deferring 107, and (B), a structural rule, the structural rule was measured on the
rows the six rounds had built up. This directory holds that measurement.

**Rule (B):** an offset point (degC, degF) may appear only
- (i) on its own as the whole value, or
- (ii) as one side of a direct two-term difference with another point of the same
  offset unit, anywhere in the expression tree.

Everything else is refused, with the rewrite `k*(Tf - T0)` or `.to("K")` suggested.
Two variants were measured:
- *strict*, as stated;
- *fields*, where a temperature field may also pair with a point.

## Files

- `rule_b.py`: the 113 rows, the ground truth, and both variants of (B). Run it with
  any Python that has SymPy: `python -I rule_b.py > rule_b_table.md`.
- `rule_b_table.md`: its output. Each row gives the form as written, the tree as
  SymPy builds it, the truth, and each variant's verdict.

## Rows and ground truth

The rows are test_0799's taken and refused tables, the review's round-3 to round-6
rows (the adversarial table, the false-refusal battery, the VEP cases), and forms
with fields in K, in degC and without units.

Each form is built from plain SymPy symbols as a user would write it. A named
expression is a SymPy Symbol, so SymPy simplifies these trees the same way it
simplifies named ones.

The truth is the shift rule, sampled with exact rationals. A form is taken if, in
some reading, the change is exactly 0, or exactly s with every kelvin quantity
shifting. The readings are kelvin constants and kelvin fields each shifting or
fixed, and fields without units either way. Points are drawn over -100 to 600, so
conditions such as `T > 25` are crossed.

## Result (2026-11-29)

| Variant | Right | Correct forms refused | Wrong forms taken |
|---|---|---|---|
| (B) strict | 62 of 113 | 51 | 0 |
| (B) fields | 73 of 113 | 39 | 1: `(1 + b*TfK)*(TfK - T0)`, a kelvin field used absolutely outside the difference |

The 39 correct forms that (B)-fields refuses, grouped by whether its rewrite helps:
- 9 forms that were already written as `k*(T2 - T1)` with a numeric k: `2*(T2 - T1)`,
  `(T2 - T1)/1300`, `exp(-(T2 - T1)/1000)`, `tanh((T2 - T1)/10)`, and the VEP yield
  `0.3 + 1e-3*(T2 - T1)`. SymPy distributes a number over a sum as the expression is
  built, so the difference is gone before any rule sees it. The suggested rewrite
  is what was written.
- 6 expanded forms with a named coefficient, such as `1 + k*Tf - k*T0`. Here the
  rewrite `k*(Tf - T0)` is natural, and SymPy keeps it.
- 11 combinations that are a temperature: averages, weighted sums, `Max` and `Min`
  of points, `2*T1 - T2`. There is no natural rewrite.
- 5 forms with a kelvin constant and 3 forms of a point plus or minus a delta.
  `.to("K")` is a natural rewrite for these.
- 2 conditions that compare two temperatures, 1 flattened sum of differences, 1 sum
  of two offset units, and 1 field without units plus a point.

The verdict: (B) cannot hang, and in its strict form it took nothing wrong, but it
refuses about a third of the correct forms. The largest group is one its own advice
cannot fix. (B) would need differences of points held as named expressions (the
arithmetic wrapping `T - T0`) for `2*(T - T0)` to survive. The recommendation that
followed was (A).

## Where the rest of the record is

- The review rounds are in `probe-pass/H1.md` (UNFILED 107 r1 to r6).
- The branches are local (not pushed, under the GitHub pause from 2026-11-25):
  `fix/an-offset-point-in-a-product` (rounds 1 to 5, on UNFILED 74) and
  `fix/an-offset-point-in-a-product-on-103` (round 6, on UNFILED 103 and 74).
